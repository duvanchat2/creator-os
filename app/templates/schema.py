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


MAX_PALABRAS_BLOQUE = 3   # nunca mas de 3 palabras por pantalla
ALTO_LINEA = 1.2          # alto de una linea de subtitulo = tamano x esto (px del lienzo)


class ZonaSegura(_Estricto):
    """Margenes (px del lienzo) donde el subtitulo no entra: la cara (arriba) y lo que tapa el telefono."""
    arriba: int = Field(ge=0)
    abajo: int = Field(ge=0)
    izquierda: int = Field(ge=0)
    derecha: int = Field(ge=0)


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
    animacion: Literal["ninguna", "suave", "rebote"]  # 0.3.41: "suave" = fundido corto; 0.3.43: "rebote" (solo con motor remotion)
    # Opcionales (0.3.34): si no estan, el resultado es el de siempre. Unica excepcion a "sin valor por defecto".
    palabras_por_bloque: int | None = Field(default=None, ge=1, le=MAX_PALABRAS_BLOQUE)  # manda sobre max_caracteres
    zona_segura: ZonaSegura | None = None
    mayusculas: bool | None = None  # 0.3.35: todo el subtitulo en MAYUSCULAS (vacio = como se transcribio)
    # 0.3.43 (opcionales; sin ellos el resultado es el de siempre): subtitulos animados con Remotion
    motor: Literal["libass", "remotion", "hyperframes"] | None = None  # vacio = libass (como siempre); 0.3.45: hyperframes
    color_resaltado: str | None = None                  # color de la palabra que se dice (solo remotion); vacio = sin resaltar

    @field_validator("color_texto", "color_borde", "color_sombra")
    @classmethod
    def _hex(cls, v):
        if not HEX.match(v):
            raise ValueError(f"color invalido, usa #RRGGBB: {v}")
        return v

    @field_validator("color_resaltado")
    @classmethod
    def _hex_resaltado(cls, v):
        if v is not None and not HEX.match(v):
            raise ValueError(f"color invalido, usa #RRGGBB: {v}")
        return v

    @model_validator(mode="after")
    def _solo_remotion(self):
        if self.motor not in ("remotion", "hyperframes") and (self.color_resaltado is not None or self.animacion == "rebote"):
            raise ValueError("color_resaltado y animacion: rebote solo funcionan con subtitulos.motor: remotion o hyperframes")
        return self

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
    # 0.3.34 (opcionales: sin ellos el audio sale igual que antes)
    ducking_db: float | None = Field(default=None, ge=0, le=40)   # cuanto baja la musica mientras se habla
    pico_real_max: float | None = Field(default=None, le=0)       # techo de pico real (dBTP) medido en el MP4 final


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


class Revision(_Estricto):
    """Revisiones del corte (0.3.34). Si la plantilla no trae `revision`, no se hace ninguna."""
    microcortes: bool                                  # busca caidas de 20-50 ms del microfono y avisa
    reparar_microcortes: bool                          # y las repara cuando es seguro
    fin_palabra_min_s: float = Field(ge=0, le=0.3)     # cada tramo termina al menos esto tras la ultima palabra
    saltos_imagen: bool                                # mide la diferencia de imagen en cada union y avisa
    salto_umbral: float = Field(gt=1)                  # veces sobre el movimiento normal que cuenta como brusco


class Gancho(_Estricto):
    """Texto grande de 3 a 5 palabras en los primeros segundos (0.3.35). Mientras dura, reemplaza los subtitulos.
    Usa la fuente, el color y el borde de `subtitulos`; una palabra va en `color_acento`."""
    activo: bool
    palabras_max: int = Field(ge=3, le=5)
    duracion_s: float = Field(ge=1, le=6)
    color_acento: str
    tamano: int = Field(gt=0)
    posicion: Literal["arriba", "centro", "abajo"]

    @field_validator("color_acento")
    @classmethod
    def _hex(cls, v):
        if not HEX.match(v):
            raise ValueError(f"color invalido, usa #RRGGBB: {v}")
        return v


# ---------- 0.3.41 · bloques del Editor por capas (opcionales: sin la seccion o con activo: false, el render no cambia) ----------
class Rotulos(_Estricto):
    """Texto pequeno fijo en un tramo (hora + paso, precio, nombre de producto). Lo pide la receta en `rotulos`."""
    activo: bool
    fuente: str | None = None        # vacio = la de subtitulos
    tamano: int = Field(gt=0)
    tamano_sub: int = Field(gt=0)    # la segunda linea (el paso debajo de la hora)
    color_texto: str
    color_sub: str
    posicion: Literal["arriba", "centro", "abajo"]
    margen_v: int = Field(ge=0)

    @field_validator("color_texto", "color_sub")
    @classmethod
    def _hex(cls, v):
        if not HEX.match(v):
            raise ValueError(f"color invalido, usa #RRGGBB: {v}")
        return v


class Graficos(_Estricto):
    """Imagenes PNG del kit de la marca (logo, sello, estrella) sobre el video en momentos clave. La receta dice cuales."""
    activo: bool
    ancho_max: float = Field(gt=0, le=0.6)   # fraccion del ancho del video
    max_por_clip: int = Field(ge=1, le=12)


class Filtros(_Estricto):
    """Filtros de color por tramo (blanco y negro, calido, frio). La receta dice en que tramos."""
    activo: bool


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
    revision: Revision | None = None  # 0.3.34, opcional
    gancho: Gancho | None = None      # 0.3.35, opcional (sin la seccion o con activo: false, el render no cambia)
    rotulos: Rotulos | None = None    # 0.3.41, bloques opcionales
    graficos: Graficos | None = None
    filtros: Filtros | None = None

    @model_validator(mode="after")
    def _gancho_cabe(self):
        g = self.gancho
        # solo si se dibuja: un gancho apagado no cambia nada (y un lienzo chico de prueba debe seguir valiendo)
        if g is not None and g.activo and g.tamano * ALTO_LINEA * 2 > self.formato.alto / 2:
            raise ValueError(f"gancho.tamano ({g.tamano}) es demasiado grande para un lienzo de {self.formato.alto} px "
                             "de alto (dos lineas no pueden pasar de la mitad)")
        return self

    @model_validator(mode="after")
    def _zona_segura(self):
        s, f = self.subtitulos, self.formato
        z = s.zona_segura
        if z is None:
            return self
        if z.izquierda + z.derecha >= f.ancho:
            raise ValueError(f"subtitulos.zona_segura: izquierda + derecha ({z.izquierda + z.derecha}) no deja ancho "
                             f"libre en un lienzo de {f.ancho} px")
        linea = s.tamano * ALTO_LINEA
        if z.arriba + z.abajo + linea > f.alto:
            raise ValueError(f"subtitulos.zona_segura: arriba + abajo ({z.arriba + z.abajo}) no deja lugar para una "
                             f"linea de {linea:g} px en un lienzo de {f.alto} px")
        if s.alineacion <= 3 and max(s.margen_vertical, z.abajo) + linea > f.alto - z.arriba:
            raise ValueError(f"subtitulos.margen_vertical ({s.margen_vertical}) sube el subtitulo hasta la zona de "
                             f"arriba ({z.arriba} px): achica margen_vertical o zona_segura.arriba")
        if s.alineacion >= 7 and max(s.margen_vertical, z.arriba) + linea > f.alto - z.abajo:
            raise ValueError(f"subtitulos.margen_vertical ({s.margen_vertical}) baja el subtitulo hasta la zona de "
                             f"abajo ({z.abajo} px): achica margen_vertical o zona_segura.abajo")
        if 4 <= s.alineacion <= 6 and not z.arriba <= (f.alto - linea) / 2 <= f.alto - z.abajo - linea:
            raise ValueError("subtitulos.zona_segura: el subtitulo centrado queda dentro de la zona de arriba o de abajo")
        return self
