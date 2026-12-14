"""0.3.42 · La tarea programada de la ronda apunta a la carpeta del cliente que se instala.

`instalar` y `actualizar` leen el texto (la instruccion) de la tarea programada y comprueban que nombre la carpeta
`clientes/<cid>` de ESTE cliente. Si nombra la de otro, lo dicen y proponen corregirlo con el «si» del equipo.
"""
from __future__ import annotations

import re
from pathlib import Path

# Una ruta de Windows (C:\... o C:/...) o de Mac/Linux (/Users/...), hasta un espacio, comilla o fin de linea.
_RUTA = re.compile(r"""(?:[A-Za-z]:[\\/]|/(?:Users|home|Volumes|mnt)/)[^\s"'`<>|*?]*""")


def _norm(p: str) -> str:
    return re.sub(r"/+", "/", str(p).replace("\\", "/")).rstrip("/").lower()


def revisar(texto: str, carpeta_cliente: str | Path) -> dict:
    esperada = _norm(str(carpeta_cliente))
    rutas = [_norm(r.rstrip(".,;:)»")) for r in _RUTA.findall(str(texto))]
    cid = esperada.rsplit("/", 1)[-1]
    apunta = [r for r in rutas if r == esperada or r.startswith(esperada + "/")]
    otras = [r for r in rutas if r not in apunta]
    # la carpeta de otro cliente: misma carpeta madre y otro nombre (…/clientes/<otro>)
    madre = esperada.rsplit("/", 1)[0]
    de_otro = sorted({r[len(madre) + 1:].split("/")[0] for r in otras if r.startswith(madre + "/") and r[len(madre) + 1:].split("/")[0] != cid})
    if apunta and not de_otro:
        return {"ok": True, "esperada": str(carpeta_cliente), "apunta_a": None,
                "mensaje": "La tarea programada apunta a la carpeta de este cliente."}
    if de_otro:
        return {"ok": False, "esperada": str(carpeta_cliente), "apunta_a": de_otro[0],
                "mensaje": (f"La tarea programada de la ronda apunta a la carpeta «{de_otro[0]}» y esta instalacion es "
                            f"«{cid}»: la ronda trabajaria para otro cliente. Propon corregirla a {carpeta_cliente} "
                            "(solo con el si del equipo).")}
    if rutas:
        return {"ok": False, "esperada": str(carpeta_cliente), "apunta_a": otras[0],
                "mensaje": (f"La tarea programada de la ronda nombra {otras[0]} y no la carpeta de este cliente "
                            f"({carpeta_cliente}). Propon corregirla (solo con el si del equipo).")}
    return {"ok": False, "esperada": str(carpeta_cliente), "apunta_a": None,
            "mensaje": (f"La tarea programada de la ronda no nombra ninguna carpeta: debe decir {carpeta_cliente}. "
                        "Propon corregirla (solo con el si del equipo).")}
