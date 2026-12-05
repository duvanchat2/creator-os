"""Corte en el silencio real, portado de valor.py (Dylan) sin rutas del Mac ni estilo en el codigo.

Los valores de estilo (percentil de ruido, dB sobre el ruido, paso, pausa minima, cola, cabeza,
extension del final) vienen de la plantilla. Las constantes de abajo son internas del algoritmo.
"""
import wave
from pathlib import Path

import numpy as np

from app.templates.schema import Cortes, ReglaCorte

VENTANA_S = 0.03           # ventana de energia (RMS)
ARRANQUE_DB = 3            # un arranque de voz sube este margen sobre el umbral de silencio
MAX_ADELANTO_FIN_S = 0.35  # cuanto se busca el final real de la voz tras la ultima palabra
MIN_PIEZA_S = 0.06
VALLE_MIN_S = 0.08         # un valle de al menos esto separa un golpe de conteo de la palabra que sigue
VENTANA_MIN_LOCAL = 5      # un valle es un minimo local en +-5 cuadros (50 ms con paso de 10 ms)

Palabra = tuple[str, float, float]
Pieza = tuple[float, float]


def calcular_db(wav: Path, paso_s: float) -> np.ndarray:
    """Energia en dB cada `paso_s`, con ventana de 30 ms. El wav es PCM de 16 bits mono."""
    with wave.open(str(wav)) as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    win, hop = int(sr * VENTANA_S), int(sr * paso_s)
    if len(a) <= win:
        return np.array([-120.0])
    cs = np.concatenate([[0.0], np.cumsum(a * a)])
    ini = np.arange(0, len(a) - win, hop)
    ms = (cs[ini + win] - cs[ini]) / win
    return 20 * np.log10(np.sqrt(ms + 1e-12))


class Cortador:
    def __init__(self, db: np.ndarray, words: list[Palabra], cortes: Cortes, regla: ReglaCorte,
                 sin_huecos: bool = False):
        self.db, self.words, self.regla = db, words, regla
        self.radio = cortes.radio_valle_s
        self.tol_respiro = cortes.respiro_tolerancia_s
        self.golpe_max = cortes.golpe_max_s
        self.step = cortes.paso_s
        self.th = float(np.percentile(db, cortes.percentil_ruido)) + cortes.umbral_sobre_ruido_db
        self.min_gap = 99.0 if sin_huecos else regla.pausa_minima_s

    def _next_onset(self, t: float) -> float:
        """Primer arranque real de voz despues de t (para no colar el inicio de la palabra siguiente)."""
        db, i = self.db, int(t / self.step)
        while i < len(db) - 3 and not np.all(db[i:i + 3] >= self.th + ARRANQUE_DB):
            i += 1
        return i * self.step

    def valle(self, t: float, lo: float, hi: float) -> float:
        """Valle de energia mas cercano a `t`, dentro de [lo, hi] y de +-radio_valle_s.

        Un valle es un minimo local de la energia (en +-50 ms) por debajo del umbral de silencio.
        Si no hay ninguno, se usa el punto de menor energia de la ventana. Empata el mas cercano a `t`.
        """
        db, st = self.db, self.step
        a, b = max(lo, t - self.radio), min(hi, t + self.radio)
        if b < a:
            return min(max(t, lo), hi)
        i0 = min(int(round(a / st)), len(db) - 1)
        i1 = min(max(int(round(b / st)), i0), len(db) - 1)
        cand = [i for i in range(i0, i1 + 1)
                if db[i] < self.th and db[i] <= db[max(0, i - VENTANA_MIN_LOCAL):i + VENTANA_MIN_LOCAL + 1].min() + 1e-9]
        if not cand:
            cand = [i0 + int(np.argmin(db[i0:i1 + 1]))]
        return min(cand, key=lambda i: (abs(i * st - t), db[i])) * st

    def _dur(self, cuadros: int) -> float:
        """Duracion real de un tramo de voz que ocupa `cuadros` cuadros activos: la ventana de 30 ms lo ensancha."""
        return cuadros * self.step - VENTANA_S + self.step

    def _tras_golpe(self, s: float) -> tuple[float, float | None]:
        """Si en `s` empieza un golpe corto (<= golpe_max_s) seguido de un valle y luego la palabra, es un
        conteo en voz baja: devuelve (inicio de la palabra, fin del golpe). Si no, (s, None)."""
        db, st, th = self.db, self.step, self.th
        i, lim = int(max(0, s - 0.05) / st), min(int((s + self.radio) / st), len(db) - 1)
        while i < lim and db[i] < th:
            i += 1
        if i >= lim:
            return s, None
        j = i
        while j < len(db) and db[j] >= th:
            j += 1
        if self._dur(j - i) > self.golpe_max + 1e-9:
            return s, None                         # es la palabra, no un golpe
        k = j
        while k < len(db) and db[k] < th:
            k += 1
        if k >= len(db) or (k - j) * st + VENTANA_S - st < VALLE_MIN_S - 1e-9 or k * st > s + self.radio + 0.05:
            return s, None
        m = k
        while m < len(db) and db[m] >= th:
            m += 1
        if self._dur(m - k) <= self.golpe_max + 1e-9:
            return s, None                         # otro golpe corto, no una palabra
        return k * st, j * st

    def _end_snap(self, e: float) -> float:
        db, st = self.db, self.step
        nxt = min([s for _, s, _ in self.words if s >= e + 0.01] or [1e9])
        i, lim = int(e / st), int(min(e + MAX_ADELANTO_FIN_S, nxt - 0.03) / st)
        while i < lim and not np.all(db[i:i + 4] < self.th):
            i += 1
        voz = min(i * st, e + MAX_ADELANTO_FIN_S)  # donde de verdad termina la voz
        extra = self.regla.final_extra_s
        if extra == 0:  # final pegado a la voz
            techo = max(e, nxt - 0.03)
            t = min(i * st + 0.05, e + MAX_ADELANTO_FIN_S, techo)
            return self.valle(t, min(max(e, t - self.radio), t), max(t, min(t + self.radio, techo)))
        techo = min(nxt - 0.12, self._next_onset(voz + 0.05) - 0.10)  # nunca hasta el arranque de la palabra siguiente
        t = max(voz, min(voz + extra, techo))
        # respiro: el valle se busca solo en la banda extra +- tolerancia tras el fin de la voz
        return self.valle(t, min(max(voz, t - self.tol_respiro), t), max(t, min(t + self.tol_respiro, techo)))

    def _start_snap(self, s: float) -> float:
        s, fin_golpe = self._tras_golpe(s)  # tras un conteo en voz baja, el corte cae en el valle antes de la palabra
        # no retroceder hasta la palabra anterior (puede ser justo lo que se quito)
        db, st = self.db, self.step
        # La palabra anterior es la que empieza antes del corte y termina cerca de él, aunque termine justo en
        # el corte o un poco después (Whisper pega las palabras): antes solo contaba si terminaba 0,01 s antes,
        # y una muletilla quitada («Entonces») que acababa en el inicio del tramo dejaba retroceder hasta ella.
        # Una palabra que sigue mucho después del corte es la primera del tramo, no la anterior.
        prev = max([e for _, a, e in self.words if a < s - 0.05 and e <= s + 0.15] or [0])
        sig = min([a for _, a, _ in self.words if a >= s - 0.05] or [1e9])
        piso_prev = min(prev + 0.03, max(prev, sig - 0.02)) if prev else 0
        piso = max(0, s - 0.25, piso_prev, fin_golpe or 0)
        i, lim = int(s / st), int(piso / st)
        while i > lim and not np.all(db[i - 4:i] < self.th):
            i -= 1
        t = max(0, i * st - 0.04, piso)
        return self.valle(t, max(piso, t - self.radio), max(t, s - 0.02) if fin_golpe else max(t, s))

    def calcular(self, keep: list[Pieza], tope: list[float] = (), piso: list[float] = ()) -> list[Pieza]:
        db, st, r = self.db, self.step, self.regla
        pieces: list[list[float]] = []
        for s, e in keep:
            s2, e2 = self._start_snap(s), self._end_snap(e)
            i0, i1 = int(s2 / st), int(e2 / st)
            q = db[i0:i1] < self.th
            cur, j, n = s2, 0, len(q)
            while j < n:
                if q[j]:
                    k = j
                    while k < n and q[k]:
                        k += 1
                    t0, t1 = (i0 + j) * st, (i0 + k) * st
                    if t1 - t0 > self.min_gap and t0 > s2 + 0.05 and t1 < e2 - 0.05:
                        pieces.append([cur, t0 + r.cola_s])
                        cur = t1 - r.cabeza_s
                    j = k
                else:
                    j += 1
            pieces.append([cur, e2])
        for t in tope:  # cortes fijados a mano
            pieces = [[p, t if p < t < q < t + 1.5 else q] for p, q in pieces]
        for t in piso:  # inicios fijados a mano
            pieces = [[t if t - 1.5 < p < t < q else p, q] for p, q in pieces]
        fixed: list[list[float]] = []
        for p, q in pieces:
            if fixed and p < fixed[-1][1]:
                fixed[-1][1] = p
            fixed.append([p, q])
        return [(round(p, 3), round(q, 3)) for p, q in fixed if q - p > MIN_PIEZA_S]
