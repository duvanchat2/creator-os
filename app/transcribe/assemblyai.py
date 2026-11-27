"""Transcripcion con AssemblyAI: misma interfaz que Transcriber (faster-whisper).

Se activa con TRANSCRIBER=assemblyai y ASSEMBLYAI_API_KEY en el .env.
Solo se envia el audio extraido (16 kHz mono), nunca el video. Al terminar se pide a AssemblyAI
que borre la transcripcion de sus servidores y el audio temporal local se borra siempre.
"""
import logging
import shutil
import time
import uuid
from pathlib import Path

import httpx

from app.config import Settings
from app.transcribe.service import extract_audio

log = logging.getLogger("partner.transcribe.assemblyai")

BASE_URL = "https://api.assemblyai.com/v2"


class TranscriberConfigError(Exception):
    """Falta configuracion (por ejemplo la clave de AssemblyAI)."""


class TranscriberUpstreamError(Exception):
    """AssemblyAI respondio con error, no termino a tiempo o devolvio algo inesperado."""


class AssemblyAITranscriber:
    def __init__(
        self,
        settings: Settings,
        client: httpx.Client | None = None,
        poll_interval_s: float = 2.0,
    ):
        self._s = settings
        self._client = client
        self._poll = poll_interval_s

    def _headers(self) -> dict:
        if not self._s.assemblyai_api_key:
            raise TranscriberConfigError("Falta ASSEMBLYAI_API_KEY en el .env")
        return {"authorization": self._s.assemblyai_api_key}

    def _request(self, client: httpx.Client, method: str, path: str, **kw) -> dict:
        try:
            r = client.request(method, f"{BASE_URL}{path}", headers=self._headers(), **kw)
        except httpx.HTTPError as e:
            raise TranscriberUpstreamError(f"No se pudo hablar con AssemblyAI: {e}") from e
        if r.status_code >= 400:
            raise TranscriberUpstreamError(f"AssemblyAI respondio {r.status_code}: {r.text[:200]}")
        return r.json()

    def transcribe(self, video: Path, language: str | None = None) -> dict:
        self._headers()  # falla temprano si no hay clave
        t_total = time.perf_counter()
        job = self._s.work_dir / "jobs" / uuid.uuid4().hex
        job.mkdir(parents=True)
        client = self._client or httpx.Client(timeout=60)
        tid = None
        try:
            wav = job / "audio.wav"
            t0 = time.perf_counter()
            extract_audio(video, wav)
            extract_s = time.perf_counter() - t0

            t1 = time.perf_counter()
            with wav.open("rb") as f:
                up = self._request(client, "POST", "/upload", content=f.read())
            tid = self._request(
                client, "POST", "/transcript",
                json={
                    "audio_url": up["upload_url"],
                    "language_code": language or self._s.whisper_language,
                    "punctuate": True,
                    "format_text": True,
                },
            )["id"]

            deadline = time.monotonic() + self._s.assemblyai_timeout_s
            while True:
                data = self._request(client, "GET", f"/transcript/{tid}")
                if data["status"] == "completed":
                    break
                if data["status"] == "error":
                    raise TranscriberUpstreamError(f"AssemblyAI fallo: {data.get('error')}")
                if time.monotonic() > deadline:
                    raise TranscriberUpstreamError("AssemblyAI no termino dentro del limite de tiempo")
                time.sleep(self._poll)
            transcribe_s = time.perf_counter() - t1
        finally:
            shutil.rmtree(job, ignore_errors=True)
            if tid:
                try:  # no dejar la transcripcion guardada en su servidor
                    client.request("DELETE", f"{BASE_URL}/transcript/{tid}", headers=self._headers())
                except Exception:  # noqa: BLE001 - el borrado es de mejor esfuerzo
                    log.warning("no se pudo borrar la transcripcion %s en AssemblyAI", tid)
            if self._client is None:
                client.close()

        words = [
            {
                "word": w["text"].strip(),
                "start": round(w["start"] / 1000, 2),
                "end": round(w["end"] / 1000, 2),
            }
            for w in (data.get("words") or [])
        ]
        duration = round(float(data.get("audio_duration") or 0), 2)
        result = {
            "language": data.get("language_code") or language or self._s.whisper_language,
            "duration_s": duration,
            "words": words,
            "timing": {
                "extract_s": round(extract_s, 2),
                "model_load_s": 0.0,
                "transcribe_s": round(transcribe_s, 2),
                "total_s": round(time.perf_counter() - t_total, 2),
            },
        }
        log.info("transcrito %s con AssemblyAI: %.1fs de audio en %.1fs (%d palabras)",
                 video.name, duration, transcribe_s, len(words))
        return result
