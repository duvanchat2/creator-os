"""Revisiones del corte (M2): microcortes del micrófono, finales de palabra y saltos de imagen.

Adaptado de las ideas de find_dropouts.py, repair_dropout.py y join_jumps.py del repositorio
ai-video-editor (https://github.com/duvanchat2/ai-video-editor).
Copyright (c) 2026 Liam Johnston. Licencia MIT:
  Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
  associated documentation files (the "Software"), to deal in the Software without restriction,
  including without limitation the rights to use, copy, modify, merge, publish, distribute,
  sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
  furnished to do so, subject to the following conditions: The above copyright notice and this
  permission notice shall be included in all copies or substantial portions of the Software.
  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.

Qué cambia respecto al original: trabaja solo sobre los tramos del clip (no sobre todo el bruto),
filtra las caídas a la duración de un microcorte, solo repara cuando el tono de sala es de verdad
silencio, y mide los saltos de imagen en el bruto con el mismo recorte que el render (sin subtítulos).
Todo con numpy y ffmpeg; los avisos salen en español para el cliente.
"""
import json
import struct
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SR = 48000
# --- microcortes (detector de find_dropouts) ---
VENTANA_MS = 15        # ajuste en línea recta sobre 15 ms de envolvente
RESIDUO_DB = 0.8       # el relleno del receptor es más liso que esto; la voz y la sala son ásperas (2-4 dB)
ESCALON_DB = 8.0       # caída y vuelta bruscas
PISO_DB = -75.0        # silencio digital: no se mira
MIN_MS, MAX_MS = 18, 55  # un microcorte dura de 20 a 50 ms (con margen de medida)
# --- reparación (repair_dropout) ---
CRUCE_UNION_MS = 3.0
CRUCE_SALA_MS = 10.0
MIN_SALA_MS = 60.0
BUSCAR_ATRAS_S = 1.5
SALA_BAJO_VOZ_DB = 15.0   # el tono de sala debe estar al menos 15 dB bajo la voz de alrededor: si no, no es seguro
MAX_TRAMO_REPARAR_S = 20 * 60  # más audio que esto no se carga en memoria para reparar: solo se avisa
# --- saltos de imagen (join_jumps) ---
LADO = 64                  # tamaño de análisis (gris, 64x64)
VENTANA_SALTO_S = 0.3      # cuadros a cada lado de la unión para medir el movimiento normal
BASE_MIN = 1.0             # diferencia normal mínima (niveles de gris): una escena quieta no da saltos infinitos
SALTO_MIN_ABS = 4.0        # por debajo de esta diferencia media no hay salto visible

Pieza = tuple[float, float]
Palabra = tuple[str, float, float]


@dataclass
class Microcorte:
    desde: float   # segundos del video original
    hasta: float
    ms: int
    reparado: bool = False


@dataclass
class RevisionAudio:
    microcortes: list[Microcorte] = field(default_factory=list)
    wav: Path | None = None     # audio reparado (si se reparó algo)
    inicio: float = 0.0         # segundo del original donde empieza `wav`
    avisos: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- audio
def _canales(video: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                        "-of", "json", str(video)], capture_output=True, text=True, timeout=120)
    try:
        return max(1, min(2, int(json.loads(r.stdout)["streams"][0]["channels"])))
    except (ValueError, KeyError, IndexError):
        return 1


def cargar_audio(video: Path, desde: float = 0.0, dur: float | None = None, canales: int = 1) -> np.ndarray:
    """Audio en float32 a 48 kHz, forma (muestras, canales)."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error"]
    if desde > 0:
        cmd += ["-ss", f"{desde:.4f}"]
    cmd += ["-i", str(video)]
    if dur is not None:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-map", "0:a:0", "-ac", str(canales), "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=1800)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
    return np.frombuffer(r.stdout, "<f4").reshape(-1, canales)


def _envolvente_db(x: np.ndarray) -> np.ndarray:
    """Pico de cada milisegundo, en dB, el mayor entre canales."""
    blk = SR // 1000
    a = np.abs(x).max(axis=1)
    n = len(a) // blk
    return 20 * np.log10(a[:n * blk].reshape(n, blk).max(axis=1) + 1e-9)


def _residuo(e: np.ndarray, w: int = VENTANA_MS) -> np.ndarray:
    """Desvío del ajuste en línea recta en cada ventana de `w` ms."""
    n = len(e)
    res = np.full(n, 99.0)
    if n < w + 1:
        return res
    t = np.arange(w, dtype=float)
    A = np.stack([t, np.ones(w)], axis=1)
    proy = np.eye(w) - A @ np.linalg.pinv(A)
    seg = np.lib.stride_tricks.sliding_window_view(e, w)[: n - w]
    r = seg @ proy
    res[: n - w] = np.sqrt((r * r).mean(axis=1))
    return res


def buscar_microcortes(x: np.ndarray) -> list[tuple[float, float]]:
    """[(inicio, fin)] en segundos dentro de `x`: caída brusca, bajada perfectamente lisa y vuelta brusca."""
    e = _envolvente_db(x)
    n = len(e)
    res = _residuo(e)
    hits: list[tuple[float, float]] = []
    i = 0
    while i < n - VENTANA_MS:
        if res[i] < RESIDUO_DB and e[i:i + VENTANA_MS].max() > PISO_DB:
            j = i
            while j < n - VENTANA_MS and res[j] < RESIDUO_DB:
                j += 1
            a0, a1 = i, j + VENTANA_MS
            if 0 < a0 and a1 < n:
                caida = e[max(0, a0 - 3):a0].max() - e[a0 + 1]
                vuelta = e[a1:a1 + 3].max() - e[a1 - 2]
                if caida >= ESCALON_DB and vuelta >= ESCALON_DB and MIN_MS <= a1 - a0 <= MAX_MS:
                    hits.append((a0 / 1000, a1 / 1000))
            i = a1
        else:
            i += 1
    return hits


def _sala(x: np.ndarray, ga: int, need: int) -> tuple[int, float] | None:
    """Fin del tramo más silencioso de `need` muestras en los 1,5 s antes de `ga`, y su nivel (dB RMS)."""
    lo = max(0, ga - int(BUSCAR_ATRAS_S * SR))
    if ga - lo < need:
        return None
    p = np.abs(x[lo:ga]).max(axis=1).astype(np.float64) ** 2
    cs = np.concatenate([[0.0], np.cumsum(p)])
    paso = SR // 1000
    ini = np.arange(0, ga - lo - need + 1, paso)
    m = (cs[ini + need] - cs[ini]) / need
    k = len(m) - 1 - int(np.argmin(m[::-1]))  # empate: el más cercano al corte
    return lo + int(ini[k]) + need, 10 * np.log10(float(m[k]) + 1e-12)


def reparar(x: np.ndarray, desde: float, hasta: float) -> np.ndarray | None:
    """Quita el relleno [desde, hasta), une las dos mitades reales y repone el tiempo repitiendo tono de sala
    de la pausa anterior. El largo no cambia (no se pierde la sincronía). None si no es seguro."""
    ga, gb = int(round(desde * SR)), int(round(hasta * SR))
    c = int(CRUCE_UNION_MS / 1000 * SR)
    h1 = int(CRUCE_SALA_MS / 1000 * SR / 2)
    if not 0 < ga < gb or gb + c > len(x):
        return None
    lp = gb - ga + c
    need = max(int(MIN_SALA_MS / 1000 * SR), lp + 2 * h1)
    sala = _sala(x, ga, need)
    if sala is None:
        return None
    P, nivel = sala
    P -= h1
    alrededor = x[max(0, ga - SR // 4):min(len(x), gb + SR // 4)]
    voz = 10 * np.log10(float(np.mean(alrededor.astype(np.float64) ** 2)) + 1e-12)
    if nivel > voz - SALA_BAJO_VOZ_DB or P - lp - h1 < 0 or P + h1 > ga - c:
        return None
    y = x.copy()
    th = np.linspace(0, np.pi / 2, 2 * h1)[:, None]
    t = np.arange(P - h1, P + h1)
    y[t] = x[t] * np.cos(th) + x[t - lp] * np.sin(th)
    t = np.arange(P + h1, gb)
    y[t] = x[t - lp]
    th2 = np.linspace(0, np.pi / 2, c)[:, None]
    t = np.arange(gb, gb + c)
    y[t] = x[t - lp] * np.cos(th2) + x[t] * np.sin(th2)
    return y


def escribir_wav(path: Path, y: np.ndarray) -> None:
    datos = y.astype("<f4").tobytes()
    ch = y.shape[1]
    cab = b"RIFF" + struct.pack("<I", 36 + len(datos)) + b"WAVE"
    cab += b"fmt " + struct.pack("<IHHIIHH", 16, 3, ch, SR, SR * ch * 4, ch * 4, 32)
    cab += b"data" + struct.pack("<I", len(datos))
    path.write_bytes(cab + datos)


def revisar_audio(video: Path, pieces: list[Pieza], reparar_si: bool, job: Path) -> RevisionAudio:
    """Busca microcortes dentro de los tramos del clip y, si se pide y es seguro, los repara.

    Devuelve el WAV reparado (desde `inicio` del original) para usarlo como audio de la pasada de audio."""
    out = RevisionAudio()
    ini = max(0.0, pieces[0][0] - BUSCAR_ATRAS_S - 0.5)
    fin = max(q for _, q in pieces) + 0.5
    if fin - ini > MAX_TRAMO_REPARAR_S:  # bruto largo: se revisa tramo por tramo y solo se avisa
        reparar_si = False
        bloques = [(max(0.0, p - 0.1), q + 0.1) for p, q in pieces]
    else:
        bloques = [(ini, fin)]
    canales = _canales(video)
    for a, b in bloques:
        x = cargar_audio(video, a, b - a, canales)
        cambiado = False
        for d, h in buscar_microcortes(x):
            t0, t1 = a + d, a + h
            if not any(p <= t0 < q or p < t1 <= q for p, q in pieces):
                continue  # fuera del clip: no se oye
            mc = Microcorte(round(t0, 3), round(t1, 3), int(round((h - d) * 1000)))
            if reparar_si:
                y = reparar(x, d, h)
                if y is not None:
                    x, mc.reparado, cambiado = y, True, True
            out.microcortes.append(mc)
        if cambiado:
            out.wav = job / "audio_reparado.wav"
            out.inicio = a
            escribir_wav(out.wav, x)
    return out


def texto_microcortes(rev: RevisionAudio, a_clip) -> list[str]:
    """Avisos para el cliente; `a_clip` pasa un tiempo del original al del clip."""
    avisos = []
    for m in rev.microcortes:
        seg = f"{a_clip(m.desde):.1f}".replace(".", ",")
        if m.reparado:
            avisos.append(f"microcorte del micrófono en el segundo {seg} del clip ({m.ms} ms): reparado.")
        else:
            avisos.append(f"microcorte del micrófono en el segundo {seg} del clip ({m.ms} ms): no se pudo reparar "
                          "sin riesgo, escúchalo antes de publicar.")
    return avisos


# ---------------------------------------------------------------- finales de palabra
def proteger_finales(pieces: list[Pieza], words: list[Palabra], minimo_s: float,
                     fijos: list[float] = ()) -> tuple[list[Pieza], int]:
    """Cada tramo termina al menos `minimo_s` después de la última palabra que empieza dentro de él.

    No se pasa del inicio del tramo siguiente ni del inicio de una palabra que no es del tramo
    (por ejemplo, una muletilla quitada). Los cortes fijados a mano (`fijos`, la receta `tope`) no se tocan.
    Devuelve (tramos, cuántos se alargaron)."""
    if minimo_s <= 0 or not words:
        return pieces, 0
    ws = sorted(words, key=lambda w: w[1])
    out, n = [], 0
    for k, (p, q) in enumerate(pieces):
        if any(abs(q - t) < 1e-6 for t in fijos):
            out.append((p, q))
            continue
        dentro = [w for w in ws if p - 0.05 <= w[1] < q]
        if not dentro:
            out.append((p, q))
            continue
        fin_palabra = max(w[2] for w in dentro)
        techo = pieces[k + 1][0] if k + 1 < len(pieces) else float("inf")
        siguiente = [w[1] for w in ws if w[1] >= q and w not in dentro]
        if siguiente:
            techo = min(techo, max(siguiente[0], fin_palabra))
        nuevo = min(fin_palabra + minimo_s, techo)
        if nuevo > q + 1e-6:
            out.append((p, round(nuevo, 3)))
            n += 1
        else:
            out.append((p, q))
    return out, n


# ---------------------------------------------------------------- saltos de imagen
def _cuadros(video: Path, desde: float, dur: float, recorte: str) -> np.ndarray:
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0.0, desde):.4f}", "-i", str(video),
           "-t", f"{dur:.4f}", "-an", "-vf", f"{recorte}scale={LADO}:{LADO},format=gray", "-f", "rawvideo", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
    n = len(r.stdout) // (LADO * LADO)
    return np.frombuffer(r.stdout[: n * LADO * LADO], np.uint8).reshape(n, LADO, LADO).astype(np.float32)


def filtro_recorte(ancho: int, alto: int, cx: float) -> str:
    """El mismo recorte que el render (graph.construir_video), para medir solo lo que se ve."""
    r = f"{ancho}/{alto}"
    return f"crop=min(iw\\,ih*{r}):ih:max(0\\,min(iw-ih*{r}\\,iw*{cx}-ih*{r}/2)):0,"


def medir_saltos(video: Path, pieces: list[Pieza], recorte: str = "") -> list[tuple[int, float, float]]:
    """[(indice de la union, diferencia en la union, veces sobre el movimiento normal)].

    Solo uniones de verdad (el tramo siguiente no empieza donde termina el anterior)."""
    out = []
    for k in range(len(pieces) - 1):
        q, p = pieces[k][1], pieces[k + 1][0]
        if abs(p - q) < 0.02:
            continue
        antes = _cuadros(video, q - VENTANA_SALTO_S, VENTANA_SALTO_S, recorte)
        despues = _cuadros(video, p, VENTANA_SALTO_S, recorte)
        if len(antes) < 2 or len(despues) < 2:
            continue
        union = float(np.abs(despues[0] - antes[-1]).mean())
        normal = [float(np.abs(f[i + 1] - f[i]).mean()) for f in (antes, despues) for i in range(len(f) - 1)]
        base = max(float(np.median(normal)), BASE_MIN)
        out.append((k, round(union, 2), round(union / base, 2)))
    return out


def texto_saltos(saltos, pieces: list[Pieza], umbral: float, a_clip) -> list[str]:
    avisos = []
    for k, union, veces in saltos:
        if veces >= umbral and union >= SALTO_MIN_ABS:
            seg = f"{a_clip(pieces[k + 1][0]):.1f}".replace(".", ",")
            avisos.append(f"salto de imagen brusco en el segundo {seg} del clip ({veces:g} veces el movimiento normal): "
                          "revisa esa unión.")
    return avisos
