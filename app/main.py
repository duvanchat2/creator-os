import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import health, recetas, render, templates, transcribe
from app.cleanup import periodic_sweep
from app.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(periodic_sweep(get_settings()))
    yield
    task.cancel()


def crear_app() -> FastAPI:
    # Con API_KEY definida, /docs, /redoc y /openapi.json se apagan: solo /health queda abierto.
    abierta = not get_settings().api_key
    app = FastAPI(
        title="Partner Content - taller de edicion", version="0.2.0", lifespan=lifespan,
        docs_url="/docs" if abierta else None, redoc_url="/redoc" if abierta else None,
        openapi_url="/openapi.json" if abierta else None,
    )
    app.include_router(health.router)
    app.include_router(transcribe.router)
    app.include_router(templates.router)
    app.include_router(render.router)
    app.include_router(recetas.router)
    app.add_exception_handler(RequestValidationError, _pedido_invalido)
    return app


def mensaje_validacion(errores: list[dict]) -> tuple[list[dict], str]:
    """Errores de Pydantic -> (detalle limpio, mensaje legible en espanol)."""
    detalle = []
    for e in errores:
        campo = ".".join(str(x) for x in e["loc"] if x != "body")
        if e["type"] == "missing":
            msg = "falta este campo"
        elif e["type"] == "extra_forbidden":
            msg = "campo no soportado por el taller (no se ignora en silencio)"
        else:
            msg = e["msg"].removeprefix("Value error, ")
        detalle.append({"campo": campo, "mensaje": msg})
    return detalle, "; ".join(f"{d['campo']}: {d['mensaje']}" for d in detalle)


async def _pedido_invalido(request: Request, exc: RequestValidationError):
    detalle, texto = mensaje_validacion(exc.errors())
    return JSONResponse(status_code=422, content={"detail": texto, "errores": detalle})


app = crear_app()
