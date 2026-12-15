"""0.3.41 · Validador del estilo de un cliente (capa 2 del Editor por capas).

El Director de edicion arma el estilo de cada cliente en `<carpeta>/estilo/plantilla.yaml` (o una propuesta nueva).
Antes de mostrar la muestra al cliente, este validador revisa que el estilo:
- pase el esquema de plantillas (solo bloques que existen, con sus limites);
- no viva dentro de templates/ del motor (la capa 0 y 1 no se tocan);
- tenga letra legible y fuera de la interfaz de Instagram;
- deje el audio dentro de lo que se mide al final;
- encuentre sus fuentes y LUT.
Devuelve errores (no se puede usar) y avisos (se puede, pero hay que mirarlo), y la lista de cambios frente a la base.

0.3.42 · Revision que si avisa (son errores, no avisos):
- texto, rotulo o grafico (logo) dentro de la interfaz de Instagram en 9:16: la barra de arriba, la descripcion y
  los botones de abajo, y la columna de botones de la derecha. Los graficos se revisan con `receta` (su posicion
  va en la receta, no en la plantilla);
- contraste bajo entre el color de un texto y el fondo: cada texto se mide contra un fondo del mismo tono que su
  borde (un azul con borde negro sobre una escena oscura pierde el borde y se lee poco);
- letra por debajo del tamano minimo (subtitulos, gancho y rotulos).
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

from app.templates.loader import TemplateError, cargar, load_template_file, missing_assets

# Interfaz de Instagram en un video vertical 9:16 (fraccion del alto o del ancho del lienzo).
ZONA_ARRIBA = 0.13          # barra de arriba (Reels, camara, menu)
ZONA_ABAJO_TEXTO = 0.18     # subtitulos: por encima de la descripcion corta y el nombre
ZONA_ABAJO = 0.31           # rotulos y graficos: por encima de la descripcion larga y los botones
ZONA_DERECHA = 0.12         # columna de botones (me gusta, comentar, compartir)
ZONA_DERECHA_DESDE = 0.45   # la columna empieza mas o menos a la mitad del alto

# Contraste minimo entre el color del texto y el fondo de riesgo (WCAG AA para texto normal).
CONTRASTE_MIN = 4.5
FONDO_OSCURO = "#262626"    # escena oscura: el borde oscuro deja de separar el texto
FONDO_CLARO = "#E6E6E6"     # escena clara: el borde claro deja de separar el texto

GANCHO_MIN = 0.035          # fraccion del alto: el gancho es texto grande


def _lum(hexcolor: str) -> float:
    def canal(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def contraste(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def fondo_de_riesgo(color_borde: str) -> str:
    """El fondo donde un texto con este borde se lee peor: uno del mismo tono que el borde."""
    return FONDO_OSCURO if _lum(color_borde) < 0.18 else FONDO_CLARO


def _cambios(base: dict, nuevo: dict, prefijo: str = "") -> list[str]:
    out = []
    for k in sorted(set(base) | set(nuevo)):
        a, b = base.get(k), nuevo.get(k)
        ruta = f"{prefijo}{k}"
        if isinstance(a, dict) and isinstance(b, dict):
            out += _cambios(a, b, ruta + ".")
        elif a != b:
            out.append(f"{ruta}: {a!r} -> {b!r}")
    return out


def _medida_png(ruta: Path) -> tuple[int, int] | None:
    """(ancho, alto) de un PNG leyendo solo su cabecera; None si no es un PNG legible."""
    try:
        with open(ruta, "rb") as fh:
            cab = fh.read(24)
    except OSError:
        return None
    if len(cab) < 24 or cab[:8] != b"\x89PNG\r\n\x1a\n" or cab[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", cab[16:24])
    return (w, h) if w > 0 and h > 0 else None


def _recetas(receta: Path | dict) -> dict[str, dict]:
    """Una receta suelta o varias por clave (formato B1 de la ficha) -> {clave: receta}."""
    d = receta if isinstance(receta, dict) else json.loads(Path(receta).read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        return {}
    if "keep" in d or "piezas" in d:
        return {"receta": d}
    return {k: v for k, v in d.items() if isinstance(v, dict)}


def revisar_receta(receta: Path | dict, tpl, base_graficos: Path | None = None) -> tuple[list[str], list[str]]:
    """0.3.42 · (errores, avisos) de la receta con este estilo: graficos (logo) y margen de subtitulos en la
    interfaz de Instagram. Los graficos solo se revisan si el estilo los dibuja (`graficos.activo`)."""
    errores: list[str] = []
    avisos: list[str] = []
    f = tpl.formato
    if f.alto <= f.ancho:
        return errores, avisos
    try:
        recetas = _recetas(receta)
    except (OSError, ValueError) as e:
        return [f"No pude leer la receta: {e}"], avisos
    g_tpl = tpl.graficos
    for clave, r in recetas.items():
        quien = "" if clave == "receta" else f"{clave}: "
        mv = r.get("margen_v")
        if isinstance(mv, (int, float)) and tpl.subtitulos.activo and tpl.subtitulos.alineacion <= 3 \
                and tpl.subtitulos.zona_segura is None and mv < f.alto * ZONA_ABAJO_TEXTO:
            errores.append(f"{quien}la receta baja los subtitulos a {mv} px del borde: quedan en la descripcion de "
                           f"Instagram (minimo {round(f.alto * ZONA_ABAJO_TEXTO)}).")
        if not (g_tpl and g_tpl.activo):
            continue
        for i, g in enumerate(r.get("graficos") or [], 1):
            if not isinstance(g, dict):
                continue
            x, y = float(g.get("x", 0.5)), float(g.get("y", 0.2))
            ancho = min(float(g.get("ancho", 0.25)), g_tpl.ancho_max)
            archivo = Path(str(g.get("archivo", "")))
            if base_graficos is not None and not archivo.is_absolute():
                archivo = base_graficos / archivo
            medida = _medida_png(archivo)
            if medida is None:
                avisos.append(f"{quien}no pude leer el grafico {i} ({archivo.name}): revise su lugar suponiendo que es cuadrado.")
                alto_rel = ancho * f.ancho / f.alto
            else:
                alto_rel = ancho * f.ancho * medida[1] / medida[0] / f.alto
            izq, der = x - ancho / 2, x + ancho / 2
            arr, aba = y - alto_rel / 2, y + alto_rel / 2
            nombre = f"{quien}el grafico {i} ({archivo.name})"
            if arr < ZONA_ARRIBA:
                errores.append(f"{nombre} queda en la barra de arriba de Instagram (empieza al {arr:.0%} del alto; "
                               f"minimo {ZONA_ARRIBA:.0%}). Bajalo: y de {round(ZONA_ARRIBA + alto_rel / 2 + 0.01, 2)} o mas.")
            if aba > 1 - ZONA_ABAJO:
                errores.append(f"{nombre} queda en la descripcion y los botones de abajo de Instagram (termina al "
                               f"{aba:.0%} del alto; maximo {1 - ZONA_ABAJO:.0%}).")
            if der > 1 - ZONA_DERECHA and aba > ZONA_DERECHA_DESDE:
                errores.append(f"{nombre} queda debajo de los botones de la derecha de Instagram (llega al {der:.0%} "
                               f"del ancho; maximo {1 - ZONA_DERECHA:.0%}).")
            if izq < 0 or der > 1:
                avisos.append(f"{nombre} se sale del cuadro por un lado.")
    return errores, avisos


def _leible(nombre: str, color: str, borde: str, grosor: float) -> str | None:
    """Error si el color no se lee sobre un fondo del tono de su borde (o sobre uno oscuro, sin borde)."""
    fondo = fondo_de_riesgo(borde) if grosor > 0 else FONDO_OSCURO
    c = contraste(color, fondo)
    if c >= CONTRASTE_MIN:
        return None
    tono = "oscuro" if fondo == FONDO_OSCURO else "claro"
    return (f"{nombre} ({color}) se lee poco sobre un fondo {tono} ({c}:1; minimo {CONTRASTE_MIN}:1). "
            f"Usa un color mas {'claro' if tono == 'oscuro' else 'oscuro'} o el blanco de la marca.")


def validar(archivo: Path, templates_dir: Path, base: str = "demo", receta: Path | dict | None = None) -> dict:
    errores: list[str] = []
    avisos: list[str] = []
    archivo = Path(archivo)
    try:
        if archivo.resolve().is_relative_to(Path(templates_dir).resolve()):
            errores.append("El estilo de un cliente va en su carpeta estilo/, nunca dentro de templates/ del motor.")
    except (OSError, ValueError):
        pass
    try:
        tpl = load_template_file(archivo)
    except TemplateError as e:
        return {"valida": False, "errores": [f"No pasa el esquema: {e}"], "avisos": [], "cambios": []}

    from app.render.subs import margenes  # aqui: el validador no carga el render si el esquema ya fallo

    f, s = tpl.formato, tpl.subtitulos
    vertical = f.alto > f.ancho
    # Letra legible: tamano minimo
    if s.activo and s.tamano < f.alto * 0.02:
        errores.append(f"Subtitulos de {s.tamano} px: muy pequenos para un lienzo de {f.alto} px de alto "
                       f"(minimo {round(f.alto * 0.02)}).")
    if s.grosor_borde == 0 and s.sombra == 0:
        avisos.append("Subtitulos sin borde ni sombra: sobre fondos claros pueden no leerse.")
    elif s.grosor_borde > 0 and contraste(s.color_texto, s.color_borde) < 3:
        avisos.append(f"Poco contraste entre el texto y el borde de los subtitulos ({contraste(s.color_texto, s.color_borde)}:1).")
    # Contraste con el fondo (0.3.42): cada color de texto contra un fondo del tono de su borde
    if s.activo:
        e = _leible("El color de los subtitulos", s.color_texto, s.color_borde, s.grosor_borde)
        if e:
            errores.append(e)
        if s.color_resaltado:  # 0.3.43: la palabra que se dice, en otro color
            e = _leible("El color de la palabra resaltada", s.color_resaltado, s.color_borde, s.grosor_borde)
            if e:
                errores.append(e)
        if s.motor in ("remotion", "hyperframes"):  # 0.3.45: HyperFrames, alternativa a Remotion
            if s.motor == "hyperframes":
                from app.render import hyperframes as capa
                nombre = "HyperFrames"
            else:
                from app.render import remotion as capa
                nombre = "Remotion"
            ok, motivo = capa.disponible()
            if not ok:
                avisos.append(f"Subtitulos animados ({nombre}): {motivo}. Hasta que se instalen, el clip sale con los "
                              "subtitulos de siempre.")
    g = tpl.gancho
    if g and g.activo:
        if g.tamano < f.alto * GANCHO_MIN:
            errores.append(f"Gancho de {g.tamano} px: muy pequeno para ser el texto grande del inicio "
                           f"(minimo {round(f.alto * GANCHO_MIN)}).")
        e = _leible("La palabra resaltada del gancho", g.color_acento, s.color_borde, s.grosor_borde)
        if e:
            errores.append(e)
        if vertical and g.posicion == "arriba" and margenes(s, f.alto)[2] < f.alto * ZONA_ARRIBA:
            errores.append(f"Gancho arriba a {margenes(s, f.alto)[2]} px del borde: queda en la barra de Instagram "
                           f"(minimo {round(f.alto * ZONA_ARRIBA)}; sube subtitulos.margen_vertical).")
        if vertical and g.posicion == "abajo" and margenes(s, f.alto)[2] < f.alto * ZONA_ABAJO_TEXTO:
            errores.append(f"Gancho abajo a {margenes(s, f.alto)[2]} px del borde: queda en la descripcion de Instagram "
                           f"(minimo {round(f.alto * ZONA_ABAJO_TEXTO)}).")
    r = tpl.rotulos
    if r and r.activo:
        if r.tamano < f.alto * 0.015:
            errores.append(f"Rotulos de {r.tamano} px: muy pequenos (minimo {round(f.alto * 0.015)}).")
        if r.tamano_sub < f.alto * 0.011:
            errores.append(f"La segunda linea de los rotulos ({r.tamano_sub} px) es muy pequena (minimo {round(f.alto * 0.011)}).")
        # los rotulos usan el borde de los subtitulos (ver app/render/subs.py)
        for nombre, color in (("El color de los rotulos", r.color_texto), ("El color de la segunda linea de los rotulos", r.color_sub)):
            e = _leible(nombre, color, s.color_borde, s.grosor_borde)
            if e:
                errores.append(e)
        # Zona segura de Instagram en 9:16: arriba la barra (~13 %), abajo la descripcion y botones (~31 %)
        if vertical and r.posicion == "arriba" and r.margen_v < f.alto * ZONA_ARRIBA:
            errores.append(f"Rotulos arriba con margen {r.margen_v} px: quedan debajo de la barra de Instagram "
                           f"(minimo {round(f.alto * ZONA_ARRIBA)}).")
        elif vertical and r.posicion == "arriba" and r.margen_v < f.alto * (ZONA_ARRIBA + 0.02):
            avisos.append(f"Rotulos arriba con margen {r.margen_v} px: quedan pegados a la barra de Instagram "
                          f"(mejor {round(f.alto * (ZONA_ARRIBA + 0.02))} o mas).")
        if vertical and r.posicion == "abajo" and r.margen_v < f.alto * ZONA_ABAJO:
            errores.append(f"Rotulos abajo con margen {r.margen_v} px: quedan debajo de la descripcion y los botones "
                           f"(minimo {round(f.alto * ZONA_ABAJO)}).")
    if vertical and s.activo:
        mv = margenes(s, f.alto)[2]
        if s.alineacion <= 3 and mv < f.alto * ZONA_ABAJO_TEXTO:
            errores.append(f"Subtitulos abajo con margen {mv} px: la descripcion de Instagram los tapa "
                           f"(minimo {round(f.alto * ZONA_ABAJO_TEXTO)}).")
        if s.alineacion >= 7 and mv < f.alto * ZONA_ARRIBA:
            errores.append(f"Subtitulos arriba con margen {mv} px: quedan debajo de la barra de Instagram "
                           f"(minimo {round(f.alto * ZONA_ARRIBA)}).")
    # Al centro (alineacion 4 a 6) el motor ignora margen_vertical: el texto queda a la mitad de la pantalla
    if s.activo and 4 <= s.alineacion <= 6:
        avisos.append(f"Subtitulos al centro (alineacion {s.alineacion}): el texto queda a la mitad de la pantalla "
                      f"({round(f.alto / 2)} px de arriba) y subtitulos.margen_vertical ({s.margen_vertical}) no se usa. "
                      "Si quieres una altura concreta, usa alineacion 2 (abajo) con margen_vertical = distancia desde abajo.")
    # Audio
    a = tpl.audio
    if not -18 <= a.objetivo_lufs <= -12:
        errores.append(f"Volumen objetivo {a.objetivo_lufs} LUFS fuera de lo normal para redes (entre -18 y -12).")
    if a.pico_max_dbtp > -1:
        errores.append(f"Pico maximo {a.pico_max_dbtp} dBTP: tiene que ser -1 o menos para que no distorsione.")
    # Archivos (fuentes, LUT)
    faltan = missing_assets(tpl, Path(templates_dir))
    if faltan:
        errores.append("Faltan archivos del estilo: " + ", ".join(faltan))
    # Receta de la muestra (0.3.42): graficos y margen de subtitulos en la interfaz de Instagram
    if receta is not None:
        base_g = Path(receta).parent if not isinstance(receta, dict) else None
        e_r, a_r = revisar_receta(receta, tpl, base_g)
        errores += e_r
        avisos += a_r

    cambios: list[str] = []
    try:
        base_tpl = cargar(base, Path(templates_dir))
        cambios = _cambios(base_tpl.model_dump(exclude={"nombre", "descripcion"}), tpl.model_dump(exclude={"nombre", "descripcion"}))
    except TemplateError as e:
        avisos.append(f"No pude comparar con la base '{base}': {e}")
    return {"valida": not errores, "errores": errores, "avisos": avisos, "cambios": cambios}
