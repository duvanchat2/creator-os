"""Resolucion segura de rutas de video: solo se lee dentro de MEDIA_DIR."""
from pathlib import Path

from fastapi import HTTPException


def resolve_video(path_str: str, media_dir: Path) -> Path:
    media = media_dir.resolve()
    p = Path(path_str)
    cand = (p if p.is_absolute() else media / p).resolve()
    if not cand.is_relative_to(media):
        raise HTTPException(status_code=400, detail="La ruta debe estar dentro de la carpeta de videos")
    if not cand.is_file():
        raise HTTPException(status_code=404, detail="Video no encontrado")
    return cand
