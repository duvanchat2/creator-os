"""0.3.41 · Validador del estilo de un cliente (capa 2 del Editor por capas).

El Director de edicion arma el estilo de cada cliente en `<carpeta>/estilo/plantilla.yaml` (o una propuesta nueva).
Antes de mostrar la muestra al cliente, este validador revisa que el estilo:
- pase el esquema de plantillas (solo bloques que existen, con sus limites);
- no viva dentro de templates/ del motor (la capa 0 y 1 no se tocan);
- tenga letra legible y fuera de la interfaz de Instagram;
- deje el audio dentro de lo que se mide al final;
- encuentre sus fuentes y LUT.
Devuelve errores (no se puede usar) y avisos (se puede, pero hay que mirarlo), y la lista de cambios frente a la base.
"""
from __future__ import annotations

from pathlib import Path

from app.templates.loader import TemplateError, cargar, load_template_file, missing_assets


def _lum(hexcolor: str) -> float:
    def canal(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def contraste(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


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


def validar(archivo: Path, templates_dir: Path, base: str = "demo") -> dict:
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

    f, s = tpl.formato, tpl.subtitulos
    vertical = f.alto > f.ancho
    # Letra legible
    if s.activo and s.tamano < f.alto * 0.02:
        errores.append(f"Subtitulos de {s.tamano} px: muy pequenos para un lienzo de {f.alto} px de alto "
                       f"(minimo {round(f.alto * 0.02)}).")
    if s.grosor_borde == 0 and s.sombra == 0:
        avisos.append("Subtitulos sin borde ni sombra: sobre fondos claros pueden no leerse.")
    elif s.grosor_borde > 0 and contraste(s.color_texto, s.color_borde) < 3:
        avisos.append(f"Poco contraste entre el texto y el borde de los subtitulos ({contraste(s.color_texto, s.color_borde)}:1).")
    r = tpl.rotulos
    if r and r.activo:
        if r.tamano < f.alto * 0.015:
            errores.append(f"Rotulos de {r.tamano} px: muy pequenos (minimo {round(f.alto * 0.015)}).")
        if r.tamano_sub < f.alto * 0.011:
            errores.append(f"La segunda linea de los rotulos ({r.tamano_sub} px) es muy pequena (minimo {round(f.alto * 0.011)}).")
        # Zona segura de Instagram en 9:16: arriba la barra (~13 %), abajo la descripcion y botones (~31 %)
        if vertical and r.posicion == "arriba" and r.margen_v < f.alto * 0.13:
            errores.append(f"Rotulos arriba con margen {r.margen_v} px: quedan debajo de la barra de Instagram "
                           f"(minimo {round(f.alto * 0.13)}).")
        if vertical and r.posicion == "abajo" and r.margen_v < f.alto * 0.31:
            errores.append(f"Rotulos abajo con margen {r.margen_v} px: quedan debajo de la descripcion y los botones "
                           f"(minimo {round(f.alto * 0.31)}).")
    if vertical and s.activo and s.alineacion <= 3 and s.margen_vertical < f.alto * 0.18 and s.zona_segura is None:
        avisos.append(f"Subtitulos abajo con margen {s.margen_vertical} px: la descripcion de Instagram puede taparlos.")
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

    cambios: list[str] = []
    try:
        base_tpl = cargar(base, Path(templates_dir))
        cambios = _cambios(base_tpl.model_dump(exclude={"nombre", "descripcion"}), tpl.model_dump(exclude={"nombre", "descripcion"}))
    except TemplateError as e:
        avisos.append(f"No pude comparar con la base '{base}': {e}")
    return {"valida": not errores, "errores": errores, "avisos": avisos, "cambios": cambios}
