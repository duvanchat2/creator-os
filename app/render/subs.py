"""Subtitulos en formato ASS, portados de valor.py. Todo el estilo viene de la plantilla."""
import math
import re

from app.render.receta import Receta
from app.templates.schema import ALTO_LINEA, Gancho, Subtitulos

# Palabras que no pueden cerrar una linea: pasan a la linea siguiente.
COLGANTES = {"el", "la", "los", "las", "un", "una", "unos", "unas", "a", "al", "de", "del", "en", "con",
             "por", "para", "entre", "como", "sin", "sobre", "hasta", "desde", "hacia", "y", "o", "que"}
HOLGURA_FINAL = 12  # una frase corta puede pasarse del maximo en estos caracteres si quedan <=2 palabras
COLA_BLOQUE_S = 0.15
EXTRA_ENTRE_BLOQUES_S = 0.35
MIN_BLOQUE_S = 0.3
FIN_FRASE = re.compile(r"[.?!]$")
ANCHO_LETRA = 0.55  # ancho medio de una letra = tamano x esto (estimado, para avisar si el texto se sale)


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


Palabra = tuple[str, float, float]


def _repartir(chunk: list[Palabra], n: int) -> list[list[Palabra]]:
    """Parte un bloque de mas de `n` palabras en bloques parejos de <= n, sin cerrar en articulo si se puede."""
    k = -(-len(chunk) // n)
    tam = [len(chunk) // k + (1 if i < len(chunk) % k else 0) for i in range(k)]
    out, i = [], 0
    for t in tam:
        out.append(chunk[i:i + t])
        i += t
    for j in range(len(out) - 1):
        if len(out[j]) > 1 and len(out[j + 1]) < n and out[j][-1][0].lower() in COLGANTES:
            out[j + 1].insert(0, out[j].pop())
    return out


def trozos(words, tramos, receta: Receta, max_caracteres: int, palabras: int | None = None) -> list[list[Palabra]]:
    """Las palabras de cada bloque de subtitulo, con sus tiempos del video original.
    `palabras` (plantilla: palabras_por_bloque) manda sobre `max_caracteres`: ningun bloque pasa de ese numero."""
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
        if palabras:
            corto = False
        else:
            corto = len(txt) > max_caracteres and not (resto <= 2 and len(txt) <= max_caracteres + HOLGURA_FINAL)
        salto = nxt and any(s < t <= nxt[1] + 1e-6 for t in receta.saltos)
        if FIN_FRASE.search(wd) or (re.search(r"[,:;]$", wd) and len(cur) >= 3) or corto or salto or not nxt:
            chunks.append(cur)
            cur = []
        elif palabras and len(cur) >= palabras:  # lleno: los articulos/preposiciones del final pasan al siguiente
            j = len(cur)
            while j > 1 and cur[j - 1][0].lower() in COLGANTES:
                j -= 1
            chunks.append(cur[:j])
            cur = cur[j:]
    for k in range(len(chunks) - 1):  # ninguna linea termina en articulo o preposicion
        while len(chunks[k]) > 1 and chunks[k][-1][0].lower() in COLGANTES:
            chunks[k + 1].insert(0, chunks[k].pop())
    if palabras:  # pasar un articulo al bloque siguiente puede dejarlo con una palabra de mas
        chunks = [p for c in chunks for p in (_repartir(c, palabras) if len(c) > palabras else [c])]
    if chunks and not FIN_FRASE.search(chunks[-1][-1][0]):
        wd, a_, b_ = chunks[-1][-1]
        chunks[-1][-1] = (wd + ".", a_, b_)
    return chunks


def tiempos(chunks: list[list[Palabra]], pieces, pausas: dict[int, float] | None = None) -> list[tuple[float, float]]:
    """[(inicio, fin)] de cada bloque en el clip final."""
    out = []
    for i, c in enumerate(chunks):
        t0 = a_salida(c[0][1], pieces, pausas)
        t1 = a_salida(c[-1][2], pieces, pausas) + COLA_BLOQUE_S
        if i + 1 < len(chunks):
            t1 = min(t1 + EXTRA_ENTRE_BLOQUES_S, a_salida(chunks[i + 1][0][1], pieces, pausas))
        out.append((t0, max(t1, t0 + MIN_BLOQUE_S)))
    return out


def bloques_palabras(words, tramos, pieces, receta: Receta, max_caracteres: int,
                     pausas: dict[int, float] | None = None, palabras: int | None = None
                     ) -> list[tuple[str, float, float, list[tuple[str, float, float]]]]:
    """0.3.43 · Como `bloques`, y ademas las palabras de cada bloque con su tiempo en el clip final:
    [(texto, inicio, fin, [(palabra, inicio, fin), ...])]. Lo usan los subtitulos animados (Remotion)."""
    chunks = trozos(words, tramos, receta, max_caracteres, palabras)
    out = []
    for c, (t0, t1) in zip(chunks, tiempos(chunks, pieces, pausas)):
        text = " ".join(x[0] for x in c).strip()
        text = re.sub(r"\b(\w+)( \1\b)+", r"\1", text, flags=re.I)  # "del del" -> "del"
        for old, new in receta.fix.items():  # palabras mal oidas
            text = re.sub(old, new, text)
        text = re.sub(r",\.$", ".", text).strip()
        if receta.minus and text:
            text = text[0].lower() + text[1:]
        toks = text.split()
        if len(toks) == len(c):  # el texto sigue teniendo las mismas palabras: cada una con su tiempo
            pal = [(tk, a_salida(x[1], pieces, pausas), a_salida(x[2], pieces, pausas)) for tk, x in zip(toks, c)]
        else:  # una correccion cambio el numero de palabras: se reparten parejo
            ini, fin = a_salida(c[0][1], pieces, pausas), a_salida(c[-1][2], pieces, pausas)
            paso = (fin - ini) / max(1, len(toks))
            pal = [(tk, ini + i * paso, ini + (i + 1) * paso) for i, tk in enumerate(toks)]
        out.append((text, t0, t1, pal))
    return out


def bloques(words, tramos, pieces, receta: Receta, max_caracteres: int,
            pausas: dict[int, float] | None = None, palabras: int | None = None) -> list[tuple[str, float, float]]:
    """Devuelve [(texto, inicio_salida, fin_salida)]."""
    return [(t, a, b) for t, a, b, _ in bloques_palabras(words, tramos, pieces, receta, max_caracteres, pausas, palabras)]


def _color(hex_: str, alfa: int = 0) -> str:
    r, g, b = hex_[1:3], hex_[3:5], hex_[5:7]
    return f"&H{alfa:02X}{b}{g}{r}".upper()


def margenes(sub: Subtitulos, alto: int, margen_v: int | None = None) -> tuple[int, int, int]:
    """(MarginL, MarginR, MarginV) del estilo. Con `zona_segura` el subtitulo queda fuera de sus margenes:
    los de la plantilla (o el `margen_v` de la receta) se agrandan o se acotan para no entrar en ella."""
    v = margen_v if margen_v is not None else sub.margen_vertical
    z = sub.zona_segura
    if z is None:
        return sub.margen_lateral, sub.margen_lateral, v
    linea = math.ceil(sub.tamano * ALTO_LINEA)
    if sub.alineacion <= 3:    # abajo: por encima de la zona de abajo, por debajo de la de arriba (la cara)
        v = min(max(v, z.abajo), max(z.abajo, alto - z.arriba - linea))
    elif sub.alineacion >= 7:  # arriba
        v = min(max(v, z.arriba), max(z.arriba, alto - z.abajo - linea))
    return max(sub.margen_lateral, z.izquierda), max(sub.margen_lateral, z.derecha), v


def avisos_zona(items: list[tuple[str, float, float]], sub: Subtitulos, ancho: int) -> list[str]:
    """Con `zona_segura`: un aviso si algun bloque se ve mas ancho que el espacio libre (estimado)."""
    if sub.zona_segura is None:
        return []
    izq, der, _ = margenes(sub, 0)
    libre = ancho - izq - der
    anchos = [(len(t) * sub.tamano * ANCHO_LETRA, t, t0) for t, t0, _ in items]
    largos = [x for x in anchos if x[0] > libre]
    if not largos:
        return []
    _, texto, t0 = max(largos)
    return [f"{len(largos)} subtitulo(s) pueden salirse de la zona segura por los lados (el mas largo, en el segundo "
            f"{t0:.1f}: «{texto}»). Baja el tamano o usa palabras_por_bloque en la plantilla."]


def literal_ass(texto: str) -> str:
    """El texto del subtitulo se dibuja tal cual: en ASS, «{...}» y «\\x» son instrucciones de formato.
    Viene de la transcripcion y de las correcciones del cliente (datos, nunca formato), asi que llaves y
    barras invertidas se cambian por sus versiones de ancho completo y los saltos de linea por espacios."""
    return (str(texto).replace("\\", "＼").replace("{", "｛").replace("}", "｝")
            .replace("\r", " ").replace("\n", " "))


def generar_ass(items: list[tuple[str, float, float]], sub: Subtitulos, ancho: int, alto: int,
                margen_v: int | None = None, gancho: "tuple[Gancho, str, float] | None" = None,
                rotulos: "tuple[object, list] | None" = None, escribir_gancho: bool = False,
                marco: "tuple[object, float] | None" = None) -> str:
    """`gancho`: (seccion de la plantilla, texto ASS de texto_ass_gancho, segundo en que termina). Sin el, igual que antes.
    0.3.41 · `rotulos`: (seccion `rotulos` de la plantilla, lista de RotuloReceta en segundos del clip).
    0.3.46 · `escribir_gancho`: el gancho aparece letra por letra (los rotulos lo piden con `escribir`).
    0.3.46 · `marco`: (MarcoReceta, duracion del clip en segundos): marco de camara REC."""
    alfa_sombra = round((1 - sub.opacidad_sombra) * 255)
    m_izq, m_der, m_v = margenes(sub, alto, margen_v)
    estilo = (
        f"Style: Sub,{sub.fuente},{sub.tamano},{_color(sub.color_texto)},{_color(sub.color_texto)},"
        f"{_color(sub.color_borde)},{_color(sub.color_sombra, alfa_sombra)},0,0,0,0,100,100,0,0,1,"
        f"{sub.grosor_borde},{sub.sombra},{sub.alineacion},{m_izq},{m_der},{m_v},1"
    )
    fad = "{\\fad(120,80)}" if sub.animacion == "suave" else ""  # 0.3.41: entrada y salida suave
    eventos = "\n".join(
        f"Dialogue: 0,{_ts(t0)},{_ts(t1)},Sub,,0,0,0,,{fad}{literal_ass(texto.upper() if sub.mayusculas else texto)}"
        for texto, t0, t1 in items
    )
    if gancho is not None:
        g, texto_g, fin = gancho
        alin = {"arriba": 8, "centro": 5, "abajo": 2}[g.posicion]
        estilo += (
            f"\nStyle: Gancho,{sub.fuente},{g.tamano},{_color(sub.color_texto)},{_color(sub.color_texto)},"
            f"{_color(sub.color_borde)},{_color(sub.color_sombra, alfa_sombra)},0,0,0,0,100,100,0,0,1,"
            f"{sub.grosor_borde},{sub.sombra},{alin},{m_izq},{m_der},{m_v},1"
        )
        if escribir_gancho:
            texto_g = maquina_ass(texto_g, fin, alfa_sombra)
        eventos = f"Dialogue: 1,{_ts(0)},{_ts(fin)},Gancho,,0,0,0,,{texto_g}" + ("\n" + eventos if eventos else "")
    if rotulos is not None and rotulos[1]:
        r, lista = rotulos
        alin = {"arriba": 8, "centro": 5, "abajo": 2}[r.posicion]
        estilo += (
            f"\nStyle: Rotulo,{r.fuente or sub.fuente},{r.tamano},{_color(r.color_texto)},{_color(r.color_texto)},"
            f"{_color(sub.color_borde)},{_color(sub.color_sombra, alfa_sombra)},0,0,0,0,100,100,0,0,1,"
            f"{sub.grosor_borde},{max(sub.sombra, 1)},{alin},{m_izq},{m_der},{r.margen_v},1"
        )
        lineas = []
        for x in lista:
            txt = literal_ass(x.texto)
            if x.sub:
                txt += "\\N{\\fs" + str(r.tamano_sub) + "\\1c&H" + _color(r.color_sub)[4:] + "&}" + literal_ass(x.sub)
            if getattr(x, "escribir", False):
                txt = maquina_ass(txt, x.hasta - x.desde, alfa_sombra)
            lineas.append(f"Dialogue: 2,{_ts(x.desde)},{_ts(x.hasta)},Rotulo,,0,0,0,,{{\\fad(250,200)}}{txt}")
        eventos = "\n".join([*lineas, eventos] if eventos else lineas)
    if marco is not None:
        m, dur_clip = marco
        estilo += (
            f"\nStyle: Marco,{sub.fuente},{round(alto * 0.034)},{_color('#FFFFFF')},{_color('#FFFFFF')},"
            f"{_color(sub.color_borde)},{_color(sub.color_sombra, alfa_sombra)},0,0,0,0,100,100,0,0,1,"
            f"{max(sub.grosor_borde, 2)},0,7,0,0,0,1"
        )
        g_arriba = gancho is not None and gancho[0].posicion == "arriba"
        r_arriba = rotulos is not None and bool(rotulos[1]) and rotulos[0].posicion == "arriba"
        ev = marco_ass(m, ancho, alto, dur_clip, g_arriba or r_arriba)
        eventos = "\n".join([ev, eventos] if eventos else [ev])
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


# ---------- 0.3.46 · texto que se escribe solo y marco REC ----------
_PARTE_ASS = re.compile(r"(\{[^}]*\}|\\N)")
PASO_ESCRIBIR_S = 0.045   # tiempo entre una letra y la siguiente
TOPE_ESCRIBIR_S = 1.8     # el texto entero ya esta escrito antes de esto
FRACCION_ESCRIBIR = 0.6   # ...y nunca usa mas de esta parte de lo que dura el texto en pantalla


def maquina_ass(texto: str, duracion: float, alfa_sombra: int = 0) -> str:
    """El texto ASS (ya con su formato) aparece letra por letra: cada letra empieza invisible y se enciende en su
    momento (`\\t` de 1 ms), sin mover el resto del texto. Las instrucciones `{...}` y los saltos `\\N` no se tocan.
    `duracion` = lo que el texto dura en pantalla; la escritura termina en menos de TOPE_ESCRIBIR_S."""
    partes = _PARTE_ASS.split(texto)
    es_letra = [bool(p) and not (p.startswith("{") or p == "\\N") for p in partes]
    n = sum(1 for p, e in zip(partes, es_letra) if e for c in p if not c.isspace())
    if n == 0:
        return texto
    paso = min(PASO_ESCRIBIR_S, min(TOPE_ESCRIBIR_S, FRACCION_ESCRIBIR * max(duracion, 0.1)) / n)
    sombra = f"{alfa_sombra:02X}"
    out, i = [], 0
    for p, e in zip(partes, es_letra):
        if not e:
            out.append(p)
            continue
        for c in p:
            if c.isspace():
                out.append(c)
                continue
            ms = round(i * paso * 1000)
            out.append(f"{{\\1a&HFF&\\3a&HFF&\\4a&HFF&\\t({ms},{ms + 1},\\1a&H00&\\3a&H00&\\4a&H{sombra}&)}}{c}")
            i += 1
    return "".join(out)


def _tinta(hex_: str) -> str:
    """Color para una instruccion ASS `\\1c`."""
    return f"&H{hex_[5:7]}{hex_[3:5]}{hex_[1:3]}&".upper()


def marco_ass(m, ancho: int, alto: int, dur_clip: float, arriba_ocupado: bool = False) -> str:
    """Eventos ASS del marco REC: cuatro esquinas, un punto que parpadea (0,6 s encendido de cada segundo) y la palabra.
    Todo queda dentro de las zonas seguras de Instagram (las constantes de validar_estilo). El punto y la palabra van
    arriba a la izquierda; abajo si `m.etiqueta` es `abajo`, o `auto` con `arriba_ocupado` (el gancho o los rotulos van arriba)."""
    from app.templates.validar_estilo import ZONA_ABAJO, ZONA_ARRIBA, ZONA_DERECHA
    x0, x1 = round(ancho * 0.05), round(ancho * (1 - ZONA_DERECHA))
    y0, y1 = round(alto * (ZONA_ARRIBA + 0.015)), round(alto * (1 - ZONA_ABAJO))
    brazo, grosor = round(ancho * 0.07), max(4, round(ancho * 0.006))
    a, b = _ts(m.desde), _ts(min(m.hasta if m.hasta is not None else dur_clip, dur_clip))
    base = r"{\an7\pos(0,0)\p1\bord2\shad0\3c&H000000&\1c&HFFFFFF&}"

    def esquina(x, y, sx, sy):  # una "L" en la esquina (x, y); sx, sy = +1/-1 hacia adentro
        pts = [(0, 0), (brazo, 0), (brazo, grosor), (grosor, grosor), (grosor, brazo), (0, brazo)]
        return "m " + " l ".join(f"{x + sx * px} {y + sy * py}" for px, py in pts)

    forma = " ".join([esquina(x0, y0, 1, 1), esquina(x1, y0, -1, 1), esquina(x0, y1, 1, -1), esquina(x1, y1, -1, -1)])
    lineas = [f"Dialogue: 3,{a},{b},Marco,,0,0,0,,{base}{forma}"]
    r = max(8, round(ancho * 0.017))
    sangria = round(ancho * 0.035)
    abajo = m.etiqueta == "abajo" or (m.etiqueta == "auto" and arriba_ocupado)
    cx, cy = x0 + sangria + r, (y1 - sangria - r) if abajo else (y0 + sangria + r)
    k = round(r * 0.5523)
    circulo = (f"m {cx + r} {cy} b {cx + r} {cy + k} {cx + k} {cy + r} {cx} {cy + r} "
               f"b {cx - k} {cy + r} {cx - r} {cy + k} {cx - r} {cy} "
               f"b {cx - r} {cy - k} {cx - k} {cy - r} {cx} {cy - r} "
               f"b {cx + k} {cy - r} {cx + r} {cy - k} {cx + r} {cy}")
    punto = base.replace("\\1c&HFFFFFF&", "\\1c" + _tinta(m.color))
    t, fin_s, n = m.desde, min(m.hasta if m.hasta is not None else dur_clip, dur_clip), 0
    while t < fin_s - 0.05 and n < 400:
        lineas.append(f"Dialogue: 3,{_ts(t)},{_ts(min(t + 0.6, fin_s))},Marco,,0,0,0,,{punto}{circulo}")
        t, n = t + 1.0, n + 1
    lineas.append(f"Dialogue: 3,{a},{b},Marco,,0,0,0,,{{\\an4\\pos({cx + r + round(ancho * 0.015)},{cy})}}{literal_ass(m.texto)}")
    return "\n".join(lineas)


# ---------- gancho (0.3.35) ----------
def _clave(w: str) -> str:
    return re.sub(r"[^\w]", "", w.lower())


def texto_gancho(receta: Receta, words, pieces, palabras_max: int) -> tuple[list[str], int | None, list[str]]:
    """(palabras del gancho, indice de la que va en el color de acento o None, avisos).
    Con `receta.gancho` se usa su texto; si no, las primeras palabras dichas en el clip (hasta `palabras_max`,
    o hasta el fin de la primera frase si ya hay 3) y se resalta la mas larga que no sea articulo o preposicion."""
    avisos: list[str] = []
    rg = receta.gancho
    if rg is not None:
        palabras = [x for x in rg.texto.split() if x]
        if len(palabras) > palabras_max:
            avisos.append(f"el gancho de la receta tiene {len(palabras)} palabras: se usan las primeras "
                          f"{palabras_max} (gancho.palabras_max).")
            palabras = palabras[:palabras_max]
        if not rg.resaltar:
            return palabras, None, avisos
        claves = [_clave(x) for x in palabras]
        objetivo = _clave(rg.resaltar)
        if objetivo and objetivo in claves:
            return palabras, claves.index(objetivo), avisos
        avisos.append(f"la palabra a resaltar «{rg.resaltar}» no esta en el gancho: va sin resaltar.")
        return palabras, None, avisos
    ws = sorted((w for w in words if any(p - 0.05 <= w[1] <= q for p, q in pieces)), key=lambda w: w[1])
    palabras = []
    for wd, _, _ in ws:
        if re.match(r"^[%.,?!:;]", wd) and palabras:  # signos sueltos se pegan a la palabra anterior
            palabras[-1] += wd
            continue
        if len(palabras) >= palabras_max:
            break
        palabras.append(wd)
        if len(palabras) >= 3 and FIN_FRASE.search(wd):
            break
    if not palabras:
        return [], None, ["no hay palabras al comienzo del clip para el gancho: no se dibuja."]
    candidatas = [(len(_clave(w)), -i) for i, w in enumerate(palabras) if _clave(w) not in COLGANTES and _clave(w)]
    idx = -max(candidatas)[1] if candidatas else None
    return palabras, idx, avisos


def _color_tag(hex_: str) -> str:
    return f"&H{hex_[5:7]}{hex_[3:5]}{hex_[1:3]}&".upper()


def texto_ass_gancho(palabras: list[str], idx: int | None, g: Gancho, sub: Subtitulos,
                     ancho: int) -> tuple[str, list[str]]:
    """El texto del gancho en ASS: cada palabra pasa por literal_ass (es dato, nunca formato); el unico formato
    es el color de acento de la palabra `idx` y, si no cabe a lo ancho (estimado), un salto en dos lineas."""
    avisos: list[str] = []
    vis = [w.upper() if sub.mayusculas else w for w in palabras]
    izq, der, _ = margenes(sub, 0)
    libre = ancho - izq - der

    def largo(ws):
        return len(" ".join(ws)) * g.tamano * ANCHO_LETRA

    lineas = [list(range(len(vis)))]
    if largo(vis) > libre and len(vis) > 1:
        corte = min(range(1, len(vis)), key=lambda k: max(largo(vis[:k]), largo(vis[k:])))
        lineas = [list(range(corte)), list(range(corte, len(vis)))]
    if max(largo([vis[i] for i in ln]) for ln in lineas) > libre:
        avisos.append(f"el gancho «{' '.join(palabras)}» puede no caber a lo ancho: baja gancho.tamano.")

    def pieza(i):
        t = literal_ass(vis[i])
        return r"{\c" + _color_tag(g.color_acento) + "}" + t + r"{\r}" if i == idx else t

    return r"\N".join(" ".join(pieza(i) for i in ln) for ln in lineas), avisos


def despues_del_gancho(items: list[tuple[str, float, float]], fin: float) -> list[tuple[str, float, float]]:
    """Mientras dura el gancho no hay subtitulos: los bloques que terminan antes se quitan y los que lo cruzan
    empiezan cuando el gancho termina (si les queda menos de MIN_BLOQUE_S, se quitan)."""
    out = []
    for texto, t0, t1 in items:
        t0 = max(t0, fin)
        if t1 - t0 >= MIN_BLOQUE_S:
            out.append((texto, t0, t1))
    return out
