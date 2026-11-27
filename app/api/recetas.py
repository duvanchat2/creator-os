"""POST /recetas/validar: confirma que el JSON que sale de la ficha Clips es una receta valida para /render."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.render import get_renderer
from app.render.service import Renderer
from app.render.validar import resumen, validar_recetas
from app.security import require_api_key

router = APIRouter(dependencies=[Depends(require_api_key)])


class ValidarRequest(BaseModel):
    recetas: dict                 # una receta, o varias por clave (formato clips.json)
    plantilla: str | None = None  # si viene, tambien se revisa contra la plantilla (regla, musica, pausas)


@router.post("/recetas/validar")
def validar(req: ValidarRequest, renderer: Renderer = Depends(get_renderer)) -> dict:
    """Siempre responde 200 con el detalle por clip; `valida` dice si todas pasan."""
    chequeo = (lambda r: renderer.validar(r, req.plantilla)) if req.plantilla else None
    try:
        return resumen(validar_recetas(req.recetas, chequeo))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
