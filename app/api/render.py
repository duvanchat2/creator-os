"""POST /render (crea el trabajo) y GET /jobs/{id} (estado y descarga)."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import jobs
from app.api.transcribe import get_transcriber
from app.config import Settings, get_settings
from app.media import resolve_video
from app.render.receta import Receta
from app.render.service import Renderer, RenderError
from app.security import require_api_key
from app.templates.loader import TemplateError, TemplateNotFound

router = APIRouter()

NO_ENCONTRADO = "Trabajo no encontrado (o ya se borro: los temporales duran 24 h)"


class RenderRequest(BaseModel):
    video: str               # ruta dentro de MEDIA_DIR
    receta: Receta           # decisiones del clip (formato clips.json de Dylan, una entrada)
    plantilla: str           # nombre de la plantilla (templates/<nombre>.yaml)
    palabras: list | None = None  # opcional: [[palabra, ini, fin], ...]; si falta, se transcribe


def get_renderer(settings: Settings = Depends(get_settings)) -> Renderer:
    return Renderer(settings, lambda video: get_transcriber().transcribe(video))


def _publico(datos: dict) -> dict:
    out = {k: v for k, v in datos.items() if k != "archivo"}
    out["estado_url"] = f"/jobs/{datos['job_id']}"
    if datos["estado"] == jobs.LISTO:
        out["descarga"] = f"/jobs/{datos['job_id']}/download"
    return out


@router.post("/render", status_code=202, dependencies=[Depends(require_api_key)])
def render(
    req: RenderRequest,
    settings: Settings = Depends(get_settings),
    renderer: Renderer = Depends(get_renderer),
) -> dict:
    """Valida el pedido ahora (receta, video, plantilla, musica) y lo deja en cola. Responde con el job_id."""
    video = resolve_video(req.video, settings.media_dir)
    try:
        advertencias = renderer.validar(req.receta, req.plantilla)
    except TemplateNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except (TemplateError, RenderError) as e:
        raise HTTPException(status_code=422, detail=str(e))
    return _publico(jobs.crear(settings, renderer, video, req.receta, req.plantilla, req.palabras, advertencias))


@router.get("/jobs/{job_id}", dependencies=[Depends(require_api_key)])
def estado(job_id: str, settings: Settings = Depends(get_settings)) -> dict:
    datos = jobs.estado(settings, job_id)
    if datos is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    return _publico(datos)


@router.get("/jobs/{job_id}/download", dependencies=[Depends(require_api_key)], response_class=FileResponse)
def descargar(job_id: str, settings: Settings = Depends(get_settings)):
    datos = jobs.estado(settings, job_id)
    if datos is None:
        raise HTTPException(status_code=404, detail=NO_ENCONTRADO)
    mp4 = jobs.ruta_mp4(settings, datos)
    if mp4 is None:
        raise HTTPException(status_code=409, detail=f"El trabajo no tiene video: estado '{datos['estado']}'")
    return FileResponse(mp4, media_type="video/mp4", filename=mp4.name)
