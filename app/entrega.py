"""Operaciones de archivos de la ronda con nombre fijo (en lugar de `python -c`).

La ronda corre sola y lee texto que viene de afuera (nombres de archivo, comentarios, pedidos). Por eso no tiene
permiso para ejecutar Python suelto (`python -c`): lo que antes se escribia en una linea, ahora es un subcomando que
solo puede tocar la carpeta del cliente.

    hora                         -> "<milisegundos> <AAAA-MM-DD>" (la hora actual)
    copiar                       -> copia un archivo dentro de la carpeta del cliente (nunca mueve ni borra el origen)
    borrar-propuesta             -> borra UNA propuesta de estilo (estilo/propuesta-*.yaml)
    retirar-clip                 -> saca un clip de CONTENIDO/Listos y lo deja en trabajo/rechazados (no lo borra)
    entregar                     -> copia el clip de trabajo/borrador a CONTENIDO/Listos solo si la revision de
                                    fotogramas quedo hecha (revision.json: todas las hojas abiertas, sin bloqueo)
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path


class Rechazo(Exception):
    """El pedido no se cumple porque saldria de la carpeta del cliente o falta la revision."""


def hora() -> dict:
    return {"ms": int(time.time() * 1000), "fecha": time.strftime("%Y-%m-%d")}


def _dentro(ruta: str | Path, carpeta: str | Path, nombre: str) -> Path:
    base = Path(carpeta).resolve()
    r = Path(ruta).resolve()
    try:
        r.relative_to(base)
    except ValueError:
        raise Rechazo(f"{nombre} esta fuera de la carpeta del cliente: {ruta}") from None
    return r


def copiar(origen: str | Path, destino: str | Path, carpeta: str | Path) -> dict:
    """Copia un archivo. Origen y destino tienen que estar dentro de la carpeta del cliente."""
    o = _dentro(origen, carpeta, "El origen")
    d = _dentro(destino, carpeta, "El destino")
    if not o.is_file():
        raise Rechazo(f"El archivo no existe: {origen}")
    if d == o:
        raise Rechazo("El origen y el destino son el mismo archivo")
    d.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(o, d)
    return {"copiado": str(d), "bytes": d.stat().st_size}


def borrar_propuesta(ruta: str | Path, carpeta: str | Path) -> dict:
    """Borra solo `estilo/propuesta-<n>.yaml` del cliente; nunca `estilo/plantilla.yaml` ni otro archivo."""
    r = _dentro(ruta, carpeta, "La propuesta")
    estilo = Path(carpeta).resolve() / "estilo"
    if r.parent != estilo or not (r.name.startswith("propuesta-") and r.suffix == ".yaml"):
        raise Rechazo("Solo se borran archivos estilo/propuesta-<n>.yaml")
    existia = r.is_file()
    r.unlink(missing_ok=True)
    return {"borrado": str(r), "existia": existia}


def revision_hecha(revision_dir: str | Path) -> dict:
    """Comprueba la constancia de la revision de fotogramas (`revision.json`). Lanza Rechazo si no esta hecha."""
    carpeta = Path(revision_dir)
    f = carpeta / "revision.json"
    if not f.is_file():
        raise Rechazo("Falta la revision de fotogramas (revision.json): abre todas las hojas y deja la constancia")
    try:
        rev = json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        raise Rechazo("revision.json no es un JSON valido") from None
    hojas = rev.get("hojas")
    abiertas = rev.get("abiertas")
    if not isinstance(hojas, int) or not isinstance(abiertas, int) or hojas < 1:
        raise Rechazo("revision.json debe traer `hojas` y `abiertas` como numeros (al menos 1 hoja)")
    en_disco = len(list(carpeta.glob("hoja-*.jpg")))
    if en_disco and hojas < en_disco:
        raise Rechazo(f"revision.json dice {hojas} hojas y hay {en_disco} en la carpeta: faltan por contar")
    if abiertas < max(hojas, en_disco):
        raise Rechazo(f"La revision no esta hecha: abriste {abiertas} de {max(hojas, en_disco)} hojas")
    resultado = str(rev.get("resultado", "")).strip().lower()
    if resultado == "bloqueado":
        raise Rechazo("La revision bloqueo este clip (se ve algo privado): no se entrega")
    if not (resultado == "limpio" or resultado.startswith("quite el tramo")):
        raise Rechazo("`resultado` debe ser «limpio», «quite el tramo <s>» o «bloqueado»")
    return {"hojas": hojas, "abiertas": abiertas, "resultado": rev.get("resultado")}


def entregar(borrador: str | Path, listos: str | Path, revision_dir: str | Path, carpeta: str | Path) -> dict:
    """Copia el clip a `CONTENIDO/Listos` solo con la revision hecha. El borrador queda donde estaba."""
    b = _dentro(borrador, carpeta, "El borrador")
    destino = _dentro(listos, carpeta, "El destino")
    base = Path(carpeta).resolve()
    if destino.parent != base / "CONTENIDO" / "Listos":
        raise Rechazo("El clip solo se entrega en CONTENIDO/Listos")
    if not b.is_file():
        raise Rechazo(f"El borrador no existe: {borrador}")
    rev = revision_hecha(_dentro(revision_dir, carpeta, "La carpeta de revision"))
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(b, destino)
    return {"entregado": str(destino), "bytes": destino.stat().st_size, "revision": rev}


def retirar_clip(clip: str | Path, carpeta: str | Path) -> dict:
    """Saca un clip de `CONTENIDO/Listos` y lo guarda en `trabajo/rechazados/` (no lo borra). Lo usa el Director cuando el
    Revisor encuentra algo privado en un clip que el Editor ya habia entregado."""
    base = Path(carpeta).resolve()
    c = _dentro(clip, carpeta, "El clip")
    if c.parent != base / "CONTENIDO" / "Listos":
        raise Rechazo("Solo se retiran clips de CONTENIDO/Listos")
    if not c.is_file():
        raise Rechazo(f"El clip no existe: {clip}")
    dest_dir = base / "trabajo" / "rechazados"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / c.name
    k = 2
    while dest.exists():
        dest = dest_dir / f"{c.stem}-{k}{c.suffix}"
        k += 1
    shutil.move(str(c), str(dest))
    return {"retirado": str(dest)}
