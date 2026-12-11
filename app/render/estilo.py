"""Analisis de un video de referencia para copiar su estilo (0.3.35, `cli.py analizar-estilo`).

Solo lee el video (ffprobe/ffmpeg) y escribe en la carpeta de salida: informe.json y frames/*.jpg.
Nada se sube a ningun lado. Lo que se mide aqui son numeros; lo que se ve (subtitulos, colores, gancho) lo
llena el agente Editor mirando los fotogramas, en observaciones.json.
"""
import json
import math
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

PROPORCIONES = {"9:16": 9 / 16, "4:5": 4 / 5, "1:1": 1.0, "4:3": 4 / 3, "16:9": 16 / 9}
UMBRAL_ESCENA = 0.30        # puntaje de cambio de escena de ffmpeg (0-1) que cuenta como corte
N_FRAMES = 8
FRAMES_INICIO = (0.5, 2.0)  # dos fotogramas dentro de los primeros 3 s (el gancho)
ANCHO_FRAME = 720
SR_MUSICA = 16000
VENTANA_S = 0.05            # energia cada 50 ms
MAX_AUDIO_S = 240           # para estimar la musica basta con los primeros 4 minutos
TIMEOUT = 1800


class EstiloError(Exception):
    """No se pudo analizar el video (no existe, no es video, ffmpeg fallo)."""


@dataclass
class Informe:
    datos: dict
    avisos: list[str] = field(default_factory=list)


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, timeout=TIMEOUT, **kw)
    except FileNotFoundError as e:
        raise EstiloError(f"No encontre {cmd[0]} (hace falta ffmpeg y ffprobe en el PATH)") from e


def _fps(txt: str | None) -> float | None:
    if not txt or txt in ("0/0", "0"):
        return None
    a, _, b = txt.partition("/")
    try:
        v = float(a) / float(b or 1)
    except (ValueError, ZeroDivisionError):
        return None
    return v if v > 0 else None


def sondear(video: Path) -> dict:
    """ancho, alto (ya girados si el telefono lo grabo rotado), fps, duracion_s y si hay audio."""
    r = _run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)], text=True)
    if r.returncode != 0:
        raise EstiloError(f"No pude leer el video {video.name}: {r.stderr.strip()[-200:]}")
    d = json.loads(r.stdout or "{}")
    vs = [s for s in d.get("streams", []) if s.get("codec_type") == "video"
          and not (s.get("disposition") or {}).get("attached_pic")]
    if not vs:
        raise EstiloError(f"{video.name} no tiene imagen de video")
    v = vs[0]
    ancho, alto = int(v.get("width") or 0), int(v.get("height") or 0)
    giro = 0
    try:
        giro = int(float((v.get("tags") or {}).get("rotate", 0)))
    except ValueError:
        pass
    for sd in v.get("side_data_list") or []:
        if "rotation" in sd:
            giro = int(float(sd["rotation"]))
    if abs(giro) % 180 == 90:
        ancho, alto = alto, ancho
    dur = None
    for fuente in (d.get("format", {}).get("duration"), v.get("duration")):
        try:
            dur = float(fuente)
            break
        except (TypeError, ValueError):
            continue
    if not dur or dur <= 0 or not ancho or not alto:
        raise EstiloError(f"No pude saber el tamano o la duracion de {video.name}")
    fps = _fps(v.get("avg_frame_rate")) or _fps(v.get("r_frame_rate")) or 30.0
    hay_audio = any(s.get("codec_type") == "audio" for s in d.get("streams", []))
    return {"ancho": ancho, "alto": alto, "fps": round(fps, 3), "duracion_s": round(dur, 3), "hay_audio": hay_audio}


def proporcion(ancho: int, alto: int) -> str:
    """La proporcion de la lista mas cercana (en escala logaritmica: 9:16 y 16:9 quedan a la misma distancia de 1:1)."""
    r = ancho / alto
    return min(PROPORCIONES, key=lambda k: abs(math.log(r / PROPORCIONES[k])))


def cortes_de_escena(video: Path, umbral: float = UMBRAL_ESCENA) -> list[float]:
    """Segundos donde la imagen cambia de golpe (deteccion de escena de ffmpeg, en una copia chica)."""
    r = _run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-an", "-sn",
              "-vf", f"scale=320:-2,select='gt(scene\\,{umbral})',showinfo", "-f", "null", "-"],
             text=True, errors="replace")
    if r.returncode != 0:
        raise EstiloError("ffmpeg no pudo medir los cortes: " + r.stderr.strip()[-300:])
    return [round(float(t), 3) for t in re.findall(r"Parsed_showinfo.*?pts_time:\s*([\d.]+)", r.stderr)]


def ritmo(cortes: list[float], dur: float) -> dict:
    n = len(cortes)
    return {"cortes": n, "cortes_por_minuto": round(n / (dur / 60), 1), "plano_medio_s": round(dur / (n + 1), 2),
            "umbral_escena": UMBRAL_ESCENA}


def volumen(video: Path) -> tuple[float | None, float | None]:
    """(LUFS integrado, pico real en dBTP) del audio. None si no se pudo medir."""
    r = _run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-vn", "-af", "ebur128=peak=true",
              "-f", "null", "-"], text=True, errors="replace")
    i = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", r.stderr)
    p = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r.stderr)
    if r.returncode != 0 or not i or not p or "inf" in i[-1]:
        return None, None
    return float(i[-1]), (None if "inf" in p[-1] else float(p[-1]))


def _audio_mono(video: Path) -> np.ndarray:
    r = _run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-vn", "-t", str(MAX_AUDIO_S), "-ac", "1",
              "-ar", str(SR_MUSICA), "-f", "s16le", "-"])
    if r.returncode != 0:
        return np.zeros(0, dtype=np.float32)
    return np.frombuffer(r.stdout, dtype="<i2").astype(np.float32) / 32768.0


def _planitud(bloque: np.ndarray) -> float:
    """Planitud espectral (0 = tonos puros, como la musica; ~0,5 o mas = ruido de sala)."""
    p = np.abs(np.fft.rfft(bloque * np.hanning(len(bloque)))) ** 2 + 1e-12
    p = p[1:]
    return float(np.exp(np.mean(np.log(p))) / np.mean(p))


def estimar_musica(x: np.ndarray, sr: int = SR_MUSICA) -> dict:
    """Musica de fondo, estimada: se miran los momentos mas bajos (las pausas de la voz).
    Si en las pausas queda un sonido sostenido y tonal (no ruido de sala ni silencio), probablemente hay musica.
    Devuelve {probable, confianza (alta|media|baja), detalle}."""
    n = int(sr * VENTANA_S)
    k = len(x) // n
    if k < 20:
        return {"probable": False, "confianza": "baja", "detalle": "audio demasiado corto para estimar"}
    v = x[:k * n].reshape(k, n)
    db = 10 * np.log10(np.mean(v ** 2, axis=1) + 1e-12)
    p10, p50 = float(np.percentile(db, 10)), float(np.percentile(db, 50))
    brecha = p50 - p10
    if p50 < -60:
        return {"probable": False, "confianza": "alta", "detalle": "el video casi no tiene sonido"}
    if p10 < -60:
        return {"probable": False, "confianza": "alta",
                "detalle": f"las pausas quedan en silencio ({p10:.0f} dB): sin musica de fondo"}
    bajos = np.argsort(db)[:max(5, k // 5)]  # el 20 % mas bajo
    plan = float(np.median([_planitud(v[i]) for i in bajos]))
    detalle = (f"pausas a {p10:.0f} dB ({brecha:.0f} dB bajo la voz), planitud {plan:.2f} "
               "(baja = sonido tonal, alta = ruido)")
    if brecha < 6:  # sin pausas claras: todo el video suena parejo
        return {"probable": plan < 0.15, "confianza": "baja", "detalle": "sin pausas claras; " + detalle}
    if plan < 0.15:
        return {"probable": True, "confianza": "alta" if brecha < 25 else "media", "detalle": detalle}
    if plan > 0.35:
        return {"probable": False, "confianza": "alta" if brecha > 25 else "media", "detalle": detalle}
    return {"probable": plan < 0.25, "confianza": "baja", "detalle": detalle}


def tiempos_frames(dur: float, n: int = N_FRAMES) -> list[float]:
    """n segundos repartidos: 2 dentro de los primeros 3 s y el resto parejo hasta el final."""
    if dur < 4:
        return [round((i + 0.5) * dur / n, 2) for i in range(n)]
    resto = n - len(FRAMES_INICIO)
    fin = dur - 0.2
    return list(FRAMES_INICIO) + [round(3 + (fin - 3) * (i + 0.5) / resto, 2) for i in range(resto)]


def extraer_frames(video: Path, carpeta: Path, segundos: list[float]) -> list[dict]:
    carpeta.mkdir(parents=True, exist_ok=True)
    out = []
    for i, t in enumerate(segundos, 1):
        nombre = f"{i:02d}.jpg"
        destino = carpeta / nombre
        r = _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                  "-vf", f"scale=w='min({ANCHO_FRAME}\\,iw)':h=-2", "-q:v", "3", str(destino)])
        if r.returncode != 0 or not destino.is_file():
            raise EstiloError(f"No pude sacar el fotograma del segundo {t:g}: "
                              + r.stderr.decode(errors="replace").strip()[-200:])
        out.append({"archivo": f"{carpeta.name}/{nombre}", "segundo": t})
    return out


def analizar(video: Path, salida: Path) -> Informe:
    """Escribe <salida>/informe.json y <salida>/frames/*.jpg. Devuelve el informe y los avisos."""
    if not video.is_file():
        raise EstiloError(f"Video no encontrado: {video}")
    info = sondear(video)
    avisos: list[str] = []
    dur = info["duracion_s"]
    cortes = cortes_de_escena(video)
    lufs = pico = None
    musica = {"probable": False, "confianza": "alta", "detalle": "el video no tiene audio"}
    if info["hay_audio"]:
        lufs, pico = volumen(video)
        if lufs is None:
            avisos.append("no se pudo medir el volumen del audio")
        musica = estimar_musica(_audio_mono(video))
    else:
        avisos.append("el video no tiene audio: sin volumen ni musica")
    if dur > MAX_AUDIO_S and info["hay_audio"]:
        avisos.append(f"la musica se estimo con los primeros {MAX_AUDIO_S // 60} minutos")
    salida.mkdir(parents=True, exist_ok=True)
    frames = extraer_frames(video, salida / "frames", tiempos_frames(dur))
    datos = {
        "version": 1,
        "video": video.name,
        "ancho": info["ancho"],
        "alto": info["alto"],
        "proporcion": proporcion(info["ancho"], info["alto"]),
        "fps": info["fps"],
        "duracion_s": dur,
        "ritmo": {**ritmo(cortes, dur), "segundos_de_corte": cortes},
        "audio": {"lufs_integrado": lufs, "pico_dbtp": pico},
        "musica": musica,
        "frames": frames,
        "avisos": avisos,
    }
    (salida / "informe.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    return Informe(datos, avisos)
