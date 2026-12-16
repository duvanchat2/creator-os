"""Receta de un clip: las decisiones (que cortar, que musica). Mismo formato que clips.json de Dylan.

Solo se aceptan los campos que el taller sabe ejecutar. Un campo desconocido o todavia no
soportado (guion, seek, rt, cy, cy_kf, noautorotate, grade, subs_aparte...) falla con un
mensaje claro en vez de ignorarse, para no entregar un clip distinto al pedido.
"""
import re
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
    escribir: bool = False  # 0.3.46: el texto aparece letra por letra, como escrito a maquina


class RotuloReceta(BaseModel):
    """0.3.41 · Rotulo en un tramo, en segundos DEL CLIP entregado. `sub` = segunda linea mas pequena."""
    model_config = ConfigDict(extra="forbid")
    desde: float = Field(ge=0)
    hasta: float = Field(gt=0)
    texto: str = Field(min_length=1, max_length=60)
    sub: str | None = Field(default=None, max_length=60)
    escribir: bool = False  # 0.3.46: el texto aparece letra por letra, como escrito a maquina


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


MIN_REGION = 0.2  # una region mas chica que esto (del ancho o del alto) deja una imagen que no sirve


class RegionReceta(BaseModel):
    """0.3.46 · Zona del video ORIGINAL que se usa, para grabaciones con pantalla dividida (guion arriba y la persona abajo,
    la persona a un lado...). x0, y0, x1, y1 = fracciones de 0 a 1 del ancho y del alto del bruto.
    ajuste: `llenar` recorta la zona al formato del clip (puede agrandar la imagen); `centrar` la deja a lo ancho
    sobre una copia borrosa de si misma (agranda menos que `llenar`; si la zona ocupa todo el ancho, no agranda nada)."""
    model_config = ConfigDict(extra="forbid")
    x0: float = Field(default=0.0, ge=0, le=1)
    y0: float = Field(default=0.0, ge=0, le=1)
    x1: float = Field(default=1.0, ge=0, le=1)
    y1: float = Field(default=1.0, ge=0, le=1)
    ajuste: Literal["llenar", "centrar"] = "llenar"

    @model_validator(mode="after")
    def _zona(self):
        if self.x1 - self.x0 < MIN_REGION or self.y1 - self.y0 < MIN_REGION:
            raise ValueError(f"region invalida [{self.x0:g}, {self.y0:g}, {self.x1:g}, {self.y1:g}]: tiene que medir al "
                             f"menos {MIN_REGION:.0%} del ancho y del alto (x1 > x0, y1 > y0)")
        return self


class MarcoReceta(BaseModel):
    """0.3.46 · Marco de camara «REC»: cuatro esquinas, un punto que parpadea y la palabra REC. Se dibuja siempre
    dentro de las zonas seguras de Instagram (no toca la barra de arriba, la descripcion ni los botones).
    desde / hasta = segundos DEL CLIP; sin `hasta` dura todo el clip. etiqueta: el punto y la palabra REC van
    arriba a la izquierda, o abajo si el gancho o los rotulos ocupan lo de arriba (auto) o si el video ya trae texto ahi."""
    model_config = ConfigDict(extra="forbid")
    tipo: Literal["rec"] = "rec"
    desde: float = Field(default=0.0, ge=0)
    hasta: float | None = Field(default=None, gt=0)
    texto: str = Field(default="REC", min_length=1, max_length=12)
    color: str = "#FF2D2D"  # color del punto
    etiqueta: Literal["auto", "arriba", "abajo"] = "auto"  # donde van el punto y la palabra REC; auto = lejos del gancho y los rotulos

    @model_validator(mode="after")
    def _ok(self):
        if not re.match(r"^#[0-9a-fA-F]{6}$", self.color):
            raise ValueError(f"color invalido «{self.color}»: usa #RRGGBB")
        if self.hasta is not None and self.hasta <= self.desde:
            raise ValueError(f"marco invalido [{self.desde}, {self.hasta}]: el final debe ser mayor que el inicio")
        return self


class ZoomReceta(BaseModel):
    """0.3.46 · Zoom de camara: la imagen se acerca poco a poco, se queda y vuelve. desde / hasta en segundos DEL CLIP.
    escala = cuanto se acerca (1,2 = 20 %). foco_x / foco_y = hacia que punto del cuadro (0 a 1; 0,5 / 0,4 = el centro,
    un poco arriba, donde suele estar la cara). entrada_s = lo que tarda en acercarse y en volver."""
    model_config = ConfigDict(extra="forbid")
    desde: float = Field(ge=0)
    hasta: float = Field(gt=0)
    escala: float = Field(default=1.2, ge=1.05, le=2.0)
    foco_x: float = Field(default=0.5, ge=0, le=1)
    foco_y: float = Field(default=0.4, ge=0, le=1)
    entrada_s: float = Field(default=0.5, ge=0.1, le=2.0)


class PanelReceta(BaseModel):
    """0.3.46 · Un panel de la pantalla partida: una zona del video original (todo el cuadro si no se dice)."""
    model_config = ConfigDict(extra="forbid")
    region: RegionReceta = RegionReceta()
    cx: float = Field(default=0.5, ge=0, le=1)   # centro horizontal del recorte cuando el ajuste es `llenar`


class PartidaReceta(BaseModel):
    """0.3.46 · Pantalla partida: dos paneles, cada uno con una zona del video original. `vertical` = uno arriba y otro
    abajo; `horizontal` = uno a cada lado. proporcion = lo que ocupa el primer panel (0,25 a 0,75). Sin desde / hasta
    dura todo el clip; con ellos, el resto del clip sigue normal."""
    model_config = ConfigDict(extra="forbid")
    paneles: list[PanelReceta] = Field(min_length=2, max_length=2)
    direccion: Literal["vertical", "horizontal"] = "vertical"
    proporcion: float = Field(default=0.5, ge=0.25, le=0.75)
    separador: bool = True   # una linea fina entre los dos paneles
    desde: float = Field(default=0.0, ge=0)
    hasta: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _tramo(self):
        if self.hasta is not None and self.hasta <= self.desde:
            raise ValueError(f"partida invalida [{self.desde}, {self.hasta}]: el final debe ser mayor que el inicio")
        return self


MIN_ZOOM_S = 0.6  # un zoom mas corto que esto no alcanza a notarse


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
    marco: MarcoReceta | None = None     # 0.3.46: marco de camara REC sobre el video
    zooms: list[ZoomReceta] = Field(default=[], max_length=8)   # 0.3.46: zoom de camara por tramo
    partida: PartidaReceta | None = None  # 0.3.46: pantalla partida (dos zonas del video)
    region: RegionReceta | None = None   # 0.3.46: zona del bruto que se usa (pantalla dividida); vacio = todo el video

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
        orden = sorted(self.zooms, key=lambda z: z.desde)
        for z in orden:
            if z.hasta - z.desde < MIN_ZOOM_S:
                raise ValueError(f"zoom invalido [{z.desde}, {z.hasta}]: tiene que durar al menos {MIN_ZOOM_S:g} s")
        for a, b in zip(orden, orden[1:]):
            if b.desde < a.hasta:
                raise ValueError(f"los zooms [{a.desde}, {a.hasta}] y [{b.desde}, {b.hasta}] se pisan: uno solo a la vez")
        for fin, seg in self.pausa:
            if fin < 0 or not 0 < seg <= MAX_PAUSA_S:
                raise ValueError(f"pausa invalida [{fin}, {seg}]: usa [fin, segundos] con 0 < segundos <= {MAX_PAUSA_S:g}")
        return self

    @property
    def tramos(self) -> list[Tramo]:
        return list(self.keep or self.piezas or [])
