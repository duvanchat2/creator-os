"""Transcripcion como texto para pegar en un chat (Claude o ChatGPT): una linea por frase, con inicio y fin.

    [00:12.4-00:15.8] Esta es la frase que se dijo.
    [00:16.9-00:21.0] Y esta es la siguiente.

Cada marca es MM:SS.d (minutos pueden pasar de 59; sin horas). El fin esta en la linea porque con solo el
inicio no se puede reconstruir `keep`: el final de una frase no es el inicio de la siguiente (hay pausas).

Sin perdida: el inicio se redondea hacia abajo y el fin hacia arriba a la precision de la marca, asi que
el intervalo impreso SIEMPRE contiene a las palabras reales (nunca recorta una silaba), y `parsear` devuelve
exactamente los valores impresos. Los cortes finos los hace luego el render, que ajusta cada corte al valle
de energia mas cercano (±0,3 s), asi que la precision de decimas no limita el resultado.
"""
import re
from dataclasses import dataclass

PAUSA_NUEVA_LINEA_S = 0.5   # una pausa asi o mayor entre palabras abre una linea nueva
MAX_PALABRAS_LINEA = 14     # tope de palabras por linea, para poder elegir cortes con precision
FIN_FRASE = re.compile(r"[.?!…][\"'»”)]*$")
LINEA = re.compile(r"^\s*\[(\d+):(\d{2})\.(\d{1,2})\s*-\s*(\d+):(\d{2})\.(\d{1,2})\]\s*(.*?)\s*$")


@dataclass(frozen=True)
class Linea:
    ini: float
    fin: float
    texto: str


def _centesimas(t: float) -> int:
    return round(float(t) * 100)


def _marca(unidades: int, decimales: int) -> str:
    por_seg = 10 ** decimales
    seg, frac = divmod(unidades, por_seg)
    minutos, seg = divmod(seg, 60)
    return f"{minutos:02d}:{seg:02d}.{frac:0{decimales}d}"


def _lineas_de_palabras(words: list[dict]) -> list[list[dict]]:
    grupos: list[list[dict]] = []
    cur: list[dict] = []
    ws = [w for w in words if str(w["word"]).strip()]
    for i, w in enumerate(ws):
        cur.append(w)
        sig = ws[i + 1] if i + 1 < len(ws) else None
        if (sig is None or FIN_FRASE.search(str(w["word"]).strip()) or len(cur) >= MAX_PALABRAS_LINEA
                or sig["start"] - w["end"] >= PAUSA_NUEVA_LINEA_S):
            grupos.append(cur)
            cur = []
    return grupos


def formatear(words: list[dict], decimales: int = 1) -> str:
    """Palabras [{"word","start","end"}] -> texto con una linea por frase. `decimales`: 1 (decimas) o 2 (centesimas)."""
    if decimales not in (1, 2):
        raise ValueError("decimales debe ser 1 o 2")
    paso = 10 ** (2 - decimales)  # centesimas por unidad de la marca
    out = []
    for g in _lineas_de_palabras(words):
        ini = _centesimas(g[0]["start"]) // paso                 # hacia abajo: no recorta el inicio
        fin = -(-_centesimas(g[-1]["end"]) // paso)              # hacia arriba: no recorta el final
        texto = " ".join(str(w["word"]).strip() for w in g)
        out.append(f"[{_marca(ini, decimales)}-{_marca(fin, decimales)}] {texto}")
    return "\n".join(out)


def _segundos(m: str, s: str, frac: str) -> float:
    return round(int(m) * 60 + int(s) + int(frac) / 10 ** len(frac), 2)


def parsear(texto: str) -> list[Linea]:
    """Texto del formato de arriba -> lineas con inicio y fin en segundos. Las lineas en blanco se ignoran;
    una linea que no tiene el formato es un error (con su numero), no se salta en silencio."""
    out = []
    for n, raw in enumerate(texto.splitlines(), 1):
        if not raw.strip():
            continue
        m = LINEA.match(raw)
        if not m:
            raise ValueError(f"linea {n}: no tiene el formato [MM:SS.d-MM:SS.d] texto")
        ini, fin = _segundos(*m.group(1, 2, 3)), _segundos(*m.group(4, 5, 6))
        if fin <= ini:
            raise ValueError(f"linea {n}: el final debe ser mayor que el inicio")
        out.append(Linea(ini, fin, m.group(7)))
    return out


def a_tramos(lineas: list[Linea], union_max_s: float = 1.0) -> list[tuple[float, float]]:
    """Lineas elegidas -> tramos para `keep` y `piezas`. Une las que se siguen con una pausa de hasta
    `union_max_s`; si no, quedan como tramos separados (un tramo por salto)."""
    tramos: list[list[float]] = []
    for ln in sorted(lineas, key=lambda x: x.ini):
        if tramos and ln.ini - tramos[-1][1] <= union_max_s + 1e-9:
            tramos[-1][1] = max(tramos[-1][1], ln.fin)
        else:
            tramos.append([ln.ini, ln.fin])
    return [(a, b) for a, b in tramos]
