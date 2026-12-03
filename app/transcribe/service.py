"""Transcripcion con faster-whisper en CPU: video -> palabras con tiempos.

El audio se extrae a un temporal que se borra siempre al terminar (aunque falle).
"""
import logging
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from app.config import Settings

log = logging.getLogger("partner.transcribe")


class AudioExtractionError(Exception):
    """FFmpeg no pudo sacar el audio del archivo."""


def extract_audio(video: Path, dest: Path) -> None:
    """Audio a 16 kHz mono PCM, el formato que espera Whisper."""
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(video),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dest),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)  # que el motor nunca se quede colgado
    if r.returncode != 0 or not dest.exists():
        raise AudioExtractionError(r.stderr.strip()[-500:] or "ffmpeg no produjo audio")


def crear_transcriber(settings: Settings):
    """El motor que pide TRANSCRIBER (por defecto faster-whisper). Lo usan la API y el CLI."""
    if settings.transcriber == "assemblyai":
        from app.transcribe.assemblyai import AssemblyAITranscriber  # import tardio: evita el ciclo

        return AssemblyAITranscriber(settings)
    if settings.transcriber != "whisper":
        raise ValueError(f"TRANSCRIBER debe ser 'whisper' o 'assemblyai', no '{settings.transcriber}'")
    return Transcriber(settings)


class Transcriber:
    def __init__(self, settings: Settings):
        self._s = settings
        self._model = None
        self._load_s = 0.0
        self._lock = threading.Lock()  # un trabajo a la vez: Whisper usa toda la CPU

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel  # import tardio: arranque rapido

            t = time.perf_counter()
            self._model = WhisperModel(
                self._s.whisper_model, device="cpu", compute_type=self._s.whisper_compute_type
            )
            self._load_s = round(time.perf_counter() - t, 2)
            log.info("modelo %s cargado en %.2fs", self._s.whisper_model, self._load_s)
        return self._model

    def transcribe(self, video: Path, language: str | None = None) -> dict:
        t_total = time.perf_counter()
        job = self._s.work_dir / "jobs" / uuid.uuid4().hex
        job.mkdir(parents=True)
        try:
            wav = job / "audio.wav"
            t0 = time.perf_counter()
            extract_audio(video, wav)
            extract_s = time.perf_counter() - t0

            with self._lock:
                loaded_before = self._model is not None
                model = self._load()
                t1 = time.perf_counter()
                segments, info = model.transcribe(
                    str(wav),
                    language=language or self._s.whisper_language,
                    word_timestamps=True,
                    condition_on_previous_text=False,
                )
                words = [
                    {"word": w.word.strip(), "start": round(w.start, 2), "end": round(w.end, 2)}
                    for seg in segments
                    for w in (seg.words or [])
                ]
                transcribe_s = time.perf_counter() - t1
                model_load_s = 0.0 if loaded_before else self._load_s
        finally:
            shutil.rmtree(job, ignore_errors=True)

        total_s = time.perf_counter() - t_total
        result = {
            "language": info.language,
            "duration_s": round(info.duration, 2),
            "words": words,
            "timing": {
                "extract_s": round(extract_s, 2),
                "model_load_s": model_load_s,
                "transcribe_s": round(transcribe_s, 2),
                "total_s": round(total_s, 2),
            },
        }
        log.info(
            "transcrito %s: %.1fs de audio en %.1fs (%d palabras)",
            video.name, info.duration, transcribe_s, len(words),
        )
        return result
