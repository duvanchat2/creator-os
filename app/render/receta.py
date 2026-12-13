"""Receta de un clip: las decisiones (que cortar, que musica). Mismo formato que clips.json de Dylan.

Solo se aceptan los campos que el taller sabe ejecutar. Un campo desconocido o todavia no
soportado (guion, seek, rt, cy, cy_kf, noautorotate, grade, subs_aparte...) falla con un
mensaje claro en vez de ignorarse, para no entregar un clip distinto al pedido.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Tramo = tuple[float, float]
MAX_PAUSA_S = 10.0
TOLERANCIA_PAUSA_S = 0.5  # `fin` de una pausa puede quedar hasta esto despues del final de un tramo


class GanchoReceta(BaseModel):
    """Texto del gancho de este clip (0.3.35). Solo se dibuja si la plantilla trae `gancho.activo: true`."""
    model_config = ConfigDict(extra="forbid")

    texto: str = Field(min_length=1, max_length=120)
    resaltar: str | None = Field(default=None, max_length=60)  # la palabra que va en el color de acento


class RotuloReceta(BaseModel):
    """0.3.41 · Rotulo en un tramo, en segundos DEL CLIP entregado. `sub` = segunda linea mas pequena."""
    model_config = ConfigDict(extra="forbid")
    desde: float = Field(ge=0)
    hasta: float = Field(gt=0)
    texto: str = Field(min_length=1, max_length=60)
    sub: str | None = Field(default=None, max_length=60)


class GraficoReceta(BaseModel):
    """0.3.41 · Imagen PNG del kit de la marca sobre el video, en segundos DEL CLIP. x, y = centro (0 a 1); ancho = fraccion."""
    model_config = ConfigDict(extra="forbid")
    archivo: str = Field(min_length=1)
    desde: float = Field(ge=0)
    hasta: float = Field(gt=0)
    x: float = Field(default=0.5, ge=0, le=1)
    y: float = Field(default=0.2, ge=0, le=1)
    ancho: float = Field(default=0.25, gt=0, le=0.6)


class FiltroReceta(BaseModel):
    """0.3.41 · Filtro de color en un tramo, en segundos DEL CLIP."""
    model_config = ConfigDict(extra="forbid")
    desde: float = Field(ge=0)
    hasta: float = Field(gt=0)
    tipo: Literal["bn", "calido", "frio"]


class Receta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str | None = None
    keep: list[Tramo] | None = None      # tramos elegidos; se recortan al silencio real
    piezas: list[Tramo] | None = None    # cortes verificados a mano; reemplazan el corte automatico
    cx: float = Field(default=0.5, ge=0, le=1)  # centro horizontal del recorte (0 a 1)
    reglas: str | None = None            # clave de plantilla.cortes.reglas; vacio = regla_defecto
    sin_huecos: bool = False             # apaga el corte de pausas (audio con ruido)
    pausa: list[tuple[float, float]] = []  # [fin, segundos]: silencio que se agrega tras el corte que contiene ese tiempo
    tope: list[float] = []               # cortes fijados a mano
    piso: list[float] = []               # inicios fijados a mano
    musica: str | None = None            # archivo dentro de la carpeta de musica de la plantilla
    mus_off: float = Field(default=0, ge=0)
    mus_lufs: float | None = None        # vacio = plantilla.audio.musica.lufs_defecto
    fix: dict[str, str] = {}             # {regex: reemplazo} sobre el texto de los subtitulos
    wfix: list[tuple[float, float, str]] = []
    saltos: list[float] = []
    minus: bool = False
    margen_v: int | None = None          # sobreescribe plantilla.subtitulos.margen_vertical
    fps: str | float | None = None       # "30000/1001" para brutos a 29,97
    mejorada: str | None = None          # voz mejorada (.wav), ruta dentro de MEDIA_DIR
    voz_I: float | None = None
    limitar_voz: bool = False
    slog: bool = True                    # False = material que no viene en log: solo el ultimo LUT
    gancho: GanchoReceta | None = None   # texto grande de los primeros segundos (plantilla: gancho)
    rotulos: list[RotuloReceta] = Field(default=[], max_length=30)   # 0.3.41 (plantilla: rotulos)
    graficos: list[GraficoReceta] = Field(default=[], max_length=12)  # 0.3.41 (plantilla: graficos)
    filtros: list[FiltroReceta] = Field(default=[], max_length=30)    # 0.3.41 (plantilla: filtros)

    @model_validator(mode="after")
    def _hay_tramos(self):
        if not (self.keep or self.piezas):
            raise ValueError("la receta necesita 'keep' o 'piezas'")
        for a, b in (self.keep or []) + (self.piezas or []):
            if b <= a:
                raise ValueError(f"tramo invalido [{a}, {b}]: el final debe ser mayor que el inicio")
        for x in [*self.rotulos, *self.graficos, *self.filtros]:
            if x.hasta <= x.desde:
                raise ValueError(f"tramo invalido [{x.desde}, {x.hasta}] en rotulos, graficos o filtros")
        for fin, seg in self.pausa:
            if fin < 0 or not 0 < seg <= MAX_PAUSA_S:
                raise ValueError(f"pausa invalida [{fin}, {seg}]: usa [fin, segundos] con 0 < segundos <= {MAX_PAUSA_S:g}")
        return self

    @property
    def tramos(self) -> list[Tramo]:
        return list(self.keep or self.piezas or [])
