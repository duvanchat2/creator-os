"""Subtitulos en formato ASS, portados de valor.py. Todo el estilo viene de la plantilla."""
import re

from app.render.receta import Receta
from app.templates.schema import Subtitulos

# Palabras que no pueden cerrar una linea: pasan a la linea siguiente.
COLGANTES = {"el", "la", "los", "las", "un", "una", "unos", "unas", "a", "al", "de", "del", "en", "con",
             "por", "para", "entre", "como", "sin", "sobre", "hasta", "desde", "hacia", "y", "o", "que"}
HOLGURA_FINAL = 12  # una frase corta puede pasarse del maximo en estos caracteres si quedan <=2 palabras
COLA_BLOQUE_S = 0.15
EXTRA_ENTRE_BLOQUES_S = 0.35
MIN_BLOQUE_S = 0.3
FIN_FRASE = re.compile(r"[.?!]$")


def a_salida(t: float, pieces: list[tuple[float, float]], pausas: dict[int, float] | None = None) -> float:
    """Tiempo del video original a tiempo del clip final. `pausas` = {indice de pieza: segundos agregados tras ella}."""
    pausas = pausas or {}
    acc = 0.0
    for k, (p, q) in enumerate(pieces):
        if k and k - 1 in pausas:
            acc += pausas[k - 1]
        if t < p:
            return acc
        if t <= q:
            return acc + (t - p)
        acc += q - p
    return acc


def _ts(t: float) -> str:
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def bloques(words, tramos, pieces, receta: Receta, max_caracteres: int,
            pausas: dict[int, float] | None = None) -> list[tuple[str, float, float]]:
    """Devuelve [(texto, inicio_salida, fin_salida)]."""
    ws = [(wd, s, e) for wd, s, e in words if any(a - 0.05 <= s <= b + 0.05 for a, b in tramos)]
    for t0, t1, txt in receta.wfix:
        toks = [x for x in txt.split(" ") if x]
        dt = (t1 - t0) / max(1, len(toks))
        ws = [x for x in ws if not (t0 <= x[1] < t1)] + [
            (tk, t0 + i * dt, t0 + (i + 1) * dt) for i, tk in enumerate(toks)
        ]
    ws.sort(key=lambda x: x[1])

    mrg: list[tuple[str, float, float]] = []  # "90" + "%" y signos sueltos se pegan a la palabra anterior
    for wd, s, e in ws:
        if mrg and re.match(r"^[%.,?!:;]", wd):
            mrg[-1] = (mrg[-1][0] + wd, mrg[-1][1], e)
        else:
            mrg.append((wd, s, e))
    ws = mrg

    chunks: list[list[tuple[str, float, float]]] = []
    cur: list[tuple[str, float, float]] = []
    for i, (wd, s, e) in enumerate(ws):
        cur.append((wd, s, e))
        txt = " ".join(x[0] for x in cur)
        nxt = ws[i + 1] if i + 1 < len(ws) else None
        resto = 0  # palabras que faltan hasta el final de la frase
        for x in ws[i + 1:]:
            resto += 1
            if re.search(r"[.?!,]$", x[0]):
                break
        corto = len(txt) > max_caracteres and not (resto <= 2 and len(txt) <= max_caracteres + HOLGURA_FINAL)
        salto = nxt and any(s < t <= nxt[1] + 1e-6 for t in receta.saltos)
        if FIN_FRASE.search(wd) or (re.search(r"[,:;]$", wd) and len(cur) >= 3) or corto or salto or not nxt:
            chunks.append(cur)
            cur = []
    for k in range(len(chunks) - 1):  # ninguna linea termina en articulo o preposicion
        while len(chunks[k]) > 1 and chunks[k][-1][0].lower() in COLGANTES:
            chunks[k + 1].insert(0, chunks[k].pop())
    if chunks and not FIN_FRASE.search(chunks[-1][-1][0]):
        wd, a_, b_ = chunks[-1][-1]
        chunks[-1][-1] = (wd + ".", a_, b_)

    out = []
    for i, c in enumerate(chunks):
        t0 = a_salida(c[0][1], pieces, pausas)
        t1 = a_salida(c[-1][2], pieces, pausas) + COLA_BLOQUE_S
        if i + 1 < len(chunks):
            t1 = min(t1 + EXTRA_ENTRE_BLOQUES_S, a_salida(chunks[i + 1][0][1], pieces, pausas))
        text = " ".join(x[0] for x in c).strip()
        text = re.sub(r"\b(\w+)( \1\b)+", r"\1", text, flags=re.I)  # "del del" -> "del"
        for old, new in receta.fix.items():  # palabras mal oidas
            text = re.sub(old, new, text)
        text = re.sub(r",\.$", ".", text).strip()
        if receta.minus and text:
            text = text[0].lower() + text[1:]
        out.append((text, t0, max(t1, t0 + MIN_BLOQUE_S)))
    return out


def _color(hex_: str, alfa: int = 0) -> str:
    r, g, b = hex_[1:3], hex_[3:5], hex_[5:7]
    return f"&H{alfa:02X}{b}{g}{r}".upper()


def generar_ass(items: list[tuple[str, float, float]], sub: Subtitulos, ancho: int, alto: int,
                margen_v: int | None = None) -> str:
    alfa_sombra = round((1 - sub.opacidad_sombra) * 255)
    estilo = (
        f"Style: Sub,{sub.fuente},{sub.tamano},{_color(sub.color_texto)},{_color(sub.color_texto)},"
        f"{_color(sub.color_borde)},{_color(sub.color_sombra, alfa_sombra)},0,0,0,0,100,100,0,0,1,"
        f"{sub.grosor_borde},{sub.sombra},{sub.alineacion},{sub.margen_lateral},{sub.margen_lateral},"
        f"{margen_v if margen_v is not None else sub.margen_vertical},1"
    )
    eventos = "\n".join(
        f"Dialogue: 0,{_ts(t0)},{_ts(t1)},Sub,,0,0,0,,{texto}" for texto, t0, t1 in items
    )
    return (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {ancho}\nPlayResY: {alto}\nWrapStyle: 2\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
        "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"{estilo}\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        f"{eventos}\n"
    )
