"""Portada del Reel (M5): un fotograma de los primeros 3 s, en 1080x1920, y su vista en la cuadrícula.

Adaptado de las ideas de make_cover.py del repositorio ai-video-editor
(https://github.com/duvanchat2/ai-video-editor). Copyright (c) 2026 Liam Johnston. Licencia MIT:
  Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
  associated documentation files (the "Software"), to deal in the Software without restriction,
  including without limitation the rights to use, copy, modify, merge, publish, distribute,
  sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
  furnished to do so, subject to the following conditions: The above copyright notice and this
  permission notice shall be included in all copies or substantial portions of the Software.
  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.

Qué cambia respecto al original: no necesita un hook.json ni Pillow (solo ffmpeg y numpy). La ventana
de búsqueda sale de la transcripción del clip (cuando el gancho está en pantalla) y, sin ella, son los
primeros 3 s. Avisa, en vez de fallar, si hay detalle importante en las franjas que recorta la cuadrícula.
"""
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

W, H = 1080, 1920
GRID_Y0, GRID_Y1 = 240, 1680      # la cuadrícula del perfil (3:4) deja el centro 1080x1440
GRID_W, GRID_H = 360, 480
GANCHO_S = 3.0                    # el gancho está en pantalla los primeros 3 s
ENTRA_TEXTO_S = 0.2               # el subtítulo ya está dibujado este tiempo después de que empieza la palabra
FPS_ANALISIS = 10
AW, AH = 135, 240                 # tamaño de análisis (1/8)
NEGRO = 16                        # brillo medio (0-255) bajo esto = casi negro
DETALLE_MIN = 3.0                 # gradiente medio mínimo para que una franja cuente como "algo importante"
FAJA_VS_CENTRO = 1.0              # y más detalle que el centro (un fondo cargado parejo no cuenta)


class PortadaError(Exception):
    pass


@dataclass
class Portada:
    segundo: float
    nitidez: float
    salida: Path
    grid: Path
    motivo: str
    avisos: list[str] = field(default_factory=list)


def _run(cmd: list[str], que: str) -> bytes:
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=600)
    except FileNotFoundError as e:
        raise PortadaError("No se encontró ffmpeg en el equipo") from e
    if r.returncode != 0:
        raise PortadaError(f"No se pudo {que}: " + r.stderr.decode(errors="replace").strip()[-300:])
    return r.stdout


def _duracion(video: Path) -> float:
    out = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
               "leer el video")
    try:
        return float(json.loads(out)["format"]["duration"])
    except (KeyError, ValueError) as e:
        raise PortadaError(f"No se pudo leer la duración de {video.name}") from e


def _encuadre(w: int, h: int) -> str:
    return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"


def ventana(dur: float, palabras=None) -> tuple[float, float, str]:
    """(desde, hasta, motivo): donde buscar el fotograma."""
    fin = min(GANCHO_S, dur)
    if palabras:
        ws = [(float(w["start"]), float(w["end"])) for w in palabras if float(w["start"]) < fin]
        if ws:
            a = min(ws[0][0] + ENTRA_TEXTO_S, fin)
            b = min(max(e for _, e in ws) + 0.3, fin)
            if b - a >= 1 / FPS_ANALISIS:
                return a, b, "texto del gancho en pantalla"
    return 0.0, fin, "el más nítido de los primeros 3 s"


def _cuadros(video: Path, a: float, b: float) -> np.ndarray:
    raw = _run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{a:.3f}", "-i", str(video), "-t", f"{b - a:.3f}", "-an",
                "-vf", f"fps={FPS_ANALISIS},{_encuadre(AW, AH)},format=gray", "-f", "rawvideo", "-"],
               "leer los primeros segundos del video")
    n = len(raw) // (AW * AH)
    return np.frombuffer(raw[: n * AW * AH], np.uint8).reshape(n, AH, AW).astype(np.float32)


def _laplaciano(g: np.ndarray) -> float:
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
    return float(lap.var())


def _detalle(g: np.ndarray) -> float:
    return float(np.abs(np.diff(g, axis=1)).mean() + np.abs(np.diff(g, axis=0)).mean()) if g.size else 0.0


def fuera_del_recorte(g: np.ndarray) -> list[str]:
    """Franjas (arriba/abajo) que la cuadrícula recorta y que tienen detalle como texto o una cara."""
    y0, y1 = round(GRID_Y0 / H * g.shape[0]), round(GRID_Y1 / H * g.shape[0])
    centro = _detalle(g[y0:y1])
    out = []
    for nombre, faja in (("arriba", g[:y0]), ("abajo", g[y1:])):
        d = _detalle(faja)
        if d >= DETALLE_MIN and d >= FAJA_VS_CENTRO * centro:
            out.append(nombre)
    return out


def generar(video: Path, salida: Path, grid: Path | None = None, palabras=None) -> Portada:
    """Elige el fotograma, escribe la portada 1080x1920 y la vista de cuadrícula 360x480. No dibuja nada."""
    if not video.is_file():
        raise PortadaError(f"Video no encontrado: {video}")
    grid = grid or salida.with_name(salida.stem + "_grid.jpg")
    dur = _duracion(video)
    a, b, motivo = ventana(dur, palabras)
    frames = _cuadros(video, a, b)
    if not len(frames):
        raise PortadaError("No se pudo leer ningún fotograma de los primeros 3 s")
    y0, y1 = round(GRID_Y0 / H * AH), round(GRID_Y1 / H * AH)
    mejor = None
    for i, f in enumerate(frames):
        if f.mean() < NEGRO:
            continue
        s = _laplaciano(f[y0:y1])  # nitidez de lo que se ve también en la cuadrícula
        if mejor is None or s > mejor[1]:
            mejor = (i, s)
    if mejor is None:
        raise PortadaError("Los primeros 3 s son casi negros: no hay un fotograma para la portada")
    i, nitidez = mejor
    t = round(a + i / FPS_ANALISIS, 3)

    salida.parent.mkdir(parents=True, exist_ok=True)
    grid.parent.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
          "-vf", _encuadre(W, H), "-q:v", "2", str(salida)], "escribir la portada")
    _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(salida), "-frames:v", "1",
          "-vf", f"crop={W}:{GRID_Y1 - GRID_Y0}:0:{GRID_Y0},scale={GRID_W}:{GRID_H}:flags=lanczos", "-q:v", "3",
          str(grid)], "escribir la vista de cuadrícula")

    avisos = []
    franjas = fuera_del_recorte(frames[i])
    if franjas:
        avisos.append("hay algo importante (texto o cara) en la franja de " + " y ".join(franjas)
                      + " que la cuadrícula del perfil recorta: revisa la vista de cuadrícula.")
    return Portada(t, round(nitidez, 1), salida, grid, motivo, avisos)
