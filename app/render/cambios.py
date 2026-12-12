"""Cambios manuales del Estudio de video (`editar --cambios <json>`), contrato 0.3.34.

Cada cambio trae tiempos en segundos del clip ENTREGADO. Aqui se pasan a tiempos del video original con
los tramos (piezas) y pausas con que se armo ese clip, y salen las piezas nuevas:
- recortar {desde, hasta}: dejar solo ese tramo (varios recortar = se juntan).
- quitar {desde, hasta}: sacar ese tramo.
- subtitulo {en, de, a}: en el bloque de subtitulo que se ve en `en`, la palabra `de` pasa a ser `a`
  (se guarda como `wfix` de la receta, asi solo cambia esa aparicion).
- nota: la interpreta el agente Editor; el motor la ignora.

La receta que sale trae `piezas` fijas (sin volver a buscar el silencio): una segunda ronda de cambios
sobre la version nueva se aplica con esa receta y sus tiempos coinciden.
"""
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from app.render import subs
from app.render.receta import MAX_PAUSA_S, Receta
from app.templates.schema import Subtitulos

TOLERANCIA_S = 0.05     # un `hasta` hasta esto despues del final del clip se toma como el final
MIN_PIEZA_S = 0.06      # un pedazo mas corto que esto no se conserva (es un borde, no contenido)
MIN_CLIP_S = 0.5        # si los cambios dejan menos que esto, es un error
RADIO_BLOQUE_S = 0.75   # `en` puede caer hasta esto fuera del bloque (el clic no es exacto)
SIGNOS = "¿¡.,?!:;\"'«»()…-"


class CambioError(ValueError):
    """Los cambios no se pueden aplicar: el mensaje se le muestra al cliente."""


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")  # la plataforma puede mandar campos propios (id, autor...)


class _Tramo(_Base):
    desde: float = Field(ge=0)
    hasta: float = Field(ge=0)

    @model_validator(mode="after")
    def _orden(self):
        if self.hasta <= self.desde:
            raise ValueError(f"'hasta' ({self.hasta:g}) debe ser mayor que 'desde' ({self.desde:g})")
        return self


class Recortar(_Tramo):
    tipo: Literal["recortar"]


class Quitar(_Tramo):
    tipo: Literal["quitar"]


class SubtituloCambio(_Base):
    tipo: Literal["subtitulo"]
    en: float = Field(ge=0)
    de: str = Field(min_length=1)
    a: str  # vacio = borrar la palabra

    @model_validator(mode="after")
    def _palabra(self):
        if not _tokens(self.de):
            raise ValueError("'de' no trae ninguna palabra")
        return self


class Nota(_Base):
    tipo: Literal["nota"]
    en: float | None = None
    texto: str | None = None


class Musica(_Base):
    """0.3.40 · Cambiar la musica: `archivo` de la carpeta de musica de la plantilla, o vacio/None = sin musica."""
    tipo: Literal["musica"]
    archivo: str | None = None

    @model_validator(mode="after")
    def _archivo(self):
        a = (self.archivo or "").strip()
        if a and ("/" in a or "\\" in a or a.startswith(".")):
            raise ValueError("'archivo' debe ser solo el nombre del archivo de musica")
        self.archivo = a or None
        return self


class Duracion(_Base):
    """0.3.40 · Que el clip dure unos segundos. No lo aplica el motor: el Editor lo convierte en recortar/quitar."""
    tipo: Literal["duracion"]
    segundos: float = Field(gt=0, le=600)


Cambio = Annotated[Union[Recortar, Quitar, SubtituloCambio, Nota, Musica, Duracion], Field(discriminator="tipo")]
_ADAPTADOR = TypeAdapter(Cambio)
TIPOS = ("recortar", "quitar", "subtitulo", "nota", "musica", "duracion")


def leer(datos) -> list:
    """Lista de cambios desde el JSON: una lista, o el pedido completo con la clave `cambios`."""
    if isinstance(datos, dict) and "cambios" in datos:
        datos = datos["cambios"]
    if not isinstance(datos, list):
        raise CambioError("se esperaba una lista de cambios (o un objeto con la clave 'cambios')")
    out = []
    for i, c in enumerate(datos, 1):
        tipo = c.get("tipo") if isinstance(c, dict) else None
        if tipo not in TIPOS:
            raise CambioError(f"cambio {i}: tipo '{tipo}' no soportado (usa: {', '.join(TIPOS)})")
        try:
            out.append(_ADAPTADOR.validate_python(c))
        except ValidationError as e:
            x = e.errors()[0]
            campo = ".".join(str(p) for p in x["loc"][1:]) or tipo
            msg = "falta este campo" if x["type"] == "missing" else x["msg"].removeprefix("Value error, ")
            raise CambioError(f"cambio {i} ({tipo}): {campo}: {msg}") from e
    return out


def _norm(t: str) -> str:
    return t.strip(SIGNOS).lower()


def _tokens(texto: str) -> list[str]:
    return [n for n in (_norm(x) for x in texto.split()) if n]


def _linea(pieces, pausas) -> tuple[list[tuple[float, float, bool, float]], float]:
    """Linea de tiempo del clip: [(inicio, fin, es_pieza, origen)], duracion. Igual que subs.a_salida:
    la pausa de una pieza va justo despues de ella; `origen` de una pausa es el final de su pieza."""
    segs, acc = [], 0.0
    for k, (p, q) in enumerate(pieces):
        segs.append((acc, acc + q - p, True, p))
        acc += q - p
        if pausas.get(k):
            segs.append((acc, acc + pausas[k], False, q))
            acc += pausas[k]
    return segs, acc


def _fmt(t: float) -> str:
    return f"{t:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _revisar(i: int, c, dur: float) -> tuple[float, float] | None:
    if isinstance(c, (Recortar, Quitar)):
        if c.desde >= dur or c.hasta > dur + TOLERANCIA_S:
            raise CambioError(f"cambio {i} ({c.tipo}): el tramo {_fmt(c.desde)}–{_fmt(c.hasta)} s queda fuera "
                              f"del clip, que dura {_fmt(dur)} s")
        return c.desde, min(c.hasta, dur)
    if isinstance(c, SubtituloCambio) and c.en > dur + TOLERANCIA_S:
        raise CambioError(f"cambio {i} (subtitulo): el segundo {_fmt(c.en)} queda fuera del clip, que dura "
                          f"{_fmt(dur)} s")
    return None


def _restar(base: list[tuple[float, float]], a: float, b: float) -> list[tuple[float, float]]:
    out = []
    for x, y in base:
        if b <= x or a >= y:
            out.append((x, y))
            continue
        if a > x:
            out.append((x, a))
        if b < y:
            out.append((b, y))
    return out


def _unir(tramos: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(tramos):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def _cortar(pieces, pausas, quedan: list[tuple[float, float]]):
    """Piezas y pausas nuevas: solo lo que cae dentro de `quedan` (tiempos del clip)."""
    segs, _ = _linea(pieces, pausas)
    nuevas: list[tuple[float, float]] = []
    npausas: dict[int, float] = {}
    for ini, fin, es_pieza, origen in segs:
        for x, y in quedan:
            a, b = max(ini, x), min(fin, y)
            if b - a <= 1e-6:
                continue
            if es_pieza:
                if b - a >= MIN_PIEZA_S:
                    nuevas.append((round(origen + a - ini, 3), round(origen + b - ini, 3)))
            elif nuevas:  # una pausa antes de la primera pieza no tiene a que pegarse
                k = len(nuevas) - 1
                npausas[k] = round(min(MAX_PAUSA_S, npausas.get(k, 0.0) + b - a), 3)
    return nuevas, npausas


def _subtitulo(i: int, c: SubtituloCambio, chunks, spans) -> tuple[float, float, str]:
    """wfix [inicio, fin, texto] que cambia la palabra `de` del bloque visible en `en`."""
    if not chunks:
        raise CambioError(f"cambio {i} (subtitulo): el clip no tiene subtitulos")
    dist = [0.0 if t0 - TOLERANCIA_S <= c.en <= t1 else min(abs(c.en - t0), abs(c.en - t1)) for t0, t1 in spans]
    orden = sorted((d, k) for k, d in enumerate(dist) if d <= RADIO_BLOQUE_S)
    buscado = _tokens(c.de)
    n = len(buscado)
    for _, k in orden:
        ws = chunks[k]
        for j in range(len(ws) - n + 1):
            if [_norm(w[0]) for w in ws[j:j + n]] == buscado:
                primero, ultimo = ws[j][0], ws[j + n - 1][0]
                antes = primero[:len(primero) - len(primero.lstrip(SIGNOS))]
                despues = ultimo[len(ultimo.rstrip(SIGNOS)):]
                texto = f"{antes}{c.a.strip()}{despues}" if c.a.strip() else ""
                return ws[j][1], ws[j + n - 1][2], texto
    cerca = min(range(len(spans)), key=lambda k: dist[k])
    visto = " ".join(w[0] for w in chunks[cerca])
    raise CambioError(f"cambio {i} (subtitulo): no encontre «{c.de}» en el subtitulo del segundo {_fmt(c.en)} "
                      f"(dice: «{visto}»)")


def aplicar(cambios: list, receta: Receta, pieces, pausas: dict[int, float], words,
            sub: Subtitulos) -> tuple[Receta, list[tuple[float, float]], dict[int, float]]:
    """(receta nueva con `piezas` fijas, piezas, pausas). `pieces`/`pausas`/`words` son los del clip entregado."""
    _, dur = _linea(pieces, pausas)
    recortes, quitas, wfix = [], [], []
    for i, c in enumerate(cambios, 1):
        tramo = _revisar(i, c, dur)
        if isinstance(c, Recortar):
            recortes.append(tramo)
        elif isinstance(c, Quitar):
            quitas.append(tramo)

    hay_sub = any(isinstance(c, SubtituloCambio) for c in cambios)
    if hay_sub:
        chunks = subs.trozos(words, receta.tramos, receta, sub.max_caracteres_bloque,
                             sub.palabras_por_bloque) if sub.activo else []
        spans = subs.tiempos(chunks, pieces, pausas)
        for i, c in enumerate(cambios, 1):
            if isinstance(c, SubtituloCambio):
                wfix.append(_subtitulo(i, c, chunks, spans))

    if recortes or quitas:
        quedan = _unir(recortes) if recortes else [(0.0, dur)]
        for a, b in quitas:
            quedan = _restar(quedan, a, b)
        pieces, pausas = _cortar(pieces, pausas, quedan)
        _, nueva = _linea(pieces, pausas)
        if nueva < MIN_CLIP_S:
            raise CambioError(f"con estos cambios el clip queda de {_fmt(nueva)} s: no queda nada que entregar")

    pausa_receta = []
    for k, seg in sorted(pausas.items()):
        p, q = pieces[k]
        sig = pieces[k + 1][0] if k + 1 < len(pieces) else q + 1
        fin = max(p, min((p + q) / 2, sig - 0.051))  # cae en esta pieza para asignar_pausas
        pausa_receta.append((round(fin, 3), seg))
    datos = receta.model_dump()
    datos.update(keep=None, piezas=[list(x) for x in pieces], pausa=pausa_receta,
                 wfix=[*receta.wfix, *wfix], tope=[], piso=[])
    for c in cambios:  # el ultimo cambio de musica manda
        if isinstance(c, Musica):
            datos["musica"] = c.archivo
    return Receta.model_validate(datos), list(pieces), dict(pausas)


def resumen(cambios: list) -> str:
    cuenta: dict[str, int] = {}
    for c in cambios:
        cuenta[c.tipo] = cuenta.get(c.tipo, 0) + 1
    return ", ".join(f"{n} {t}" for t, n in cuenta.items())
