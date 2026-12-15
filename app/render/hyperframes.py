"""0.3.45 · Subtitulos animados con HyperFrames (opcional; alternativa a Remotion con licencia Apache 2.0).

Si la plantilla pide `subtitulos.motor: hyperframes` y HyperFrames esta instalado (Node 22.19 o mas, `npm install` en
`app/hyperframes` y su navegador), se dibuja una capa transparente de subtitulos (palabra activa resaltada, entrada
con rebote) como secuencia de PNG y el motor la pega sobre el clip con FFmpeg, igual que con Remotion. Si algo falta
o falla, el clip sale con los subtitulos de siempre (libass) y se avisa: nunca se entrega un clip sin subtitulos ni se
detiene el pedido. Todo el estilo viene de la plantilla; aqui solo hay estructura.

Privacidad: se apaga la telemetria de HyperFrames, no se inicia sesion con nada y no se sube nada.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

# Las propiedades de la capa son las mismas que las de Remotion: una sola fuente de verdad para el dibujo.
from app.render.remotion import archivo_fuente, paginas, propiedades  # noqa: F401  (se reexportan)

log = logging.getLogger(__name__)

PROYECTO = Path(__file__).resolve().parent.parent / "hyperframes"
BIN = PROYECTO / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"
GSAP = PROYECTO / "node_modules" / "gsap" / "dist" / "gsap.min.js"
PLANTILLA = PROYECTO / "plantilla.html"
NODE_MINIMO = (22, 19)
TIEMPO_MAX_S = 1500  # una capa de 60 s a 30 fps son 1800 fotogramas (~2 min en un computador normal)
FPS_FRACCIONARIOS = {29.97: "30000/1001", 23.976: "24000/1001", 59.94: "60000/1001"}


class HyperFramesNoDisponible(Exception):
    """Falta Node, falta instalar HyperFrames o el render fallo: el clip sale con los subtitulos de siempre."""


def _entorno() -> dict:
    """Sin telemetria: lo que se renderiza no sale de este computador."""
    return {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1"}


def _version_node(node: str) -> tuple[int, int]:
    try:
        r = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20)
        m = re.match(r"v(\d+)\.(\d+)", r.stdout.strip())
        return int(m.group(1)), int(m.group(2))
    except Exception:
        return (0, 0)


def disponible(completo: bool = False) -> tuple[bool, str]:
    """(si se puede usar HyperFrames, motivo si no). `completo=True` tambien busca el navegador de HyperFrames
    (tarda unos segundos); la comprobacion rapida solo mira Node y la carpeta instalada."""
    node = shutil.which("node")
    if not node:
        return False, "no esta instalado Node.js"
    if _version_node(node) < NODE_MINIMO:
        return False, f"Node.js es muy viejo (hace falta la version {NODE_MINIMO[0]}.{NODE_MINIMO[1]} o mas)"
    if not BIN.is_file() or not GSAP.is_file():
        return False, "falta instalar los subtitulos animados con HyperFrames (npm install en app/hyperframes)"
    if completo:
        try:
            r = subprocess.run([node, str(BIN), "browser", "path"], capture_output=True, text=True, timeout=90,
                               env=_entorno(), cwd=PROYECTO)
            ruta = (r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else ""
        except Exception:
            ruta = ""
        if not ruta or not Path(ruta).is_file():
            return False, ("falta el navegador de HyperFrames (corre: node app/hyperframes/node_modules/hyperframes/"
                           "bin/hyperframes.mjs browser ensure)")
    return True, ""


def _fps_arg(fps: float) -> str:
    """El fps como lo pide HyperFrames: entero o fraccion (29,97 -> 30000/1001)."""
    for valor, fraccion in FPS_FRACCIONARIOS.items():
        if abs(fps - valor) < 0.01:
            return fraccion
    if abs(fps - round(fps)) < 1e-6 and 1 <= round(fps) <= 240:
        return str(int(round(fps)))
    raise HyperFramesNoDisponible(f"HyperFrames no acepta {fps:g} fotogramas por segundo")


def _json_para_script(datos: dict) -> str:
    """JSON listo para ir dentro de un <script>: el texto de los subtitulos nunca puede cerrar la etiqueta."""
    txt = json.dumps(datos, ensure_ascii=False)
    return (txt.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _familia(nombre: str) -> str:
    """Nombre de fuente seguro para ir dentro de comillas de CSS."""
    return re.sub(r"[\\'\"<>{};]", "", nombre).strip() or "sans-serif"


def escribir_proyecto(props: dict, proyecto: Path, fuente: Path | None) -> None:
    """Escribe en `proyecto` la composicion (index.html), GSAP y la fuente de la plantilla."""
    if proyecto.exists():
        shutil.rmtree(proyecto)
    (proyecto / "assets").mkdir(parents=True)
    shutil.copyfile(GSAP, proyecto / "assets" / "gsap.min.js")
    props = json.loads(json.dumps(props))
    props["fuente"]["familia"] = _familia(props["fuente"]["familia"])
    css = ""
    if fuente is not None and fuente.is_file():
        destino = "fuente" + fuente.suffix.lower()
        shutil.copyfile(fuente, proyecto / "assets" / destino)
        css = f"@font-face {{ font-family: '{props['fuente']['familia']}'; src: url('assets/{destino}'); }}"
    props["fuente"]["archivo"] = None
    html = PLANTILLA.read_text(encoding="utf-8")
    for marca, valor in (("/*__PROPS__*/null", _json_para_script(props)), ("/*__FUENTE_CSS__*/", css)):
        if marca not in html:
            raise HyperFramesNoDisponible("la plantilla de HyperFrames esta incompleta")
        html = html.replace(marca, valor)
    (proyecto / "index.html").write_text(html, encoding="utf-8")


def renderizar(props: dict, job: Path, fuente: Path | None) -> tuple[str, int]:
    """Dibuja la capa como secuencia de PNG transparentes. Devuelve (patron para FFmpeg, cantidad de fotogramas).
    Lanza HyperFramesNoDisponible si no se puede."""
    ok, motivo = disponible()
    if not ok:
        raise HyperFramesNoDisponible(motivo)
    node = shutil.which("node")
    proyecto = job / "hyperframes"
    escribir_proyecto(props, proyecto, fuente)
    salida = proyecto / "capa"
    cmd = [node, str(BIN), "render", "--format", "png-sequence", "--output", str(salida),
           "--fps", _fps_arg(float(props["fps"])), "--quiet"]
    try:
        r = subprocess.run(cmd, cwd=proyecto, capture_output=True, text=True, timeout=TIEMPO_MAX_S, env=_entorno())
    except subprocess.TimeoutExpired as e:
        raise HyperFramesNoDisponible("tardo demasiado en dibujar los subtitulos") from e
    fotos = sorted(salida.glob("frame_*.png")) if salida.is_dir() else []
    if r.returncode != 0 or not fotos:
        raise HyperFramesNoDisponible("no pudo dibujar los subtitulos: " + (r.stderr or r.stdout).strip()[-300:])
    digitos = len(fotos[0].stem.split("_")[1])
    return str(salida / f"frame_%0{digitos}d.png"), len(fotos)
