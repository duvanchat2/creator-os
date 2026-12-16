"""0.3.42 · Descripcion honesta de una muestra de estilo: solo lo que el clip tiene de verdad.

El texto que acompana una muestra (la respuesta al cliente y el `texto` de la pieza) sale de aqui, de la plantilla
que se uso y de la receta de la muestra: nunca de lo que se pidio. Lo pedido que la muestra no tiene se anota aparte
(`no_tiene`), para decirselo al cliente y al equipo.
"""
from __future__ import annotations

import colorsys
import json
from pathlib import Path

from app.templates.loader import load_template_file

_POS = {1: "abajo", 2: "abajo", 3: "abajo", 4: "al centro", 5: "al centro", 6: "al centro",
        7: "arriba", 8: "arriba", 9: "arriba"}


def nombre_color(hexcolor: str) -> str:
    r, g, b = (int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if v < 0.18:
        return "negro"
    if s < 0.12:
        return "blanco" if v > 0.85 else "gris"
    grados = h * 360
    if s < 0.45 and v > 0.7 and (grados >= 320 or grados < 15):
        return "rosado"  # un rojo muy claro se ve rosado
    for tope, nombre in ((15, "rojo"), (40, "naranja"), (68, "amarillo"), (165, "verde"), (200, "celeste"),
                         (255, "azul"), (290, "morado"), (335, "rosado"), (361, "rojo")):
        if grados < tope:
            return nombre
    return "rojo"


def _recetas(receta) -> list[dict]:
    if receta is None:
        return []
    d = receta if isinstance(receta, dict) else json.loads(Path(receta).read_text(encoding="utf-8"))
    if "keep" in d or "piezas" in d:
        return [d]
    return [v for v in d.values() if isinstance(v, dict)]


def describir(plantilla: Path, receta=None) -> dict:
    """{lineas: [lo que la muestra tiene], no_tiene: [lo que podria creerse y no esta], texto: <las lineas juntas>}."""
    tpl = load_template_file(Path(plantilla))
    recs = _recetas(receta)
    s, g = tpl.subtitulos, tpl.gancho
    lineas: list[str] = []
    no_tiene: list[str] = []
    if s.activo:
        n = s.palabras_por_bloque
        bloque = (f"de {n} palabra{'s' if n != 1 else ''} por pantalla" if n
                  else f"en bloques de hasta {s.max_caracteres_bloque} letras")
        mayus = ", en MAYUSCULAS" if s.mayusculas else ""
        borde = f" con borde {nombre_color(s.color_borde)}" if s.grosor_borde > 0 else ""
        entra = ", con entrada suave" if s.animacion == "suave" else ""
        if s.motor in ("remotion", "hyperframes"):
            herramienta = "HyperFrames" if s.motor == "hyperframes" else "Remotion"
            res = (f" y la palabra que se dice en {nombre_color(s.color_resaltado)}" if s.color_resaltado
                   else ", sin resaltar la palabra que se dice")
            anim = {"rebote": " con rebote", "suave": " con entrada suave"}.get(s.animacion, "")
            lineas.append(f"Subtitulos animados {bloque}{mayus}, de color {nombre_color(s.color_texto)}{res}{borde and ','}"
                          f"{borde}, {_POS[s.alineacion]}{anim} (si {herramienta} no esta instalado, salen los de siempre).")
        else:
            lineas.append(f"Subtitulos {bloque}{mayus}, de color {nombre_color(s.color_texto)}{borde}, "
                          f"{_POS[s.alineacion]}{entra}. Todo el subtitulo va del mismo color: no se resalta una palabra.")
    else:
        no_tiene.append("subtitulos")
        lineas.append("Sin subtitulos.")
    if g and g.activo:
        con_texto = any(r.get("gancho") for r in recs)
        lineas.append(f"Gancho de {g.palabras_max} palabras como maximo en los primeros {g.duracion_s:g} s, "
                      f"{_POS.get({'arriba': 8, 'centro': 5, 'abajo': 2}[g.posicion])}, con una palabra en "
                      f"{nombre_color(g.color_acento)}" + ("" if con_texto else " (sale de las primeras palabras dichas)") + ".")
    else:
        no_tiene.append("gancho")
    r = tpl.rotulos
    n_rot = sum(len(x.get("rotulos") or []) for x in recs)
    if r and r.activo and n_rot:
        lineas.append(f"{n_rot} rotulo{'s' if n_rot != 1 else ''} de texto fijo ({_POS.get({'arriba': 8, 'centro': 5, 'abajo': 2}[r.posicion])}, "
                      f"{nombre_color(r.color_texto)} y {nombre_color(r.color_sub)}).")
    else:
        no_tiene.append("rotulos" + (" (la plantilla los tiene, pero la receta no pide ninguno)" if r and r.activo else ""))
    gr = tpl.graficos
    n_gr = sum(len(x.get("graficos") or []) for x in recs)
    if gr and gr.activo and n_gr:
        lineas.append(f"{min(n_gr, gr.max_por_clip)} grafico{'s' if n_gr != 1 else ''} de la marca sobre el video.")
    else:
        no_tiene.append("graficos de la marca")
    fl = tpl.filtros
    n_fl = sum(len(x.get("filtros") or []) for x in recs)
    if fl and fl.activo and n_fl:
        lineas.append(f"{n_fl} tramo{'s' if n_fl != 1 else ''} con filtro de color.")
    else:
        no_tiene.append("filtros de color")
    n_esc = sum(1 for x in recs for t in [x.get("gancho"), *(x.get("rotulos") or [])] if isinstance(t, dict) and t.get("escribir"))
    if n_esc:
        lineas.append(f"{n_esc} texto{'s' if n_esc != 1 else ''} que se escribe{'n' if n_esc != 1 else ''} letra por letra.")
    n_zoom = sum(len(x.get("zooms") or []) for x in recs)
    if n_zoom:
        lineas.append(f"{n_zoom} zoom{'s' if n_zoom != 1 else ''} de camara (la imagen se acerca y vuelve suave; los subtitulos no se acercan).")
    n_part = sum(1 for x in recs if x.get("partida") is not None)
    if n_part:
        lineas.append(f"{n_part} clip{'s' if n_part != 1 else ''} con pantalla partida (dos zonas del mismo video).")
    n_marco = sum(1 for x in recs if x.get("marco") is not None)  # `"marco": {}` (vacio) tambien cuenta
    if n_marco:
        lineas.append("Marco de camara REC (esquinas, punto rojo que parpadea y la palabra REC) dentro de las zonas seguras de Instagram.")
    else:
        no_tiene.append("marco REC")
    n_reg = [x["region"] for x in recs if isinstance(x.get("region"), dict)]
    if n_reg:
        lineas.append(f"{len(n_reg)} clip{'s' if len(n_reg) != 1 else ''} usa{'n' if len(n_reg) != 1 else ''} solo una zona del video original "
                      f"(pantalla dividida), {'centrada sobre una copia borrosa' if any(r.get('ajuste') == 'centrar' for r in n_reg) else 'recortada para llenar el formato'}.")
    if tpl.color.lut:
        lineas.append("Correccion de color de la plantilla.")
    # Lo que no esta en la receta no se promete (los cortes al ritmo de la musica no existen en el motor)
    if not n_zoom:
        no_tiene.append("zoom")
    if not n_part:
        no_tiene.append("pantalla partida")
    no_tiene.append("cortes al ritmo de la musica")
    return {"lineas": lineas, "no_tiene": no_tiene, "texto": " ".join(lineas)}
