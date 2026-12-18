"""Buscar los videos del cliente en su PC y traerlos a `CONTENIDO/Crudos` (Fase 1 del Editor maestro).

El Editor ya puede LEER archivos de todo el PC; lo que se limita es escribir. Para que el cliente no tenga que copiar el video
a mano, estos comandos buscan y copian con reglas fijas (en lugar de que un agente recorra carpetas a su manera):

    buscar-videos     -> lista videos (solo video, recientes) en Crudos, en las carpetas que el cliente autorizo y,
                         si se pide, en las carpetas de siempre (Videos, Descargas, Escritorio), marcadas como NO autorizadas
    autorizar-carpeta -> guarda una carpeta en `carpetas_videos` de creator-os.local.json (con el si del cliente)
    traer-video       -> COPIA un video a CONTENIDO/Crudos (nunca mueve, nunca modifica ni borra el original)

Reglas: solo extensiones de video; nunca se abre el contenido de otro tipo de archivo; no se sigue enlaces simbolicos; se
ignoran archivos a medio copiar y carpetas del sistema; la ronda (que corre sola) solo trae videos de carpetas autorizadas.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
import unicodedata
from datetime import datetime
from pathlib import Path

EXT_VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
PARCIALES = (".part", ".crdownload", ".tmp", ".download", ".partial")
SISTEMA = {"appdata", "node_modules", ".git", "windows", "program files", "program files (x86)", "$recycle.bin",
           "system volume information", "library", ".trash", "proc", "sys"}
REPOSO_S = 10            # un archivo que cambio hace menos de esto se esta copiando todavia
PROFUNDIDAD = 5          # niveles de carpetas que se recorren
GRANDE_GB = 2.0          # desde aqui se pide confirmacion antes de copiar
LOCAL = "creator-os.local.json"


class Rechazo(Exception):
    """El pedido no se cumple por una regla de seguridad (carpeta no autorizada, archivo que no es video...)."""


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _es_video(p: Path) -> bool:
    return p.suffix.lower() in EXT_VIDEO and not p.name.lower().endswith(PARCIALES)


def _duracion(p: Path) -> float | None:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True, timeout=20)
        return round(float(r.stdout.strip()), 1)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def carpetas_de_siempre(home: Path | None = None) -> list[Path]:
    h = home or Path.home()
    return [d for d in (h / "Videos", h / "Movies", h / "Downloads", h / "Descargas", h / "Desktop", h / "Escritorio")
            if d.is_dir()]


def leer_config(carpeta_cliente: str | Path) -> dict:
    f = Path(carpeta_cliente) / LOCAL
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def carpetas_autorizadas(carpeta_cliente: str | Path) -> list[Path]:
    """Crudos (siempre) y las `carpetas_videos` que el cliente autorizo."""
    base = Path(carpeta_cliente)
    extra = leer_config(base).get("carpetas_videos") or []
    out = [base / "CONTENIDO" / "Crudos"]
    out += [Path(x) for x in extra if isinstance(x, str) and x.strip()]
    return out


def _dentro(ruta: Path, carpeta: Path) -> bool:
    try:
        ruta.resolve().relative_to(carpeta.resolve())
        return True
    except (ValueError, OSError):
        return False


def _recorrer(raiz: Path):
    """Archivos de video bajo `raiz`, sin seguir enlaces simbolicos ni entrar a carpetas del sistema."""
    if not raiz.is_dir():
        return
    base = len(raiz.resolve().parts)
    for actual, dirs, files in os.walk(raiz, followlinks=False):
        nivel = len(Path(actual).resolve().parts) - base
        dirs[:] = [d for d in dirs if _norm(d) not in SISTEMA and not d.startswith(".") and nivel < PROFUNDIDAD
                   and not Path(actual, d).is_symlink()]
        for f in files:
            p = Path(actual, f)
            if _es_video(p) and not p.is_symlink():
                yield p


def buscar(carpetas: list[Path], autorizadas: list[Path] | None = None, dias: int = 30, max_n: int = 10,
           nombre: str | None = None, ahora: float | None = None, con_duracion: bool = True,
           crudos: Path | None = None) -> list[dict]:
    """Videos de las `carpetas`, del mas nuevo al mas viejo. `autorizada` dice si la carpeta esta en `autorizadas`.
    Un mismo video (mismo nombre y tamano) en dos lugares sale una sola vez, con el de `crudos` si esta ahi."""
    ahora = time.time() if ahora is None else ahora
    corte = ahora - dias * 86400
    clave = _norm(nombre) if nombre else None
    vistos: dict[str, dict] = {}
    for raiz in carpetas:
        for p in _recorrer(Path(raiz)):
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_mtime < corte or ahora - st.st_mtime < REPOSO_S:
                continue
            if clave and clave not in _norm(p.stem):
                continue
            ruta = str(p.resolve())
            if ruta in vistos:
                continue
            clave_dup = (_norm(p.name), st.st_size)
            en_crudos = crudos is not None and _dentro(p, crudos)
            previo = next((k for k, v in vistos.items() if v["_dup"] == clave_dup), None)
            if previo is not None:
                if en_crudos and not vistos[previo]["en_crudos"]:
                    del vistos[previo]            # la copia que ya esta en Crudos reemplaza a la original
                else:
                    vistos[previo]["copias"] += 1
                    continue
            vistos[ruta] = {
                "_dup": clave_dup, "en_crudos": en_crudos, "copias": 1,
                "nombre": p.name, "ruta": ruta, "tamano_mb": round(st.st_size / 1e6, 1), "mtime": st.st_mtime,
                "modificado": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                "autorizada": any(_dentro(p, a) for a in (autorizadas if autorizadas is not None else carpetas)),
            }
    lista = sorted(vistos.values(), key=lambda v: -v["mtime"])[:max_n]
    for v in lista:
        v["duracion_s"] = _duracion(Path(v["ruta"])) if con_duracion else None
        del v["mtime"], v["_dup"]
    return lista


def autorizar(carpeta_cliente: str | Path, ruta: str | Path) -> dict:
    """Agrega una carpeta a `carpetas_videos` de creator-os.local.json."""
    r = Path(ruta).expanduser()
    if not r.is_dir():
        raise Rechazo(f"La carpeta no existe: {ruta}")
    r = r.resolve()
    if len(r.parts) <= 2 or _norm(r.name) in SISTEMA:
        raise Rechazo("Esa carpeta es muy amplia o es del sistema: elige la carpeta donde guardas tus videos")
    f = Path(carpeta_cliente) / LOCAL
    cfg = leer_config(carpeta_cliente)
    if not f.is_file():
        raise Rechazo("No encuentro creator-os.local.json: primero hay que instalar Creator OS")
    lista = [x for x in (cfg.get("carpetas_videos") or []) if isinstance(x, str)]
    ya = str(r) in lista
    if not ya:
        lista.append(str(r))
        cfg["carpetas_videos"] = lista
        f.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"carpeta": str(r), "ya_estaba": ya, "carpetas_videos": lista}


def _huella(p: Path) -> str:
    """Tamano + primeros y ultimos 4 MB (suficiente para saber si es el mismo video sin leer todo)."""
    h = hashlib.sha256()
    n = p.stat().st_size
    h.update(str(n).encode())
    with p.open("rb") as f:
        h.update(f.read(4_000_000))
        if n > 8_000_000:
            f.seek(n - 4_000_000)
            h.update(f.read(4_000_000))
    return h.hexdigest()


def traer(origen: str | Path, carpeta_cliente: str | Path, confirmado: bool = False, acepto_grande: bool = False) -> dict:
    """Copia un video a CONTENIDO/Crudos. El origen debe estar en Crudos o en una carpeta autorizada; solo con
    `confirmado` (el cliente senalo ese archivo exacto, sentado frente a la pantalla) se acepta otro lugar."""
    o = Path(origen).expanduser()
    if o.is_symlink() or not o.is_file():
        raise Rechazo(f"El video no existe o es un enlace: {origen}")
    if not _es_video(o):
        raise Rechazo("Solo se copian videos (mp4, mov, m4v, mkv, webm, avi)")
    o = o.resolve()
    base = Path(carpeta_cliente).resolve()
    crudos = base / "CONTENIDO" / "Crudos"
    if not (confirmado or any(_dentro(o, a) for a in carpetas_autorizadas(base))):
        raise Rechazo("Ese video esta en una carpeta que el cliente no autorizo: preguntale antes (autorizar-carpeta)")
    if _dentro(o, crudos):
        return {"copiado": False, "motivo": "ya esta en Crudos", "ruta": str(o)}
    gb = o.stat().st_size / 1e9
    if gb >= GRANDE_GB and not acepto_grande:
        raise Rechazo(f"El video pesa {gb:.1f} GB: avisa al cliente y repite con --acepto-grande")
    crudos.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(crudos).free < o.stat().st_size * 1.1:
        raise Rechazo("No hay espacio suficiente en el disco para copiar el video")
    destino = crudos / o.name
    if destino.exists():
        if destino.stat().st_size == o.stat().st_size and _huella(destino) == _huella(o):
            return {"copiado": False, "motivo": "ya estaba copiado", "ruta": str(destino)}
        k = 2
        while (crudos / f"{o.stem}-{k}{o.suffix}").exists():
            k += 1
        destino = crudos / f"{o.stem}-{k}{o.suffix}"
    shutil.copy2(o, destino)   # copy2 conserva la fecha original: el «mas reciente» sigue siendo el mas reciente
    return {"copiado": True, "ruta": str(destino), "tamano_mb": round(destino.stat().st_size / 1e6, 1)}
