"""Esquema de una plantilla de estilo.

Regla del proyecto: el render no lleva ningun valor de estilo en el codigo. Por eso ningun
campo tiene valor por defecto: si la plantilla no lo define, es un error, no un estilo oculto.
"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")  # una errata en el YAML falla, no se ignora


def _ruta_segura(p: str) -> str:
    if p.startswith(("/", "\\")) or ".." in p.replace("\\", "/").split("/") or re.match(r"^[A-Za-z]:", p):
        raise ValueError(f"ruta no permitida (debe ser relativa a la carpeta de plantillas): {p}")
    return p


class Formato(_Estricto):
    ancho: int = Field(gt=0)
    alto: int = Field(gt=0)
    fps: float = Field(gt=0)
    recorte: Literal["cx", "centro"]


class Color(_Estricto):
    lut: list[str]  # vacio = sin LUT

    @field_validator("lut")
    @classmethod
    def _rutas(cls, v):
        return [_ruta_segura(x) for x in v]


class Subtitulos(_Estricto):
    activo: bool
    fuente: str
    carpeta_fuentes: str | None
    tamano: int = Field(gt=0)
    color_texto: str
    color_borde: str
    grosor_borde: float = Field(ge=0)
    sombra: float = Field(ge=0)
    color_sombra: str
    opacidad_sombra: float = Field(ge=0, le=1)
    alineacion: int = Field(ge=1, le=9)
    margen_lateral: int = Field(ge=0)
    margen_vertical: int = Field(ge=0)
    max_caracteres_bloque: int = Field(gt=0)
    animacion: Literal["ninguna"]

    @field_validator("color_texto", "color_borde", "color_sombra")
    @classmethod
    def _hex(cls, v):
        if not HEX.match(v):
            raise ValueError(f"color invalido, usa #RRGGBB: {v}")
        return v

    @field_validator("carpeta_fuentes")
    @classmethod
    def _carpeta(cls, v):
        return None if v is None else _ruta_segura(v)


class Musica(_Estricto):
    carpeta: str
    lufs_defecto: float = Field(lt=0)
    fade_in_s: float = Field(ge=0)
    fade_out_s: float = Field(ge=0)

    @field_validator("carpeta")
    @classmethod
    def _carpeta(cls, v):
        return _ruta_segura(v)


class Audio(_Estricto):
    objetivo_lufs: float = Field(lt=0)
    pico_max_dbtp: float = Field(le=0)
    rango_lra: float = Field(gt=0)
    limitador_mezcla: float = Field(gt=0, le=1)
    musica: Musica


class ReglaCorte(_Estricto):
    pausa_minima_s: float = Field(gt=0)
    cola_s: float = Field(ge=0)
    cabeza_s: float = Field(ge=0)
    # 0 = el clip termina pegado a la voz. Mayor que 0 = deja ese tiempo de respiro tras la ultima palabra.
    final_extra_s: float = Field(ge=0)


class Cortes(_Estricto):
    regla_defecto: str
    percentil_ruido: float = Field(ge=0, le=100)
    umbral_sobre_ruido_db: float = Field(gt=0)
    paso_s: float = Field(gt=0)
    radio_valle_s: float = Field(gt=0)          # cada corte se ajusta al valle de energia mas cercano, a +-este tiempo
    respiro_tolerancia_s: float = Field(gt=0)   # con final_extra_s > 0, el respiro final puede variar +-este tiempo
    golpe_max_s: float = Field(gt=0)            # un golpe de voz de hasta esta duracion, seguido de un valle y la palabra, es un conteo
    fade_in_pieza_s: float = Field(ge=0)
    fade_out_pieza_s: float = Field(ge=0)
    reglas: dict[str, ReglaCorte]

    @model_validator(mode="after")
    def _regla_existe(self):
        if self.regla_defecto not in self.reglas:
            raise ValueError(f"regla_defecto '{self.regla_defecto}' no esta en reglas ({list(self.reglas)})")
        return self


class Salida(_Estricto):
    codec_video: str
    preset: str
    crf: int = Field(ge=0, le=51)
    formato_pixel: str
    codec_audio: str
    bitrate_audio: str


class Template(_Estricto):
    nombre: str
    descripcion: str
    formato: Formato
    color: Color
    subtitulos: Subtitulos
    audio: Audio
    cortes: Cortes
    salida: Salida
