"""0.3.43 · Subtitulos animados con Remotion (opcional).

Si la plantilla pide `subtitulos.motor: remotion` y Remotion esta instalado (Node + `app/remotion/node_modules`),
se dibuja una capa transparente de subtitulos (palabra activa resaltada, entrada con rebote) y el motor la pega sobre
el clip con FFmpeg. Si algo falta o falla, el clip sale con los subtitulos de siempre (libass) y se avisa: nunca se
entrega un clip sin subtitulos ni se detiene el pedido. Todo el estilo viene de la plantilla; aqui solo hay estructura.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from pathlib import Path

from app.render import subs
from app.templates.schema import Subtitulos

log = logging.getLogger(__name__)

PROYECTO = Path(__file__).resolve().parent.parent / "remotion"
CLI = PROYECTO / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
NODE_MINIMO = 18
TIEMPO_MAX_S = 1500  # una capa de 60 s a 30 fps son 1800 fotogramas


class RemotionNoDisponible(Exception):
    """Falta Node, falta instalar Remotion o el render fallo: el clip sale con los subtitulos de siempre."""


def _version_node(node: str) -> int:
    try:
        r = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20)
        return int(re.match(r"v(\d+)", r.stdout.strip()).group(1))
    except Exception:
        return 0


def disponible() -> tuple[bool, str]:
    """(si se puede usar Remotion, motivo si no)."""
    node = shutil.which("node")
    if not node:
        return False, "no esta instalado Node.js"
    if _version_node(node) < NODE_MINIMO:
        return False, f"Node.js es muy viejo (hace falta la version {NODE_MINIMO} o mas)"
    if not CLI.is_file():
        return False, "falta instalar los subtitulos animados (npm install en app/remotion)"
    return True, ""


def _hex_a_nombre(color: str | None) -> str | None:
    return color if color and re.fullmatch(r"#[0-9a-fA-F]{6}", color) else None


def paginas(bloques: list[tuple[str, float, float, list[tuple[str, float, float]]]]) -> list[dict]:
    """Los bloques con palabras (tiempos del clip) -> paginas para la capa. Cada palabra dura hasta que empieza la
    siguiente (sin huecos que apaguen el resaltado) y la ultima, hasta el fin del bloque."""
    out = []
    for _texto, t0, t1, pal in bloques:
        if not pal or t1 <= t0:
            continue
        palabras = []
        for i, (tk, a, b) in enumerate(pal):
            fin = pal[i + 1][1] if i + 1 < len(pal) else t1
            palabras.append({"texto": tk, "inicio": round(max(a, t0), 3), "fin": round(max(fin, a + 0.05), 3)})
        out.append({"inicio": round(t0, 3), "fin": round(t1, 3), "palabras": palabras})
    return out


def propiedades(pags: list[dict], sub: Subtitulos, ancho: int, alto: int, fps: float, dur: float,
                margenes: tuple[int, int, int], fuente_archivo: str | None) -> dict:
    return {
        "ancho": ancho, "alto": alto, "fps": fps, "duracion_s": round(dur, 3), "paginas": pags,
        "fuente": {"familia": sub.fuente.replace("'", ""), "archivo": fuente_archivo},
        "estilo": {
            "tamano": sub.tamano, "color_texto": sub.color_texto, "color_resaltado": _hex_a_nombre(sub.color_resaltado),
            "color_borde": sub.color_borde, "grosor_borde": sub.grosor_borde, "sombra": sub.sombra,
            "color_sombra": sub.color_sombra, "opacidad_sombra": sub.opacidad_sombra, "alineacion": sub.alineacion,
            "margen_izq": margenes[0], "margen_der": margenes[1], "margen_v": margenes[2],
            "mayusculas": bool(sub.mayusculas), "animacion": sub.animacion,
        },
    }


def archivo_fuente(sub: Subtitulos, templates_dir: Path) -> Path | None:
    """El archivo de la fuente de la plantilla (carpeta_fuentes), si se encuentra."""
    if not sub.carpeta_fuentes:
        return None
    carpeta = templates_dir / sub.carpeta_fuentes
    clave = re.sub(r"\W", "", sub.fuente).lower()
    candidatos = [f for f in carpeta.glob("*") if f.suffix.lower() in (".otf", ".ttf")] if carpeta.is_dir() else []
    return next((f for f in candidatos if clave and clave in re.sub(r"\W", "", f.stem).lower()), None) or \
        (candidatos[0] if candidatos else None)


def renderizar(props: dict, job: Path, fuente: Path | None) -> tuple[str, int]:
    """Dibuja la capa como secuencia de PNG transparentes. Devuelve (patron para FFmpeg, cantidad de fotogramas).
    Lanza RemotionNoDisponible si no se puede."""
    ok, motivo = disponible()
    if not ok:
        raise RemotionNoDisponible(motivo)
    salida = job / "remotion"
    publico = job / "remotion_public"
    if salida.exists():
        shutil.rmtree(salida)
    publico.mkdir(parents=True, exist_ok=True)
    props = json.loads(json.dumps(props))
    if fuente is not None:
        shutil.copyfile(fuente, publico / fuente.name)
        props["fuente"]["archivo"] = fuente.name
    ruta_props = job / "remotion_props.json"
    ruta_props.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    cmd = [shutil.which("node"), str(CLI), "render", "src/index.ts", "Subtitulos", str(salida), "--sequence",
           f"--props={ruta_props}", f"--public-dir={publico}", "--log=error"]
    try:
        r = subprocess.run(cmd, cwd=PROYECTO, capture_output=True, text=True, timeout=TIEMPO_MAX_S)
    except subprocess.TimeoutExpired as e:
        raise RemotionNoDisponible("tardo demasiado en dibujar los subtitulos") from e
    fotos = sorted(salida.glob("element-*.png")) if salida.is_dir() else []
    if r.returncode != 0 or not fotos:
        raise RemotionNoDisponible("no pudo dibujar los subtitulos: " + (r.stderr or r.stdout).strip()[-300:])
    digitos = len(fotos[0].stem.split("-")[1])
    return str(salida / f"element-%0{digitos}d.png"), len(fotos)
