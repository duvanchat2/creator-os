"""Borrado de respaldo: temporales de trabajos con mas de TEMP_TTL_HOURS se eliminan.

Solo toca WORK_DIR/jobs, nunca otra carpeta.
"""
import asyncio
import logging
import shutil
import time
from pathlib import Path

from app.config import Settings

log = logging.getLogger("partner.cleanup")


def sweep(work_dir: Path, ttl_hours: float, now: float | None = None) -> int:
    jobs = work_dir / "jobs"
    if not jobs.is_dir():
        return 0
    limit = (now if now is not None else time.time()) - ttl_hours * 3600
    removed = 0
    for entry in jobs.iterdir():
        try:
            if entry.stat().st_mtime < limit:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink()
                removed += 1
        except OSError:
            log.warning("no se pudo borrar %s", entry)
    if removed:
        log.info("borrado de respaldo: %d temporales eliminados", removed)
    return removed


async def periodic_sweep(settings: Settings, every_s: int = 3600) -> None:
    while True:
        await asyncio.to_thread(sweep, settings.work_dir, settings.temp_ttl_hours)
        await asyncio.sleep(every_s)
