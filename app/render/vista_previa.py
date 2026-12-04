"""Vista previa de un clip terminado: un MP4 liviano para subirlo a la plataforma y aprobarlo.

Limites: pesa como maximo `max_bytes` (20 MB por defecto) y mide como maximo `max_ancho` px de ancho
(720 por defecto), sin cambiar la proporcion. El bitrate sale del peso permitido y la duracion; si el
archivo igual se pasa, se vuelve a codificar con menos bitrate. Nunca se entrega uno que se pase.
"""
import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024
MAX_ANCHO = 720
MARGEN = 0.90              # se apunta al 90 % del peso permitido (contenedor y picos del codificador)
AUDIO_KBPS = 128
TOPE_VIDEO_KBPS = 3000     # un clip corto no necesita mas para verse bien a 720 px
MIN_VIDEO_KBPS = 150       # por debajo de esto no se ve: el clip es demasiado largo para el peso
INTENTOS = 3
PROBE_TIMEOUT_S = 60
ENCODE_TIMEOUT_S = 1800


class VistaPreviaError(Exception):
    """No se pudo generar una vista previa dentro de los limites."""


@dataclass
class InfoVistaPrevia:
    archivo: Path
    bytes: int
    ancho: int
    alto: int
    duracion_s: float
    video_kbps: int
    intentos: int
    segundos: float


def sondear(video: Path) -> dict:
    """{duracion_s, ancho, alto, audio}: lo que hace falta saber del video de entrada."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "stream=codec_type,width,height:format=duration", "-of", "json", str(video)],
                           capture_output=True, text=True, timeout=PROBE_TIMEOUT_S)
    except subprocess.TimeoutExpired as exc:
        raise VistaPreviaError("Se agoto el tiempo para leer el video") from exc
    if r.returncode != 0:
        raise VistaPreviaError(f"No se pudo leer el video: {r.stderr.strip()[-300:]}")
    d = json.loads(r.stdout)
    vid = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    if vid is None:
        raise VistaPreviaError("El archivo no tiene video")
    return {"duracion_s": float(d["format"]["duration"]), "ancho": int(vid["width"]), "alto": int(vid["height"]),
            "audio": any(s.get("codec_type") == "audio" for s in d["streams"])}


def generar(video: Path, salida: Path, max_bytes: int = MAX_BYTES, max_ancho: int = MAX_ANCHO) -> InfoVistaPrevia:
    t0 = time.perf_counter()
    src = sondear(video)
    if src["duracion_s"] <= 0:
        raise VistaPreviaError("El video no tiene duracion")
    audio_kbps = AUDIO_KBPS if src["audio"] else 0
    total_kbps = max_bytes * 8 * MARGEN / src["duracion_s"] / 1000
    v_kbps = int(min(TOPE_VIDEO_KBPS, total_kbps - audio_kbps))
    # ancho par (H.264 lo exige) y nunca mas grande que el original; el alto sigue la proporcion
    escala = f"scale=w='trunc(min({max_ancho},iw)/2)*2':h=-2:flags=lanczos"
    for intento in range(1, INTENTOS + 1):
        if v_kbps < MIN_VIDEO_KBPS:
            raise VistaPreviaError(
                f"El clip dura {src['duracion_s']:.0f} s: no cabe en {max_bytes / 1048576:g} MB con calidad visible")
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(video), "-vf", escala,
               "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{v_kbps}k", "-maxrate", f"{v_kbps}k",
               "-bufsize", f"{2 * v_kbps}k", "-pix_fmt", "yuv420p"]
        cmd += ["-c:a", "aac", "-b:a", f"{audio_kbps}k"] if audio_kbps else ["-an"]
        cmd += ["-movflags", "+faststart", str(salida)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=ENCODE_TIMEOUT_S)
        except subprocess.TimeoutExpired as exc:
            raise VistaPreviaError("Se agoto el tiempo para generar la vista previa") from exc
        if r.returncode != 0 or not salida.is_file():
            raise VistaPreviaError("FFmpeg fallo en la vista previa: " + r.stderr.strip()[-500:])
        peso = salida.stat().st_size
        if peso <= max_bytes:
            out = sondear(salida)
            return InfoVistaPrevia(salida, peso, out["ancho"], out["alto"], round(out["duracion_s"], 2),
                                   v_kbps, intento, round(time.perf_counter() - t0, 2))
        v_kbps = int(v_kbps * max_bytes / peso * 0.9)  # se paso: bajar en proporcion y reintentar
    salida.unlink(missing_ok=True)
    raise VistaPreviaError(f"La vista previa sigue pesando mas de {max_bytes / 1048576:g} MB tras {INTENTOS} intentos")
