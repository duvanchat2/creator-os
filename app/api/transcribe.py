from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.media import resolve_video
from app.security import require_api_key
from app.transcribe.assemblyai import (
    AssemblyAITranscriber,
    TranscriberConfigError,
    TranscriberUpstreamError,
)
from app.transcribe.service import AudioExtractionError, Transcriber, crear_transcriber
from app.transcribe.texto import formatear

router = APIRouter()


@lru_cache
def get_transcriber() -> Transcriber | AssemblyAITranscriber:
    """Elige el motor segun TRANSCRIBER en el .env (por defecto faster-whisper)."""
    return crear_transcriber(get_settings())


class TranscribeRequest(BaseModel):
    video: str  # ruta dentro de MEDIA_DIR (relativa o absoluta)
    language: str | None = None  # por defecto, WHISPER_LANGUAGE
    # "json": palabras con tiempos + `texto` (para pegar en un chat). "texto": solo el texto, en text/plain.
    formato: Literal["json", "texto"] = "json"
    decimales: int = Field(default=1, ge=1, le=2)  # precision de las marcas del texto: decimas o centesimas


@router.post("/transcribe", dependencies=[Depends(require_api_key)], response_model=None)
def transcribe(
    req: TranscribeRequest,
    settings: Settings = Depends(get_settings),
    transcriber: Transcriber = Depends(get_transcriber),
):
    video = resolve_video(req.video, settings.media_dir)
    try:
        res = transcriber.transcribe(video, req.language)
        texto = formatear(res["words"], req.decimales)
        if req.formato == "texto":
            return PlainTextResponse(texto, media_type="text/plain; charset=utf-8")
        return {**res, "texto": texto}
    except AudioExtractionError as e:
        raise HTTPException(status_code=422, detail=f"No se pudo leer el audio: {e}")
    except TranscriberConfigError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except TranscriberUpstreamError as e:
        raise HTTPException(status_code=502, detail=str(e))
