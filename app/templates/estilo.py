"""Plantilla nueva a partir del estilo de un video de referencia (0.3.35, `cli.py plantilla-desde-estilo`).

Entradas:
  - informe.json de `analizar-estilo` (lo que se mide: formato, fps, ritmo, volumen).
  - observaciones.json del agente Editor (lo que se ve en los fotogramas: subtitulos, zoom, gancho).
    Formato exacto en docs/creator-os/MOTOR-0.3.35.md.
Se parte de una plantilla base (demo) y se cambia solo lo que viene. Cada dato que no es valido se deja como en
la base y se avisa; la plantilla final siempre pasa el esquema.
"""
import copy
import math
import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from app.templates.loader import NOMBRE, TemplateError, load_template
from app.templates.schema import HEX, MAX_PALABRAS_BLOQUE, Template

DIMENSIONES = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "4:3": (1440, 1080),
               "16:9": (1920, 1080)}
FPS_COMUNES = (24, 25, 30, 50, 60)
LUFS_MIN, LUFS_MAX = -16.0, -12.0
PLANO_RAPIDO_S = 2.5          # plano medio menor que esto = edicion rapida: pausas mas cortas
TAMANOS = {"chico": 0.026, "mediano": 0.034, "grande": 0.045}          # fraccion del alto del lienzo
TAMANOS_GANCHO = {"chico": 0.042, "mediano": 0.05, "grande": 0.058}
TAMANO_REL = (0.015, 0.08)
POSICIONES = {"abajo": 2, "centro": 5, "arriba": 8}
ALTURA_REL = (0.0, 0.45)      # distancia al borde (fraccion del alto) para subtitulos arriba o abajo
CLAVES = {"nombre", "descripcion", "subtitulos", "zoom", "gancho"}
CLAVES_SUB = {"activo", "posicion", "alineacion", "altura", "tamano", "color_texto", "color_borde", "mayusculas",
              "palabras_por_bloque", "resaltado"}
CLAVES_GANCHO = {"activo", "palabras_max", "duracion_s", "color_acento", "tamano", "posicion"}


class EstiloError(TemplateError):
    """El informe o las observaciones no se pueden usar."""


def _validar(d: dict) -> str | None:
    try:
        Template.model_validate(d)
        return None
    except ValidationError as e:
        return "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())


class _Armado:
    def __init__(self, base: dict):
        self.d = base
        self.avisos: list[str] = []
        self.cambios: list[str] = []

    def probar(self, que: str, valor_txt, aplicar) -> bool:
        """Aplica un cambio solo si la plantilla sigue siendo valida; si no, deja la base y avisa."""
        nuevo = copy.deepcopy(self.d)
        aplicar(nuevo)
        error = _validar(nuevo)
        if error:
            self.avisos.append(f"{que} «{valor_txt}» no cabe en la plantilla ({error}): queda el de la base.")
            return False
        self.d = nuevo
        return True

    def malo(self, que: str, valor, regla: str):
        self.avisos.append(f"{que} «{valor}» no es valido ({regla}): queda el de la base.")


def _bool(v) -> bool | None:
    return v if isinstance(v, bool) else None


def _numero(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _tamano_px(v, alto: int, tabla: dict) -> int | None:
    """«chico/mediano/grande» o fraccion del alto del lienzo (0,015 a 0,08) -> px."""
    if isinstance(v, str) and v.strip().lower() in tabla:
        return round(tabla[v.strip().lower()] * alto)
    n = _numero(v)
    if n is not None and TAMANO_REL[0] <= n <= TAMANO_REL[1]:
        return round(n * alto)
    return None


def _hex(v) -> str | None:
    return v.upper() if isinstance(v, str) and HEX.match(v.strip()) and v == v.strip() else None


def _formato(a: _Armado, inf: dict):
    f = a.d["formato"]
    ancho0, alto0 = f["ancho"], f["alto"]
    prop = inf.get("proporcion")
    if prop in DIMENSIONES:
        ancho, alto = DIMENSIONES[prop]
        if (ancho, alto) != (ancho0, alto0):
            esc = math.sqrt(ancho * alto / (ancho0 * alto0))  # el texto crece con el area, no con un solo lado
            fy, fx = alto / alto0, ancho / ancho0

            def aplicar(d):
                d["formato"].update(ancho=ancho, alto=alto)
                s = d["subtitulos"]
                s["tamano"] = max(1, round(s["tamano"] * esc))
                s["margen_vertical"] = round(s["margen_vertical"] * fy)
                s["margen_lateral"] = round(s["margen_lateral"] * fx)
                if s.get("zona_segura"):
                    z = s["zona_segura"]
                    z.update(arriba=round(z["arriba"] * fy), abajo=round(z["abajo"] * fy),
                             izquierda=round(z["izquierda"] * fx), derecha=round(z["derecha"] * fx))
                if d.get("gancho"):
                    d["gancho"]["tamano"] = max(1, round(d["gancho"]["tamano"] * esc))
            if a.probar("formato", prop, aplicar):
                a.cambios.append(f"formato {prop}: {ancho}x{alto}")
    else:
        a.malo("informe.proporcion", prop, f"usa {', '.join(DIMENSIONES)}")
    fps = _numero(inf.get("fps"))
    if fps is None or not 1 <= fps <= 120:
        a.malo("informe.fps", inf.get("fps"), "un numero entre 1 y 120")
        return
    cercano = min(FPS_COMUNES, key=lambda x: abs(x - fps))
    if abs(cercano - fps) > 1:
        a.avisos.append(f"la referencia va a {fps:g} fps: se usa {cercano} (el mas cercano de {FPS_COMUNES}).")
    if cercano != f["fps"] and a.probar("fps", cercano, lambda d: d["formato"].update(fps=cercano)):
        a.cambios.append(f"{cercano} fps")


def _ritmo(a: _Armado, inf: dict):
    """Conservador: con planos muy cortos, la regla de corte por defecto pasa a la de pausas mas cortas."""
    plano = _numero((inf.get("ritmo") or {}).get("plano_medio_s"))
    if plano is None:
        a.avisos.append("el informe no trae el ritmo de cortes: quedan las pausas de la base.")
        return
    if plano >= PLANO_RAPIDO_S:
        return
    reglas = a.d["cortes"]["reglas"]
    rapida = min(reglas, key=lambda k: reglas[k]["pausa_minima_s"])
    if rapida != a.d["cortes"]["regla_defecto"] and a.probar(
            "cortes.regla_defecto", rapida, lambda d: d["cortes"].update(regla_defecto=rapida)):
        a.cambios.append(f"ritmo rapido (plano medio {plano:g} s): regla de corte «{rapida}» "
                         f"(pausas de mas de {reglas[rapida]['pausa_minima_s']:g} s)")


def _audio(a: _Armado, inf: dict):
    lufs = _numero((inf.get("audio") or {}).get("lufs_integrado"))
    if lufs is None:
        a.avisos.append("el informe no trae el volumen: queda el de la base.")
    else:
        obj = min(LUFS_MAX, max(LUFS_MIN, round(lufs * 2) / 2))
        if obj != a.d["audio"]["objetivo_lufs"] and a.probar(
                "audio.objetivo_lufs", obj, lambda d: d["audio"].update(objetivo_lufs=obj)):
            a.cambios.append(f"volumen {obj:g} LUFS (la referencia mide {lufs:g})")
    if (inf.get("musica") or {}).get("probable"):
        a.cambios.append("la referencia parece tener musica de fondo: el Editor puede elegir una pista (receta.musica)")


def _subtitulos(a: _Armado, obs: dict):
    alto = a.d["formato"]["alto"]
    for k in sorted(set(obs) - CLAVES_SUB):
        a.avisos.append(f"subtitulos.{k} no se conoce: se ignora.")
    cambios: dict = {}
    if "activo" in obs:
        if _bool(obs["activo"]) is None:
            a.malo("subtitulos.activo", obs["activo"], "true o false")
        else:
            cambios["activo"] = obs["activo"]
    if "alineacion" in obs:
        n = obs["alineacion"]
        if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 9:
            cambios["alineacion"] = n
        else:
            a.malo("subtitulos.alineacion", n, "un entero de 1 a 9, numeracion ASS")
    elif "posicion" in obs:
        p = obs["posicion"]
        if isinstance(p, str) and p.strip().lower() in POSICIONES:
            cambios["alineacion"] = POSICIONES[p.strip().lower()]
        else:
            a.malo("subtitulos.posicion", p, "abajo, centro o arriba")
    if "altura" in obs:
        h = _numero(obs["altura"])
        if h is not None and ALTURA_REL[0] <= h <= ALTURA_REL[1]:
            cambios["margen_vertical"] = round(h * alto)
        else:
            a.malo("subtitulos.altura", obs["altura"], f"fraccion del alto entre {ALTURA_REL[0]:g} y {ALTURA_REL[1]:g}")
    if "tamano" in obs:
        px = _tamano_px(obs["tamano"], alto, TAMANOS)
        if px is None:
            a.malo("subtitulos.tamano", obs["tamano"],
                   f"chico, mediano, grande o una fraccion del alto entre {TAMANO_REL[0]:g} y {TAMANO_REL[1]:g}")
        else:
            cambios["tamano"] = px
    for k in ("color_texto", "color_borde"):
        if k in obs:
            c = _hex(obs[k])
            if c is None:
                a.malo(f"subtitulos.{k}", obs[k], "#RRGGBB")
            else:
                cambios[k] = c
    if "mayusculas" in obs:
        if _bool(obs["mayusculas"]) is None:
            a.malo("subtitulos.mayusculas", obs["mayusculas"], "true o false")
        else:
            cambios["mayusculas"] = obs["mayusculas"]
    if "palabras_por_bloque" in obs:
        n = obs["palabras_por_bloque"]
        if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= MAX_PALABRAS_BLOQUE:
            cambios["palabras_por_bloque"] = n
        else:
            a.malo("subtitulos.palabras_por_bloque", n, f"1 a {MAX_PALABRAS_BLOQUE}")
    if "resaltado" in obs:
        r = obs["resaltado"]
        color = _hex(r.get("color")) if isinstance(r, dict) else None
        if r is not None and color is None:
            a.malo("subtitulos.resaltado", r, "{color: \"#RRGGBB\"} o null")
        elif color:
            a.avisos.append(f"subtitulos.resaltado: el motor todavia no resalta palabras en los subtitulos; el color "
                            f"{color} se usa como acento del gancho si el gancho no trae otro.")
    for k, v in cambios.items():  # uno por uno: si uno no cabe (zona segura, etc.), los demas quedan
        if a.probar(f"subtitulos.{k}", v, lambda d, k=k, v=v: d["subtitulos"].update({k: v})):
            a.cambios.append(f"subtitulos.{k} = {v}")
    # Al centro (alineacion 4 a 6) el motor pone el texto a la mitad de la pantalla e ignora la altura
    if "altura" in obs and 4 <= a.d["subtitulos"].get("alineacion", 0) <= 6:
        a.avisos.append("subtitulos.altura: con los subtitulos al centro el motor ignora la altura y el texto queda a la mitad "
                        "de la pantalla. Para esa altura usa posicion «abajo» (alineacion 2): la altura es la distancia desde abajo.")


def _gancho(a: _Armado, obs, acento_resaltado: str | None):
    alto = a.d["formato"]["alto"]
    if not isinstance(obs, dict):
        a.malo("gancho", obs, "un objeto {activo, palabras_max, duracion_s, color_acento, tamano, posicion}")
        return
    for k in sorted(set(obs) - CLAVES_GANCHO):
        a.avisos.append(f"gancho.{k} no se conoce: se ignora.")
    g = dict(a.d.get("gancho") or {"activo": False, "palabras_max": 4, "duracion_s": 3, "color_acento": "#FFD400",
                                   "tamano": round(TAMANOS_GANCHO["grande"] * alto), "posicion": "centro"})
    if acento_resaltado and "color_acento" not in obs:
        g["color_acento"] = acento_resaltado
    if "activo" in obs:
        if _bool(obs["activo"]) is None:
            a.malo("gancho.activo", obs["activo"], "true o false")
        else:
            g["activo"] = obs["activo"]
    if "palabras_max" in obs:
        n = obs["palabras_max"]
        if isinstance(n, int) and not isinstance(n, bool) and 3 <= n <= 5:
            g["palabras_max"] = n
        else:
            a.malo("gancho.palabras_max", n, "3 a 5")
    if "duracion_s" in obs:
        n = _numero(obs["duracion_s"])
        if n is not None and 1 <= n <= 6:
            g["duracion_s"] = n
        else:
            a.malo("gancho.duracion_s", obs["duracion_s"], "1 a 6 segundos")
    if "color_acento" in obs:
        c = _hex(obs["color_acento"])
        if c is None:
            a.malo("gancho.color_acento", obs["color_acento"], "#RRGGBB")
        else:
            g["color_acento"] = c
    if "tamano" in obs:
        px = _tamano_px(obs["tamano"], alto, TAMANOS_GANCHO)
        if px is None:
            a.malo("gancho.tamano", obs["tamano"],
                   f"chico, mediano, grande o una fraccion del alto entre {TAMANO_REL[0]:g} y {TAMANO_REL[1]:g}")
        else:
            g["tamano"] = px
    if "posicion" in obs:
        p = obs["posicion"]
        if isinstance(p, str) and p.strip().lower() in POSICIONES:
            g["posicion"] = p.strip().lower()
        else:
            a.malo("gancho.posicion", p, "arriba, centro o abajo")
    if a.probar("gancho", g, lambda d: d.update(gancho=g)):
        a.cambios.append("gancho " + ("activo" if g["activo"] else "apagado")
                         + f" ({g['palabras_max']} palabras, {g['duracion_s']:g} s, acento {g['color_acento']})")


def _nombre(v) -> str:
    v = re.sub(r"[^a-z0-9_-]+", "-", str(v).lower()).strip("-_")[:64]
    return v if NOMBRE.match(v or "") else "estilo-propio"


def generar(informe: dict, observaciones: dict, base: str, templates_dir: Path) -> tuple[dict, list[str], list[str]]:
    """(datos de la plantilla, cambios hechos, avisos). La plantilla base debe existir y ser valida."""
    if not isinstance(informe, dict):
        raise EstiloError("el informe debe ser un objeto JSON (el informe.json de analizar-estilo)")
    if not isinstance(observaciones, dict):
        raise EstiloError("las observaciones deben ser un objeto JSON (ver docs/creator-os/MOTOR-0.3.35.md)")
    load_template(base, templates_dir)  # error claro si la base no existe o no es valida
    d = yaml.safe_load((templates_dir / f"{base}.yaml").read_text(encoding="utf-8"))
    a = _Armado(d)
    for k in sorted(set(observaciones) - CLAVES):
        a.avisos.append(f"observaciones.{k} no se conoce: se ignora.")
    a.d["nombre"] = _nombre(observaciones.get("nombre") or "estilo-propio")
    ref = informe.get("video") or "un video de referencia"
    a.d["descripcion"] = str(observaciones.get("descripcion") or f"Estilo propio a partir de {ref}")[:300]
    _formato(a, informe)
    _ritmo(a, informe)
    _audio(a, informe)
    sub = observaciones.get("subtitulos")
    acento = None
    if sub is not None:
        if isinstance(sub, dict):
            _subtitulos(a, sub)
            r = sub.get("resaltado")
            acento = _hex(r.get("color")) if isinstance(r, dict) else None
        else:
            a.malo("subtitulos", sub, "un objeto")
    if "zoom" in observaciones:
        z = observaciones["zoom"]
        if _bool(z) is None:
            a.malo("zoom", z, "true o false")
        elif z:
            a.avisos.append("zoom: el motor todavia no hace zooms; queda anotado en la descripcion.")
            a.d["descripcion"] += " (la referencia usa zooms)"
    if "gancho" in observaciones:
        _gancho(a, observaciones["gancho"], acento)
    elif acento and a.d.get("gancho"):
        _gancho(a, {}, acento)
    error = _validar(a.d)
    if error:  # no deberia pasar: cada cambio se probo
        raise EstiloError(f"la plantilla final no es valida: {error}")
    return a.d, a.cambios, a.avisos


def escribir(datos: dict, salida: Path, base: str, cambios: list[str]):
    cabecera = (f"# Plantilla creada por plantilla-desde-estilo a partir de «{base}» (Creator OS 0.3.35).\n"
                "# Las rutas (fuentes, LUT, musica) son relativas a templates/ del motor.\n"
                + "".join(f"# - {c}\n" for c in cambios) + "\n")
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(cabecera + yaml.safe_dump(datos, allow_unicode=True, sort_keys=False), encoding="utf-8")
