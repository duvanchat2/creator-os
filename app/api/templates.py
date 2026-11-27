from fastapi import APIRouter, Depends, HTTPException

from app.config import Settings, get_settings
from app.security import require_api_key
from app.templates.loader import TemplateError, TemplateNotFound, list_templates, load_template, missing_assets

router = APIRouter(dependencies=[Depends(require_api_key)])


@router.get("/templates")
def templates(settings: Settings = Depends(get_settings)) -> dict:
    return {"templates": list_templates(settings.templates_dir)}


@router.get("/templates/{name}")
def template(name: str, settings: Settings = Depends(get_settings)) -> dict:
    try:
        tpl = load_template(name, settings.templates_dir)
    except TemplateNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except TemplateError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"template": tpl.model_dump(), "assets_faltantes": missing_assets(tpl, settings.templates_dir)}
