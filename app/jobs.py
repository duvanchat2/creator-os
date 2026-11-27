"""Trabajos de render en segundo plano.

POST /render crea un trabajo y devuelve su id; GET /jobs/{id} da el estado y el enlace de descarga.
El estado vive en WORK_DIR/jobs/<id>/job.json (no en memoria), junto al MP4. El borrado de respaldo
(app/cleanup.py) elimina la carpeta entera a las TEMP_TTL_HOURS (24 h por defecto).
"""
import json
import logging
import os
import re
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.render.receta import Receta
from app.render.service import Renderer, RenderError
from app.templates.loader import TemplateError
from app.transcribe.assemblyai import TranscriberConfigError, TranscriberUpstreamError
from app.transcribe.service import AudioExtractionError

log = logging.getLogger("partner.jobs")

ID = re.compile(r"^[0-9a-f]{32}$")
EN_COLA, EN_MARCHA, LISTO, ERROR = "en_cola", "en_marcha", "listo", "error"

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="render")  # un render a la vez: FFmpeg usa toda la CPU
_activos: set[str] = set()
_lock = threading.Lock()


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dir(settings: Settings, job_id: str) -> Path:
    return settings.work_dir / "jobs" / job_id


def _guardar(job: Path, datos: dict) -> None:
    tmp = job / "job.json.tmp"
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, job / "job.json")


def _leer(job: Path) -> dict | None:
    try:
        return json.loads((job / "job.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _limpiar_intermedios(job: Path, conservar: set[str]) -> None:
    for e in job.iterdir():
        if e.name in conservar:
            continue
        if e.is_dir():
            shutil.rmtree(e, ignore_errors=True)
        else:
            e.unlink(missing_ok=True)


def crear(settings: Settings, renderer: Renderer, video: Path, receta: Receta, plantilla: str,
          palabras: list | None, advertencias: list[str]) -> dict:
    job_id = uuid.uuid4().hex
    job = _dir(settings, job_id)
    job.mkdir(parents=True)
    datos = {"job_id": job_id, "estado": EN_COLA, "creado": _ahora(), "plantilla": plantilla,
             "advertencias": advertencias, "error": None, "info": None, "archivo": None}
    _guardar(job, datos)
    with _lock:
        _activos.add(job_id)
    _pool.submit(_correr, settings, renderer, job_id, video, receta, plantilla, palabras, dict(datos))
    return datos


def _correr(settings, renderer, job_id, video, receta, plantilla, palabras, datos) -> None:
    job = _dir(settings, job_id)
    conservar = {"job.json"}
    try:
        datos.update(estado=EN_MARCHA, iniciado=_ahora())
        _guardar(job, datos)
        try:
            res = renderer.render(video, receta, plantilla, palabras, job=job)
            datos.update(estado=LISTO, archivo=res.mp4.name,
                         info={"duracion_s": res.duracion_s, "piezas": res.piezas, **res.segundos},
                         advertencias=sorted(set(datos["advertencias"]) | set(res.advertencias)))
            conservar = {"job.json", res.mp4.name}
        except (TemplateError, RenderError, TranscriberConfigError, TranscriberUpstreamError) as e:
            datos.update(estado=ERROR, error=str(e))
        except AudioExtractionError as e:
            datos.update(estado=ERROR, error=f"No se pudo leer el audio: {e}")
        except Exception:  # noqa: BLE001 - el trabajo debe terminar siempre en un estado final
            log.exception("render %s fallo", job_id)
            datos.update(estado=ERROR, error="Error interno del render (ver registros del servidor)")
        datos["terminado"] = _ahora()
        _limpiar_intermedios(job, conservar)
        _guardar(job, datos)
    finally:
        with _lock:
            _activos.discard(job_id)


def estado(settings: Settings, job_id: str) -> dict | None:
    """Estado del trabajo, o None si no existe (o ya se borro). Un trabajo que figura en curso pero que este
    proceso no tiene (el servidor se reinicio) se informa como error, no como si siguiera en marcha."""
    if not ID.match(job_id):
        return None
    datos = _leer(_dir(settings, job_id))
    if datos is None:
        return None
    with _lock:
        vivo = job_id in _activos
    if datos["estado"] in (EN_COLA, EN_MARCHA) and not vivo:
        datos.update(estado=ERROR, error="El trabajo se interrumpio (el servidor se reinicio). Vuelve a enviarlo.")
    return datos


def ruta_mp4(settings: Settings, datos: dict) -> Path | None:
    if datos.get("estado") != LISTO or not datos.get("archivo"):
        return None
    p = _dir(settings, datos["job_id"]) / datos["archivo"]
    return p if p.is_file() else None


def esperar(settings: Settings, job_id: str, timeout_s: float = 600, cada_s: float = 0.2) -> dict:
    """Espera a que el trabajo termine (para pruebas)."""
    fin = time.monotonic() + timeout_s
    while time.monotonic() < fin:
        d = estado(settings, job_id)
        if d and d["estado"] in (LISTO, ERROR):
            return d
        time.sleep(cada_s)
    raise TimeoutError(f"El trabajo {job_id} no termino en {timeout_s} s")
