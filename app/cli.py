"""Motor de edicion por comandos, sin levantar el servidor. Lo usa la ronda de la oficina (Paso 7).

    python -m app.cli huella       --video V
    python -m app.cli transcribir  --video V --salida T.json [--texto T.txt]
    python -m app.cli editar       --video V --receta R.json (--plantilla demo | --plantilla-archivo P.yaml)
                                   --salida OUT.mp4 [--transcripcion T.json]
                                   [--cambios C.json [--guardar-receta R2.json]]
    python -m app.cli vista-previa --video OUT.mp4 --salida PREV.mp4
    python -m app.cli portada      --video OUT.mp4 --salida PORTADA.jpg [--grid GRID.jpg] [--transcripcion T.json]
    python -m app.cli analizar-estilo --video REF.mp4 --salida DIR   (DIR/informe.json y DIR/frames/*.jpg)
    python -m app.cli plantilla-desde-estilo --informe DIR/informe.json [--observaciones OBS.json] [--base demo]
                                   --salida PLANTILLA.yaml
    python -m app.cli revisar-tramo --receta R.json --transcripcion T.json [--llamado "Comenta PALABRA"]
    python -m app.cli fotogramas   --video CLIP.mp4 --salida DIR [--cada 1] [--segundos 12.5 14]
    python -m app.cli describir-estilo --plantilla-archivo P.yaml [--receta R.json]
    python -m app.cli remotion-estado      (si los subtitulos animados estan instalados)
    python -m app.cli hyperframes-estado   (0.3.48: lo mismo con HyperFrames; busca tambien su navegador)
    python -m app.cli revisar-tarea --texto "<instruccion de la tarea programada>" --carpeta <carpeta del cliente>
    python -m app.cli hora                       (<milisegundos> <fecha>; sin `python -c`)
    python -m app.cli copiar --origen A --destino B --carpeta <carpeta del cliente>
    python -m app.cli borrar-propuesta --propuesta <carpeta>/estilo/propuesta-N.yaml --carpeta <carpeta del cliente>
    python -m app.cli entregar --borrador BORRADOR.mp4 --listos <carpeta>/CONTENIDO/Listos/NOMBRE.mp4
                                   --revision DIR --carpeta <carpeta del cliente>   (exige revision.json completo)
    python -m app.cli retirar-clip --clip <carpeta>/CONTENIDO/Listos/NOMBRE.mp4 --carpeta <carpeta del cliente>
    python -m app.cli buscar-videos --carpeta <carpeta del cliente> [--por-defecto] [--dias 30] [--max 10] [--nombre X]
    python -m app.cli autorizar-carpeta --carpeta <carpeta del cliente> --ruta <carpeta de videos>   (con el si del cliente)
    python -m app.cli traer-video --origen VIDEO --carpeta <carpeta del cliente> [--confirmado] [--acepto-grande]
    python -m app.cli feedback-anotar --carpeta C --tipo aprobada|cambios|descartada|manual|revisor|regla_si|regla_no
                                   [--pieza ID] [--tema zoom|subtitulos|...] [--nota "texto corto"]
    python -m app.cli feedback-resumen --carpeta C [--dias 30] [--umbral 3]
    python -m app.cli reglas-listar|reglas-agregar|reglas-retirar --carpeta C ...   (memoria de edicion del cliente)

Reutiliza app/render/* y app/transcribe/*: aqui solo se leen argumentos, se arman rutas y se informa.
Las rutas son locales (es el PC del cliente): no se limita a MEDIA_DIR como la API.
Carpetas: TEMPLATES_DIR y WORK_DIR si estan definidas; si no, templates/ del repo y una carpeta temporal.
Sale con 0 si todo salio bien, 1 si el pedido no se pudo cumplir y 2 si los argumentos estan mal.
"""
import argparse
import dataclasses
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Llamado como archivo (python <motor>/app/cli.py …) desde cualquier carpeta: el paquete app sale de la raíz del motor.
# Así la ronda no necesita «cd» ni PYTHONPATH (comandos distintos que piden permiso).
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Settings, get_settings  # noqa: E402
from app.render import cambios as cambios_mod  # noqa: E402
from app.render import estilo, portada, vista_previa  # noqa: E402
from app.render.service import Renderer, RenderError  # noqa: E402
from app.render.validar import lineas_reporte, resumen, validar_recetas  # noqa: E402
from app.templates import estilo as plantilla_estilo  # noqa: E402
from app.templates.loader import TemplateError, load_template_file  # noqa: E402
from app.transcribe.assemblyai import TranscriberConfigError, TranscriberUpstreamError  # noqa: E402
from app.transcribe.service import AudioExtractionError, crear_transcriber  # noqa: E402
from app.transcribe.texto import formatear  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
FALLAS = (TemplateError, RenderError, AudioExtractionError, TranscriberConfigError, TranscriberUpstreamError,
          vista_previa.VistaPreviaError, portada.PortadaError, estilo.EstiloError)


class Falla(Exception):
    """Error esperado: se muestra el mensaje, sin traza."""


ENV_LOCAL = "creator-os.env"


def cargar_env_local(ruta: Path | None = None) -> list[str]:
    """Lee creator-os.env (lo escribe el instalador) sin pisar variables ya definidas.

    Formato KEY=VALOR por linea; ignora vacias y comentarios. Devuelve las claves cargadas.
    No se usa el .env de Docker para no mezclar rutas del contenedor con las del PC.
    """
    ruta = ruta or RAIZ / ENV_LOCAL
    if not ruta.is_file():
        return []
    cargadas = []
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        k, v = linea.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v
            cargadas.append(k)
    if cargadas:
        get_settings.cache_clear()
    return cargadas


def ajustes() -> Settings:
    env = os.environ.get
    return dataclasses.replace(
        get_settings(),
        templates_dir=Path(env("TEMPLATES_DIR") or RAIZ / "templates"),
        work_dir=Path(env("WORK_DIR") or Path(tempfile.gettempdir()) / "partner-content"),
    )


def _transcriber(s: Settings):
    return crear_transcriber(s)


def _archivo(p: Path, que: str) -> Path:
    if not p.is_file():
        raise Falla(f"{que} no encontrado: {p}")
    return p.resolve()


def _leer_json(p: Path, que: str):
    try:
        return json.loads(_archivo(p, que).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise Falla(f"{que} no es un JSON valido ({p}): {e}") from e


def cmd_transcribir(a, s: Settings) -> int:
    video = _archivo(a.video, "Video")
    s.work_dir.mkdir(parents=True, exist_ok=True)
    res = _transcriber(s).transcribe(video, a.idioma)
    texto = formatear(res["words"], a.decimales)
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps({**res, "texto": texto}, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.texto:
        a.texto.write_text(texto + "\n", encoding="utf-8")
    t = res.get("timing", {})
    print(f"Transcrito: {len(res['words'])} palabras, {res['duration_s']:g} s de audio, "
          f"{t.get('total_s', 0):g} s en total (modelo {t.get('model_load_s', 0):g} s, "
          f"transcripcion {t.get('transcribe_s', 0):g} s).")
    print(f"Guardado en {a.salida}" + (f" y {a.texto}" if a.texto else ""))
    return 0


def _elegir(resultados, clave: str | None, salida: Path) -> list[tuple[str, object, Path]]:
    """[(clave, receta, destino)]. Una receta -> `salida` es el MP4; varias -> --clave o `salida` es carpeta."""
    por_clave = {r.clave: r.receta for r in resultados}
    if clave is not None:
        if clave not in por_clave:
            raise Falla(f"La clave '{clave}' no esta en la receta (hay: {', '.join(por_clave)})")
        return [(clave, por_clave[clave], salida)]
    if len(por_clave) == 1:
        (k, r), = por_clave.items()
        return [(k, r, salida)]
    if salida.suffix.lower() == ".mp4":
        raise Falla(f"La receta trae {len(por_clave)} clips: usa --clave para elegir uno, "
                    "o pasa una carpeta en --salida para editarlos todos")
    return [(k, r, salida / f"{k}.mp4") for k, r in por_clave.items()]


def _plantilla(a) -> "str | Path":
    """Nombre en templates/ (--plantilla) o ruta a un YAML (--plantilla-archivo), ya validada."""
    if a.plantilla_archivo is None:
        return a.plantilla
    ruta = a.plantilla_archivo
    if not ruta.is_file():
        raise Falla(f"No encontre el archivo de plantilla: {ruta}")
    load_template_file(ruta)  # error claro antes de leer el video o la receta
    return ruta.resolve()


def cmd_editar(a, s: Settings) -> int:
    plantilla = _plantilla(a)
    video = _archivo(a.video, "Video")
    datos = _leer_json(a.receta, "Receta")
    palabras = None
    if a.transcripcion:
        palabras = _leer_json(a.transcripcion, "Transcripcion").get("words")
        if not palabras:
            raise Falla(f"La transcripcion {a.transcripcion} no trae 'words'")
    cambios = None
    if a.cambios:
        try:
            cambios = cambios_mod.leer(_leer_json(a.cambios, "Cambios"))
        except cambios_mod.CambioError as e:
            raise Falla(f"Cambios invalidos: {e}") from e
    elif a.guardar_receta:
        raise Falla("--guardar-receta solo se usa con --cambios")
    renderer = Renderer(s, lambda v: _transcriber(s).transcribe(v))
    try:
        resultados = validar_recetas(datos, lambda r: renderer.validar(r, plantilla))
    except ValueError as e:
        raise Falla(f"Receta invalida: {e}") from e
    out = resumen(resultados)
    print("\n".join(lineas_reporte(out)))
    if not out["valida"]:
        return 1

    # Un crudo de poca resolución se agranda al formato vertical: el cliente debe saberlo (lo copia el Editor en su respuesta)
    try:
        info = vista_previa.sondear(video)
        if info.get("alto") and info["alto"] < 1080:
            print(f"      aviso: el video original mide {info.get('ancho')}x{info['alto']} (menos de 1080 px de alto): "
                  "el clip se agranda y puede verse menos nitido.")
    except Exception:  # el aviso nunca detiene la edicion (sin ffprobe, archivo raro, etc.)
        pass
    s.work_dir.mkdir(parents=True, exist_ok=True)
    elegidos = _elegir(resultados, a.clave, a.salida)
    if cambios is not None and len(elegidos) > 1:
        raise Falla("Con --cambios se edita un solo clip: usa --clave para elegirlo")
    for clave, receta, destino in elegidos:
        job = Path(tempfile.mkdtemp(prefix="cli-", dir=s.work_dir))
        try:
            res = renderer.render(video, receta, plantilla, palabras, job=job, cambios=cambios)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(res.mp4), destino)
        finally:
            shutil.rmtree(job, ignore_errors=True)
        seg = res.segundos
        print(f"Editado {clave}: {res.duracion_s:g} s de clip, {res.piezas} piezas, {seg['total_s']:g} s en total "
              f"(palabras {seg['palabras_s']:g} s, cortes {seg['cortes_s']:g} s, audio {seg['audio_s']:g} s, "
              f"video {seg['ffmpeg_video_s']:g} s; {seg['lufs_final']:g} LUFS).")
        for w in res.advertencias:
            print(f"      aviso: {w}")
        if cambios is not None:
            notas = sum(1 for c in cambios if c.tipo in ("nota", "duracion"))
            print(f"Cambios aplicados: {cambios_mod.resumen(cambios)}"
                  + (f" (las {notas} nota(s) no las aplica el motor: quedan para el Editor)" if notas else "") + ".")
            if a.guardar_receta and res.receta is not None:
                a.guardar_receta.parent.mkdir(parents=True, exist_ok=True)
                a.guardar_receta.write_text(json.dumps(res.receta.model_dump(exclude_defaults=True), ensure_ascii=False,
                                                       indent=1), encoding="utf-8")
                print(f"Receta aplicada en {a.guardar_receta}")
        if a.pistas and res.pistas is not None:
            a.pistas.parent.mkdir(parents=True, exist_ok=True)
            a.pistas.write_text(json.dumps(res.pistas, ensure_ascii=False), encoding="utf-8")
            print(f"Pistas en {a.pistas}")
        print(f"Guardado en {destino}")
    return 0


def cmd_vista_previa(a, s: Settings) -> int:
    video = _archivo(a.video, "Video")
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    info = vista_previa.generar(video, a.salida, int(a.max_mb * 1024 * 1024), a.max_ancho)
    print(f"Vista previa: {info.ancho}x{info.alto}, {info.duracion_s:g} s, {info.bytes / 1048576:.2f} MB "
          f"({info.video_kbps} kbps de video, {info.intentos} intento(s), {info.segundos:g} s).")
    print(f"Guardado en {info.archivo}")
    return 0


def cmd_portada(a, s: Settings) -> int:
    video = _archivo(a.video, "Video")
    palabras = None
    if a.transcripcion:
        palabras = _leer_json(a.transcripcion, "Transcripcion").get("words") or None
    p = portada.generar(video, a.salida, a.grid, palabras)
    print(f"Portada: segundo {p.segundo:g} ({p.motivo}, nitidez {p.nitidez:g}).")
    for w in p.avisos:
        print(f"      aviso: {w}")
    print(f"Guardado en {p.salida} (1080x1920) y {p.grid} (360x480)")
    return 0


def cmd_analizar_estilo(a, s: Settings) -> int:
    inf = estilo.analizar(_archivo(a.video, "Video"), a.salida)
    d = inf.datos
    r, au, m = d["ritmo"], d["audio"], d["musica"]
    vol = f"{au['lufs_integrado']:g} LUFS" if au["lufs_integrado"] is not None else "volumen sin medir"
    print(f"Estilo: {d['ancho']}x{d['alto']} ({d['proporcion']}), {d['fps']:g} fps, {d['duracion_s']:g} s; "
          f"{r['cortes']} cortes ({r['cortes_por_minuto']:g} por minuto, plano medio {r['plano_medio_s']:g} s); "
          f"{vol}; musica de fondo: {'probable' if m['probable'] else 'no'} (confianza {m['confianza']}).")
    for w in inf.avisos:
        print(f"      aviso: {w}")
    print(f"Guardado en {a.salida / 'informe.json'} y {len(d['frames'])} fotogramas en {a.salida / 'frames'}")
    return 0


def cmd_plantilla_desde_estilo(a, s: Settings) -> int:
    informe = _leer_json(a.informe, "Informe")
    obs = _leer_json(a.observaciones, "Observaciones") if a.observaciones else {}
    datos, cambios, avisos = plantilla_estilo.generar(informe, obs, a.base, s.templates_dir)
    plantilla_estilo.escribir(datos, a.salida, a.base, cambios)
    load_template_file(a.salida)  # la que queda en disco tambien pasa el esquema
    f = datos["formato"]
    print(f"Plantilla '{datos['nombre']}' desde '{a.base}': {f['ancho']}x{f['alto']}, {f['fps']:g} fps, "
          f"{datos['audio']['objetivo_lufs']:g} LUFS, {len(cambios)} cambio(s).")
    for c in cambios:
        print(f"      cambio: {c}")
    for w in avisos:
        print(f"      aviso: {w}")
    print(f"Guardado en {a.salida}")
    return 0


def cmd_huella(a, s: Settings | None = None) -> int:
    """SHA-256 del contenido, con memoria acotada y sin configuracion del cliente."""
    huella = hashlib.sha256()
    try:
        with _archivo(a.video, "Video").open("rb") as video:
            while bloque := video.read(1024 * 1024):
                huella.update(bloque)
    except OSError as e:
        raise Falla(f"No se pudo leer el video: {e}") from e
    print(huella.hexdigest())
    return 0


VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm"}
A_MEDIAS = (".part", ".crdownload", ".tmp", ".partial")


def _duracion_s(video: Path) -> float:
    """Segundos del video con ffprobe; 0 si no se puede leer (archivo a medio copiar, sin ffprobe)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
                           capture_output=True, text=True, timeout=20)
        return round(float(json.loads(r.stdout or "{}").get("format", {}).get("duration") or 0), 1)
    except Exception:
        return 0.0


def listar_crudos(carpeta: Path, limite: int = 30, con_duracion: bool = True) -> list[dict]:
    """Videos de CONTENIDO/Crudos, el mas nuevo primero. Ignora los que se estan copiando y los que no son video."""
    if not carpeta.is_dir():
        return []
    vids = []
    for f in carpeta.iterdir():
        n = f.name.lower()
        if not f.is_file() or n.startswith(".") or n.endswith(A_MEDIAS) or f.suffix.lower() not in VIDEO_EXT:
            continue
        st = f.stat()
        vids.append((st.st_mtime, f, st.st_size))
    vids.sort(key=lambda x: x[0], reverse=True)
    out = []
    for mtime, f, size in vids[:limite]:
        out.append({
            "nombre": f.name,
            "fecha": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mtime)),
            "duracion_s": _duracion_s(f) if con_duracion else 0,
            "peso_mb": round(size / 1048576, 1),
            "_bytes": size,
            "_mtime": round(mtime, 3),
        })
    return out


def cambios_crudos(antes: list[dict], ahora: list[dict]) -> dict:
    """0.3.42 · Que cambio en Crudos desde la vuelta anterior: nuevos, borrados y renombrados.
    Renombrado = un video que ya no esta y otro nuevo con el mismo peso exacto y la misma fecha de modificacion."""
    n_antes = {x["nombre"]: x for x in antes}
    n_ahora = {x["nombre"]: x for x in ahora}
    nuevos = [n for n in n_ahora if n not in n_antes]
    borrados = [n for n in n_antes if n not in n_ahora]
    renombrados = []
    for b in list(borrados):
        xb = n_antes[b]
        for nv in nuevos:
            xn = n_ahora[nv]
            if xb.get("_bytes") is not None and xb.get("_bytes") == xn.get("_bytes") \
                    and abs(float(xb.get("_mtime", -1)) - float(xn.get("_mtime", -2))) < 0.01:
                renombrados.append({"de": b, "a": nv})
                borrados.remove(b)
                nuevos.remove(nv)
                break
    return {"nuevos": nuevos, "borrados": borrados, "renombrados": renombrados}


def cmd_crudos(a, s: Settings | None = None) -> int:
    """Lista JSON de los videos de la carpeta (para vivo/crudos). Sin configuracion del cliente."""
    carpeta = Path(a.carpeta)
    if not carpeta.is_dir():
        raise Falla(f"No existe la carpeta {carpeta}")
    items = listar_crudos(carpeta, a.limite, not a.sin_duracion)
    # 0.3.42: la lista se lee de nuevo en cada vuelta y reemplaza la anterior; `at` es la hora de la revision
    salida = {"ruta": str(carpeta.resolve()), "at": int(time.time() * 1000)}
    if a.guardar:
        antes = []
        try:
            antes = json.loads(Path(a.guardar).read_text(encoding="utf-8")).get("items", [])
        except (OSError, ValueError, AttributeError):
            antes = []
        salida["cambios"] = cambios_crudos(antes if isinstance(antes, list) else [], items)
        Path(a.guardar).parent.mkdir(parents=True, exist_ok=True)
        Path(a.guardar).write_text(json.dumps({"at": salida["at"], "items": items}, ensure_ascii=False), encoding="utf-8")
    salida["items"] = [{k: v for k, v in x.items() if not k.startswith("_")} for x in items]
    print(json.dumps(salida, ensure_ascii=False))
    return 0


def cmd_revisar_tramo(a, s: Settings | None = None) -> int:
    """0.3.42 · El tramo de la receta empieza y termina en frase completa y trae el llamado. JSON; 1 si hay errores."""
    from app import tramo
    for ruta, nombre in ((a.receta, "La receta"), (a.transcripcion, "La transcripcion")):
        if not Path(ruta).is_file():
            raise Falla(f"{nombre} no existe: {ruta}")
    try:
        r = tramo.revisar_receta(a.receta, a.transcripcion, a.llamado)
    except (ValueError, KeyError, TypeError) as e:
        raise Falla(f"No pude leer la receta o la transcripcion: {e}") from e
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["ok"] else 1


def cmd_describir_estilo(a, s: Settings | None = None) -> int:
    """0.3.42 · Que tiene de verdad una muestra de estilo (de la plantilla usada y la receta, no de lo pedido)."""
    from app.templates import describir
    try:
        print(json.dumps(describir.describir(a.plantilla_archivo, a.receta), ensure_ascii=False, indent=1))
    except (OSError, ValueError) as e:
        raise Falla(f"No pude leer la receta: {e}") from e
    return 0


def cmd_remotion_estado(a, s: Settings | None = None) -> int:
    """0.3.43 · Si los subtitulos animados (Remotion) estan listos en este computador. 1 si no."""
    from app.render import remotion
    ok, motivo = remotion.disponible()
    print(json.dumps({"disponible": ok, "motivo": motivo or None}, ensure_ascii=False))
    return 0 if ok else 1


def cmd_hyperframes_estado(a, s: Settings | None = None) -> int:
    """0.3.48 · Si los subtitulos animados con HyperFrames estan listos en este computador (Node, carpeta y navegador). 1 si no."""
    from app.render import hyperframes
    ok, motivo = hyperframes.disponible(completo=True)
    print(json.dumps({"disponible": ok, "motivo": motivo or None}, ensure_ascii=False))
    return 0 if ok else 1


def cmd_revisar_tarea(a, s: Settings | None = None) -> int:
    """0.3.42 · La tarea programada de la ronda nombra la carpeta de este cliente. 1 si no."""
    from app import tarea
    r = tarea.revisar(a.texto, a.carpeta)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["ok"] else 1


FOTOS_COLUMNAS, FOTOS_FILAS, FOTOS_ANCHO = 4, 3, 270
MAX_CADA_REVISION = 5  # 0.3.51: con mas segundos entre cuadros, `fotogramas` avisa (la revision de privacidad va con --cada 1)


def cmd_fotogramas(a, s: Settings | None = None) -> int:
    """0.3.42 · Fotogramas del clip para revisarlo antes de dejarlo en Listos (nada privado a la vista).
    Hojas de 4x3 fotogramas (uno cada `--cada` segundos, de izquierda a derecha y de arriba abajo) y un
    indice.json con el segundo de cada uno. Con `--segundos`, ademas, esos fotogramas en tamano completo."""
    video = Path(a.video)
    if not video.is_file():
        raise Falla(f"El video no existe: {video}")
    if a.cada <= 0:
        raise Falla("--cada tiene que ser mayor que 0")
    dur = _duracion_s(video)
    if dur <= 0:
        raise Falla("No pude leer el video (esta incompleto o danado)")
    sal = Path(a.salida)
    sal.mkdir(parents=True, exist_ok=True)
    for viejo in sal.glob("hoja-*.jpg"):
        viejo.unlink()
    por_hoja = FOTOS_COLUMNAS * FOTOS_FILAS
    # Con `--cada` igual o mayor que lo que dura el video, `fps=1/cada` no entrega ningun cuadro (FFmpeg -22): se toma
    # el primero y listo.
    muestreo = "select=eq(n\\,0)" if a.cada >= dur else f"fps=1/{a.cada:g}"
    vf = (f"{muestreo},scale={FOTOS_ANCHO}:-2,"
          f"tile={FOTOS_COLUMNAS}x{FOTOS_FILAS}:padding=6:margin=6:color=white")
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(video), "-vf", vf, "-q:v", "4",
                        str(sal / "hoja-%02d.jpg")], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise Falla(f"FFmpeg no pudo sacar los fotogramas: {r.stderr.strip()[-300:]}")
    tiempos = []
    k = 0
    while k * a.cada < dur - 1e-6:
        tiempos.append(round(k * a.cada, 2))
        k += 1
    hojas = []
    for i, hoja in enumerate(sorted(sal.glob("hoja-*.jpg"))):
        seg = tiempos[i * por_hoja:(i + 1) * por_hoja]
        hojas.append({"archivo": hoja.name, "segundos": seg})
    aviso = None
    if a.cada > MAX_CADA_REVISION and dur > a.cada:  # un documento que aparece entre dos cuadros no se veria
        aviso = (f"con --cada {a.cada:g} solo se ve un cuadro cada {a.cada:g} s: lo que aparezca entre dos cuadros no se ve. "
                 f"Para revisar que no haya nada privado usa --cada 1.")
        print(f"aviso: {aviso}", file=sys.stderr)
    detalle = []
    for t in a.segundos or []:
        if not 0 <= t <= dur:
            raise Falla(f"El segundo {t:g} esta fuera del clip (dura {dur:g} s)")
        dest = sal / f"detalle-{t:06.2f}.jpg"
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
                            "-frames:v", "1", "-q:v", "3", str(dest)], capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not dest.is_file():
            raise Falla(f"FFmpeg no pudo sacar el fotograma del segundo {t:g}")
        detalle.append({"archivo": dest.name, "segundo": t})
    indice = {"video": str(video), "duracion_s": dur, "cada_s": a.cada, "columnas": FOTOS_COLUMNAS,
              "filas": FOTOS_FILAS, "hojas": hojas, "detalle": detalle, **({"aviso": aviso} if aviso else {})}
    (sal / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(indice, ensure_ascii=False, indent=1))
    return 0


def _entrega(fn, *args) -> int:
    """Los subcomandos de entrega.py imprimen JSON; 1 si se rechaza (sale de la carpeta del cliente o falta la revision)."""
    from app import entrega
    try:
        print(json.dumps(fn(*args), ensure_ascii=False, indent=1))
    except entrega.Rechazo as e:
        raise Falla(str(e)) from None
    return 0


def cmd_hora(a, s: Settings | None = None) -> int:
    """La hora actual para la ronda: «<milisegundos> <AAAA-MM-DD>» (reemplaza a `python -c` con time)."""
    from app import entrega
    h = entrega.hora()
    print(h["ms"], h["fecha"])
    return 0


def cmd_copiar(a, s: Settings | None = None) -> int:
    from app import entrega
    return _entrega(entrega.copiar, a.origen, a.destino, a.carpeta)


def cmd_borrar_propuesta(a, s: Settings | None = None) -> int:
    from app import entrega
    return _entrega(entrega.borrar_propuesta, a.propuesta, a.carpeta)


def cmd_entregar(a, s: Settings | None = None) -> int:
    """Deja el clip en CONTENIDO/Listos solo si la revision de fotogramas (revision.json) quedo hecha."""
    from app import entrega
    return _entrega(entrega.entregar, a.borrador, a.listos, a.revision, a.carpeta)


def _videos(fn, *args, **kw) -> int:
    """Los subcomandos de videos.py imprimen JSON; 1 si se rechazan (carpeta no autorizada, no es video, sin espacio...)."""
    from app import videos
    try:
        print(json.dumps(fn(*args, **kw), ensure_ascii=False, indent=1))
    except videos.Rechazo as e:
        raise Falla(str(e)) from None
    return 0


def cmd_buscar_videos(a, s: Settings | None = None) -> int:
    """Fase 1 del Editor maestro: los videos del cliente (solo video, recientes), de Crudos y de sus carpetas autorizadas."""
    from app import videos
    aut = videos.carpetas_autorizadas(a.carpeta)
    carpetas = list(aut) + [Path(x) for x in a.extra or []]
    if a.por_defecto:
        carpetas += videos.carpetas_de_siempre()
    lista = videos.buscar(carpetas, aut, a.dias, a.max, a.nombre, crudos=aut[0])
    print(json.dumps({"carpetas": [str(c) for c in carpetas], "videos": lista}, ensure_ascii=False, indent=1))
    return 0


def cmd_autorizar_carpeta(a, s: Settings | None = None) -> int:
    from app import videos
    return _videos(videos.autorizar, a.carpeta, a.ruta)


def cmd_traer_video(a, s: Settings | None = None) -> int:
    from app import videos
    return _videos(videos.traer, a.origen, a.carpeta, confirmado=a.confirmado, acepto_grande=a.acepto_grande)


def _memoria(fn, *args, **kw) -> int:
    """Los subcomandos de memoria.py imprimen JSON; 1 si se rechazan (regla repetida, tope, texto vacio...)."""
    from app import memoria
    try:
        print(json.dumps(fn(*args, **kw), ensure_ascii=False, indent=1))
    except memoria.Rechazo as e:
        raise Falla(str(e)) from None
    return 0


def cmd_feedback_anotar(a, s: Settings | None = None) -> int:
    from app import memoria
    return _memoria(memoria.anotar, a.carpeta, a.tipo, a.pieza, a.tema, a.nota)


def cmd_feedback_resumen(a, s: Settings | None = None) -> int:
    from app import memoria
    return _memoria(memoria.resumen, a.carpeta, a.dias, a.umbral)


def cmd_reglas_listar(a, s: Settings | None = None) -> int:
    from app import memoria
    return _memoria(memoria.reglas_listar, a.carpeta)


def cmd_reglas_agregar(a, s: Settings | None = None) -> int:
    from app import memoria
    return _memoria(memoria.reglas_agregar, a.carpeta, a.texto, a.origen)


def cmd_reglas_retirar(a, s: Settings | None = None) -> int:
    from app import memoria
    return _memoria(memoria.reglas_retirar, a.carpeta, a.n, a.texto, a.motivo)


def cmd_retirar_clip(a, s: Settings | None = None) -> int:
    from app import entrega
    return _entrega(entrega.retirar_clip, a.clip, a.carpeta)


def cmd_validar_estilo(a, s: Settings) -> int:
    """0.3.41 · Revisa el estilo de un cliente antes de mostrar la muestra. JSON en la salida; 1 si no se puede usar."""
    from app.templates import validar_estilo
    r = validar_estilo.validar(a.plantilla_archivo, s.templates_dir, a.base, a.receta)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["valida"] else 1


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.cli", description="Motor de edicion sin servidor.")
    p.add_argument("--trabajo", type=Path, help="carpeta de temporales (en lugar de la variable WORK_DIR); va antes del comando")
    sub = p.add_subparsers(dest="comando", required=True)

    t = sub.add_parser("transcribir", help="video -> palabras con tiempos y texto pegable (JSON)")
    t.add_argument("--video", type=Path, required=True)
    t.add_argument("--salida", type=Path, required=True, help="JSON: words, texto, timing")
    t.add_argument("--texto", type=Path, help="ademas, el texto pegable en un .txt")
    t.add_argument("--idioma", help="por defecto WHISPER_LANGUAGE (es)")
    t.add_argument("--decimales", type=int, choices=(1, 2), default=1)
    t.set_defaults(fn=cmd_transcribir)

    e = sub.add_parser("editar", help="video + receta + plantilla -> MP4 cortado y subtitulado")
    e.add_argument("--video", type=Path, required=True)
    e.add_argument("--receta", type=Path, required=True, help="JSON con una receta o varias por clave")
    pl = e.add_mutually_exclusive_group(required=True)
    pl.add_argument("--plantilla", help="nombre en templates/ (por ejemplo demo)")
    pl.add_argument("--plantilla-archivo", type=Path,
                    help="ruta a un YAML de plantilla (la del cliente: <carpeta>/estilo/plantilla.yaml)")
    e.add_argument("--salida", type=Path, required=True, help="MP4; con varias recetas y sin --clave, una carpeta")
    e.add_argument("--clave", help="con varias recetas: cual editar")
    e.add_argument("--transcripcion", type=Path, help="JSON de 'transcribir' (evita transcribir otra vez)")
    e.add_argument("--cambios", type=Path, help="JSON con los cambios del Estudio de video (tiempos del clip entregado)")
    e.add_argument("--guardar-receta", type=Path, help="con --cambios: guarda la receta aplicada (para otra ronda de cambios)")
    e.add_argument("--pistas", type=Path, help="JSON con tramos, subtitulos y musica en tiempos del clip (para el editor de la plataforma)")
    e.set_defaults(fn=cmd_editar)

    v = sub.add_parser("vista-previa", help="MP4 liviano para la plataforma (<= 20 MB, <= 720 px de ancho)")
    v.add_argument("--video", type=Path, required=True)
    v.add_argument("--salida", type=Path, required=True)
    v.add_argument("--max-mb", type=float, default=vista_previa.MAX_BYTES / 1048576)
    v.add_argument("--max-ancho", type=int, default=vista_previa.MAX_ANCHO)
    v.set_defaults(fn=cmd_vista_previa)

    po = sub.add_parser("portada", help="clip -> portada JPG 1080x1920 (primeros 3 s) y vista de cuadricula 360x480")
    po.add_argument("--video", type=Path, required=True)
    po.add_argument("--salida", type=Path, required=True, help="JPG de la portada")
    po.add_argument("--grid", type=Path, help="JPG de la cuadricula (por defecto <salida>_grid.jpg)")
    po.add_argument("--transcripcion", type=Path, help="JSON con 'words' del clip: elige cuando el gancho esta en pantalla")
    po.set_defaults(fn=cmd_portada)

    ae = sub.add_parser("analizar-estilo", help="video de referencia -> informe.json (formato, ritmo, audio) y 8 fotogramas")
    ae.add_argument("--video", type=Path, required=True)
    ae.add_argument("--salida", type=Path, required=True, help="carpeta: informe.json y frames/")
    ae.set_defaults(fn=cmd_analizar_estilo)

    pe = sub.add_parser("plantilla-desde-estilo", help="informe + observaciones del Editor -> plantilla YAML valida")
    pe.add_argument("--informe", type=Path, required=True, help="informe.json de analizar-estilo")
    pe.add_argument("--observaciones", type=Path, help="JSON del Editor (subtitulos, zoom, gancho); ver MOTOR-0.3.35.md")
    pe.add_argument("--base", default="demo", help="plantilla de templates/ de la que se parte (por defecto demo)")
    pe.add_argument("--salida", type=Path, required=True, help="YAML de la plantilla nueva")
    pe.set_defaults(fn=cmd_plantilla_desde_estilo)

    ve = sub.add_parser("validar-estilo", help="revisa el estilo de un cliente (legibilidad, zona segura, audio, archivos)")
    ve.add_argument("--plantilla-archivo", type=Path, required=True, help="YAML del estilo del cliente (su carpeta estilo/)")
    ve.add_argument("--base", default="demo", help="plantilla de templates/ con la que se compara")
    ve.add_argument("--receta", type=Path, help="0.3.42: receta de la muestra; revisa que los graficos (logo) no queden en la interfaz de Instagram")
    ve.set_defaults(fn=cmd_validar_estilo)

    h = sub.add_parser("huella", help="SHA-256 del video por bloques, sin leer configuracion")
    h.add_argument("--video", type=Path, required=True)
    h.set_defaults(fn=cmd_huella)

    c = sub.add_parser("crudos", help="lista JSON de los videos de una carpeta (CONTENIDO/Crudos), el mas nuevo primero")
    c.add_argument("--carpeta", type=Path, required=True)
    c.add_argument("--limite", type=int, default=30)
    c.add_argument("--sin-duracion", action="store_true", help="no llama a ffprobe")
    c.add_argument("--guardar", type=Path,
                   help="0.3.42: JSON de la vuelta anterior; compara (nuevos, borrados, renombrados) y lo reemplaza")
    c.set_defaults(fn=cmd_crudos)

    rt = sub.add_parser("revisar-tramo", help="0.3.42: el clip empieza y termina en frase completa y trae el llamado")
    rt.add_argument("--receta", type=Path, required=True)
    rt.add_argument("--transcripcion", type=Path, required=True, help="JSON de 'transcribir' del video original")
    rt.add_argument("--llamado", help="llamado del guion o del MD (por ejemplo «Comenta PROMPT»); vacio = busca «Comenta …»")
    rt.set_defaults(fn=cmd_revisar_tramo)

    de = sub.add_parser("describir-estilo", help="0.3.42: que tiene de verdad una muestra (de la plantilla usada, no de lo pedido)")
    de.add_argument("--plantilla-archivo", type=Path, required=True)
    de.add_argument("--receta", type=Path, help="receta de la muestra (rotulos, graficos, filtros y gancho que pide)")
    de.set_defaults(fn=cmd_describir_estilo)

    rem = sub.add_parser("remotion-estado", help="0.3.43: los subtitulos animados (Remotion) estan listos en este computador")
    rem.set_defaults(fn=cmd_remotion_estado)
    hf = sub.add_parser("hyperframes-estado", help="0.3.48: los subtitulos animados (HyperFrames) estan listos en este computador")
    hf.set_defaults(fn=cmd_hyperframes_estado)

    rta = sub.add_parser("revisar-tarea", help="0.3.42: la tarea programada de la ronda apunta a la carpeta de este cliente")
    rta.add_argument("--texto", required=True, help="la instruccion de la tarea programada")
    rta.add_argument("--carpeta", required=True, help="carpeta del cliente que se instala (clientes/<cid>)")
    rta.set_defaults(fn=cmd_revisar_tarea)

    fo = sub.add_parser("fotogramas", help="0.3.42: hojas de fotogramas del clip para revisarlo antes de entregarlo")
    fo.add_argument("--video", type=Path, required=True)
    fo.add_argument("--salida", type=Path, required=True, help="carpeta: hoja-NN.jpg e indice.json")
    fo.add_argument("--cada", type=float, default=1.0, help="segundos entre fotogramas (por defecto 1)")
    fo.add_argument("--segundos", type=float, nargs="*", help="ademas, estos segundos en tamano completo (para mirar de cerca)")
    fo.set_defaults(fn=cmd_fotogramas)

    sub.add_parser("hora", help="la hora actual: <milisegundos> <AAAA-MM-DD>").set_defaults(fn=cmd_hora)

    co = sub.add_parser("copiar", help="copia un archivo dentro de la carpeta del cliente (no mueve ni borra el origen)")
    co.add_argument("--origen", type=Path, required=True)
    co.add_argument("--destino", type=Path, required=True)
    co.add_argument("--carpeta", type=Path, required=True, help="carpeta del cliente: origen y destino tienen que estar dentro")
    co.set_defaults(fn=cmd_copiar)

    bp = sub.add_parser("borrar-propuesta", help="borra una propuesta de estilo (estilo/propuesta-<n>.yaml) del cliente")
    bp.add_argument("--propuesta", type=Path, required=True)
    bp.add_argument("--carpeta", type=Path, required=True)
    bp.set_defaults(fn=cmd_borrar_propuesta)

    en = sub.add_parser("entregar", help="copia el clip a CONTENIDO/Listos solo si la revision de fotogramas esta hecha")
    en.add_argument("--borrador", type=Path, required=True, help="el clip en trabajo/borrador")
    en.add_argument("--listos", type=Path, required=True, help="destino: CONTENIDO/Listos/<nombre>.mp4")
    en.add_argument("--revision", type=Path, required=True, help="carpeta con hoja-NN.jpg y revision.json")
    en.add_argument("--carpeta", type=Path, required=True)
    en.set_defaults(fn=cmd_entregar)

    rc = sub.add_parser("retirar-clip", help="saca un clip de CONTENIDO/Listos y lo guarda en trabajo/rechazados (no lo borra)")
    rc.add_argument("--clip", type=Path, required=True, help="CONTENIDO/Listos/<nombre>.mp4")
    rc.add_argument("--carpeta", type=Path, required=True)
    rc.set_defaults(fn=cmd_retirar_clip)

    bv = sub.add_parser("buscar-videos", help="lista los videos del cliente (solo video, recientes) en Crudos y en sus carpetas autorizadas")
    bv.add_argument("--carpeta", type=Path, required=True, help="carpeta del cliente")
    bv.add_argument("--extra", type=Path, nargs="*", help="otras carpetas donde mirar (salen como no autorizadas)")
    bv.add_argument("--por-defecto", action="store_true", help="mira tambien Videos, Descargas y Escritorio (salen como no autorizadas)")
    bv.add_argument("--dias", type=int, default=30, help="solo videos de los ultimos N dias (por defecto 30)")
    bv.add_argument("--max", type=int, default=10, help="maximo de videos en la lista (por defecto 10)")
    bv.add_argument("--nombre", help="parte del nombre, sin importar mayusculas ni tildes")
    bv.set_defaults(fn=cmd_buscar_videos)

    ac = sub.add_parser("autorizar-carpeta", help="guarda una carpeta de videos del cliente (con su si) en creator-os.local.json")
    ac.add_argument("--carpeta", type=Path, required=True, help="carpeta del cliente")
    ac.add_argument("--ruta", type=Path, required=True, help="la carpeta de videos que el cliente autorizo")
    ac.set_defaults(fn=cmd_autorizar_carpeta)

    tv = sub.add_parser("traer-video", help="copia un video a CONTENIDO/Crudos (no mueve ni toca el original)")
    tv.add_argument("--origen", type=Path, required=True)
    tv.add_argument("--carpeta", type=Path, required=True, help="carpeta del cliente")
    tv.add_argument("--confirmado", action="store_true", help="el cliente senalo este archivo exacto (fuera de una carpeta autorizada)")
    tv.add_argument("--acepto-grande", action="store_true", help="confirma copiar un video de 2 GB o mas")
    tv.set_defaults(fn=cmd_traer_video)

    fa = sub.add_parser("feedback-anotar", help="anota una senal de lo que paso con una pieza (estilo/feedback.jsonl)")
    fa.add_argument("--carpeta", type=Path, required=True, help="carpeta del cliente")
    fa.add_argument("--tipo", required=True, help="aprobada, cambios, descartada, manual, revisor, regla_si o regla_no")
    fa.add_argument("--pieza", help="id de la pieza")
    fa.add_argument("--tema", default="otro", help="zoom, subtitulos, gancho, musica, ritmo, duracion, marco, encuadre, titulos, color, privacidad u otro")
    fa.add_argument("--nota", help="una frase corta con tus palabras (no copies texto privado)")
    fa.set_defaults(fn=cmd_feedback_anotar)

    fr = sub.add_parser("feedback-resumen", help="cuenta las senales recientes y dice que temas se repiten (candidatos a regla)")
    fr.add_argument("--carpeta", type=Path, required=True)
    fr.add_argument("--dias", type=int, default=30)
    fr.add_argument("--umbral", type=int, default=3, help="desde cuantas senales negativas del mismo tema se propone una regla")
    fr.set_defaults(fn=cmd_feedback_resumen)

    rl = sub.add_parser("reglas-listar", help="las reglas aprendidas del cliente, con su numero y las que parecen contradecirse")
    rl.add_argument("--carpeta", type=Path, required=True)
    rl.set_defaults(fn=cmd_reglas_listar)

    ra = sub.add_parser("reglas-agregar", help="agrega una regla aprendida (sin duplicar, maximo 30, sin datos privados)")
    ra.add_argument("--carpeta", type=Path, required=True)
    ra.add_argument("--texto", required=True)
    ra.add_argument("--origen", default="cliente", help="de donde sale (por ejemplo: «pidio cambios 3 veces» o «pedido del cliente»)")
    ra.set_defaults(fn=cmd_reglas_agregar)

    rr = sub.add_parser("reglas-retirar", help="retira una regla y la deja anotada en reglas-retiradas.md")
    rr.add_argument("--carpeta", type=Path, required=True)
    rr.add_argument("--n", type=int, help="numero de la regla (de reglas-listar)")
    rr.add_argument("--texto", help="parte del texto de la regla")
    rr.add_argument("--motivo", default="")
    rr.set_defaults(fn=cmd_reglas_retirar)
    return p


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    a = _parser().parse_args(argv)
    if a.comando in ("huella", "crudos", "revisar-tramo", "fotogramas", "describir-estilo", "revisar-tarea", "remotion-estado", "hyperframes-estado",
                      "hora", "copiar", "borrar-propuesta", "entregar", "retirar-clip", "buscar-videos", "autorizar-carpeta", "traer-video",
                      "feedback-anotar", "feedback-resumen", "reglas-listar", "reglas-agregar", "reglas-retirar"):
        try:
            return a.fn(a, None)
        except Falla as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    cargar_env_local()
    if a.trabajo:
        os.environ["WORK_DIR"] = str(a.trabajo)
    t0 = time.perf_counter()
    try:
        code = a.fn(a, ajustes())
    except (Falla, *FALLAS) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    if code == 0:
        print(f"Listo en {time.perf_counter() - t0:.1f} s.")
    return code


if __name__ == "__main__":
    sys.exit(main())
