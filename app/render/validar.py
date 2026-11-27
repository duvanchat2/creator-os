"""Validador de recetas que salen de la ficha Clips (fichas/clips.md).

Acepta lo que la persona copia del chat:
- un objeto con varias recetas, como clips.json de Dylan: {"C1138": {...}, "C1139": {...}};
- una sola receta: {"nombre": ..., "keep": [...]}.

Para cada clip dice si /render lo acepta (errores) y si cumple el criterio de la ficha (advertencias:
duracion de 15 a 90 s, momentos repetidos entre clips). Las advertencias no bloquean el render.
"""
from dataclasses import dataclass, field

from pydantic import ValidationError

from app.render.receta import Receta

DURACION_MIN_S = 15.0
DURACION_MAX_S = 90.0
CAMPOS_RECETA = set(Receta.model_fields)


@dataclass
class ResultadoClip:
    clave: str
    valida: bool
    duracion_s: float | None = None
    errores: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)
    receta: Receta | None = None

    def publico(self) -> dict:
        return {"clave": self.clave, "valida": self.valida, "duracion_s": self.duracion_s,
                "errores": self.errores, "advertencias": self.advertencias}


def _errores_pydantic(e: ValidationError) -> list[str]:
    out = []
    for x in e.errors():
        campo = ".".join(str(p) for p in x["loc"]) or "receta"
        if x["type"] == "extra_forbidden":
            msg = "campo no soportado por el taller"
        elif x["type"] == "missing":
            msg = "falta este campo"
        else:
            msg = x["msg"].removeprefix("Value error, ")
        out.append(f"{campo}: {msg}")
    return out


def separar_recetas(datos) -> dict[str, object]:
    """Un objeto con varias recetas -> {clave: receta}; una sola receta -> {"clip": receta}."""
    if not isinstance(datos, dict) or not datos:
        raise ValueError("se esperaba un objeto JSON con una receta o con varias recetas por clave")
    if set(datos) & CAMPOS_RECETA:
        return {"clip": datos}
    return dict(datos)


def duracion(receta: Receta) -> float:
    """Lo que dura el clip: los cortes (`piezas`) si vienen; si no, los tramos de `keep`."""
    return round(sum(b - a for a, b in (receta.piezas or receta.keep or [])), 2)


def _se_cruzan(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def validar_recetas(datos, validar_plantilla=None) -> list[ResultadoClip]:
    """Valida todas las recetas. `validar_plantilla(receta)` (opcional) revisa contra la plantilla
    y devuelve advertencias, o lanza una excepcion con el motivo."""
    resultados = []
    for clave, bruto in separar_recetas(datos).items():
        r = ResultadoClip(clave=str(clave), valida=False)
        if not isinstance(bruto, dict):
            r.errores.append("la receta tiene que ser un objeto JSON")
            resultados.append(r)
            continue
        try:
            receta = Receta.model_validate(bruto)
        except ValidationError as e:
            r.errores.extend(_errores_pydantic(e))
            resultados.append(r)
            continue
        r.receta = receta
        r.duracion_s = duracion(receta)
        if not DURACION_MIN_S <= r.duracion_s <= DURACION_MAX_S:
            r.advertencias.append(
                f"dura {r.duracion_s:g} s: la ficha pide clips de {DURACION_MIN_S:g} a {DURACION_MAX_S:g} s")
        if validar_plantilla is not None:
            try:
                r.advertencias.extend(validar_plantilla(receta) or [])
            except Exception as e:  # el motivo va al reporte; nada se ignora en silencio
                r.errores.append(str(e))
        r.valida = not r.errores
        resultados.append(r)

    validas = [r for r in resultados if r.receta is not None]
    for i, x in enumerate(validas):
        for y in validas[i + 1:]:
            if any(_se_cruzan(a, b) for a in x.receta.tramos for b in y.receta.tramos):
                x.advertencias.append(f"reusa momentos del clip {y.clave}")
                y.advertencias.append(f"reusa momentos del clip {x.clave}")
    return resultados


def resumen(resultados: list[ResultadoClip]) -> dict:
    return {"valida": bool(resultados) and all(r.valida for r in resultados),
            "clips": [r.publico() for r in resultados]}


def lineas_reporte(out: dict) -> list[str]:
    """El resumen como texto para la consola (lo usan scripts/validar_recetas.py y app/cli.py)."""
    lineas = []
    for c in out["clips"]:
        marca = "OK " if c["valida"] else "MAL"
        dur = f"{c['duracion_s']:g} s" if c["duracion_s"] is not None else "-"
        lineas.append(f"[{marca}] {c['clave']} ({dur})")
        lineas += [f"      error: {e}" for e in c["errores"]]
        lineas += [f"      aviso: {w}" for w in c["advertencias"]]
    lineas.append("Todas validas." if out["valida"] else "Hay recetas con errores.")
    return lineas
