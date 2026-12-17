"""Render: video + receta + plantilla -> MP4.

Pasos: cortes en el valle de energia real, subtitulos, color (LUT), mezcla de audio y exportacion.
Corre como trabajo en segundo plano (app/jobs.py); los temporales viven en work_dir/jobs/<id>.
"""
import logging
import re
import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from app.config import Settings
from app.render import graph, mezcla, revision, subs
from app.render import hyperframes as capa_hyperframes
from app.render import remotion as capa_remotion
from app.render.cambios import CambioError
from app.render.cambios import aplicar as aplicar_cambios
from app.render.cuts import Cortador, calcular_db
from app.render.receta import TOLERANCIA_PAUSA_S, Receta
from app.templates.loader import cargar as cargar_plantilla, missing_assets
from app.transcribe.service import extract_audio

log = logging.getLogger("partner.render")

_ocupado = threading.Lock()  # un render a la vez: FFmpeg usa toda la CPU


class RenderError(Exception):
    """El pedido no se puede cumplir (archivo faltante, receta no soportada, FFmpeg fallo)."""


@dataclass
class Resultado:
    mp4: Path
    job: Path
    nombre: str
    duracion_s: float
    piezas: int
    segundos: dict
    advertencias: list[str]
    receta: Receta | None = None  # con --cambios: la receta aplicada (piezas fijas) para la siguiente ronda
    pistas: dict | None = None    # 0.3.40 · para el editor de la plataforma: tramos, subtitulos y musica en tiempos del clip


def _lufs(args: list[str]) -> float:
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", *args, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=1800)  # que el motor nunca se quede colgado
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    if not m:
        raise RenderError("No se pudo medir el volumen: " + r.stderr.strip()[-300:])
    return float(m[-1])


AUDIO_INTENTOS = 3         # pasadas de audio para acercarse al volumen de la plantilla
TOLERANCIA_LUFS = 0.3      # diferencia aceptada respecto al objetivo
TOLERANCIA_PICO_DB = 0.1   # margen sobre el pico maximo de la plantilla (redondeos del codec)


def _medir(wav: Path) -> tuple[float, float]:
    """Volumen integrado (LUFS) y pico real (dBTP) de un audio."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(wav), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=1800)  # que el motor nunca se quede colgado
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    if not i or not p:
        raise RenderError("No se pudo medir el volumen final: " + r.stderr.strip()[-300:])
    return float(i[-1]), float(p[-1])


def _normalizar(palabras) -> list[tuple[str, float, float]]:
    out = []
    for w in palabras:
        if isinstance(w, dict):
            out.append((str(w["word"]).strip(), float(w["start"]), float(w["end"])))
        else:
            out.append((str(w[0]).strip(), float(w[1]), float(w[2])))
    return out


def _bajo(base: Path, rel: str, que: str) -> Path:
    p = (base / rel).resolve()
    if not p.is_relative_to(base.resolve()):
        raise RenderError(f"{que}: la ruta debe estar dentro de su carpeta")
    if not p.is_file():
        raise RenderError(f"{que} no encontrado: {rel}")
    return p


def asignar_pausas(receta: Receta, pieces: list[tuple[float, float]]) -> dict[int, float]:
    """{indice de pieza: segundos}. Cada `pausa` [fin, s] va tras la pieza que contiene `fin`
    (o la ultima que empieza antes); `fin` no puede quedar mas alla del final de esa pieza + tolerancia."""
    out: dict[int, float] = {}
    for fin, seg in receta.pausa:
        idx = max((i for i, (p, _) in enumerate(pieces) if p <= fin + 0.05), default=None)
        if idx is None or fin > pieces[idx][1] + TOLERANCIA_PAUSA_S + 1.5:
            raise RenderError(f"pausa [{fin}, {seg}]: el tiempo {fin} no cae dentro de ningun tramo del clip")
        out[idx] = out.get(idx, 0.0) + seg
    return out


def _luts(tpl, templates_dir: Path, slog: bool) -> tuple[list[str], list[str]]:
    """(rutas de LUT a aplicar, advertencias). Si falta algun archivo se renderiza sin LUT: no falla."""
    lista = tpl.color.lut if slog else tpl.color.lut[-1:]
    faltan = [p for p in lista if not (templates_dir / p).is_file()]
    if faltan:
        return [], ["Sin LUT: no existe " + ", ".join(faltan) + " en la carpeta de plantillas. "
                    "Se renderizo sin correccion de color."]
    return [str(templates_dir / p) for p in lista], []


def _revisar(job: Path, video: Path, receta: Receta, tpl, pieces, pausas, hay_mejorada: bool):
    """(avisos, audio reparado o None). Una revision que falla solo se registra: nunca detiene el render."""
    rev = tpl.revision
    avisos: list[str] = []
    reparado = None

    def a_clip(t: float) -> float:
        return subs.a_salida(t, pieces, pausas)

    if rev.microcortes and not hay_mejorada:  # con voz mejorada el audio del bruto no se usa
        try:
            ra = revision.revisar_audio(video, pieces, rev.reparar_microcortes, job)
            avisos += revision.texto_microcortes(ra, a_clip)
            reparado = ra if ra.wav is not None else None
        except Exception as e:  # noqa: BLE001
            log.warning("revision de microcortes omitida: %s", e)
    if rev.saltos_imagen and len(pieces) > 1:
        try:
            f = tpl.formato
            cxr = 0.5 if f.recorte == "centro" else receta.cx
            recorte = (graph.region_para_analisis(receta, f, cxr) if receta.region is not None
                       else revision.filtro_recorte(f.ancho, f.alto, cxr))
            saltos = revision.medir_saltos(video, pieces, recorte)
            avisos += revision.texto_saltos(saltos, pieces, rev.salto_umbral, a_clip)
        except Exception as e:  # noqa: BLE001
            log.warning("revision de saltos de imagen omitida: %s", e)
    if receta.region is not None:  # 0.3.46: avisar si usar solo una zona obliga a agrandar la imagen
        try:
            from app.render import vista_previa
            info = vista_previa.sondear(video)
            k = graph.ampliacion(receta, tpl.formato, info["ancho"], info["alto"])
            if k > AMPLIACION_AVISO:
                avisos.append(f"Se usa solo una zona del video ({round((receta.region.x1 - receta.region.x0) * 100)} % del ancho, "
                              f"{round((receta.region.y1 - receta.region.y0) * 100)} % del alto) y la imagen se agranda {k:.1f} veces: "
                              "se ve menos nitida. " + ("Con el ajuste «centrar» se agranda menos." if receta.region.ajuste == "llenar"
                                         else "Ya esta en «centrar» (agranda lo minimo para llenar el ancho): una zona mas ancha se veria mas nitida."))
        except Exception as e:  # noqa: BLE001
            log.warning("aviso de ampliacion omitido: %s", e)
    if receta.zooms or receta.partida is not None:  # 0.3.46: el zoom y los paneles tambien agrandan la imagen
        try:
            from app.render import vista_previa
            info = vista_previa.sondear(video)
            if receta.zooms:
                k0 = graph.ampliacion(receta, tpl.formato, info["ancho"], info["alto"])
                kz = k0 * max(z.escala for z in receta.zooms)
                if kz > AMPLIACION_AVISO:
                    base = (f"Sin zoom, la imagen ya se agranda {k0:.1f} veces (el video original es mas chico que el formato)"
                            if k0 > 1.05 else "Sin zoom, la imagen no se agranda")
                    avisos.append(f"Con el zoom, la imagen llega a agrandarse {kz:.1f} veces respecto del video original. {base}: "
                                  "se ve menos nitida. Baja la escala del zoom.")
            if receta.partida is not None:
                for n, ((w, h), pan) in enumerate(zip(graph.tamanos_partida(receta, tpl.formato), receta.partida.paneles), 1):
                    k = graph.ampliacion_zona(pan.region, w, h, info["ancho"], info["alto"])
                    if k > AMPLIACION_AVISO:
                        sug = ("Elige una zona mas grande." if pan.region.ajuste == "centrar"
                               else "Elige una zona mas grande o el ajuste «centrar» (agranda menos).")
                        avisos.append(f"En la pantalla partida, el panel {n} agranda la imagen {k:.1f} veces: se ve menos nitida. {sug}")
        except Exception as e:  # noqa: BLE001
            log.warning("aviso de ampliacion (zoom y pantalla partida) omitido: %s", e)
    return avisos, reparado


MUSICA_EXT = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".flac"}
AMPLIACION_AVISO = 1.4  # 0.3.46: desde cuantas veces de zoom se avisa de que la imagen pierde nitidez


def _pistas(pieces, pausas, dur, items, receta: Receta, carpeta_musica: Path, gancho) -> dict:
    """Lo que la plataforma dibuja en el editor: todo en segundos del clip entregado."""
    tramos = []
    for p, q in pieces:
        a, b = subs.a_salida(p, pieces, pausas), subs.a_salida(q, pieces, pausas)
        if b > a:
            tramos.append([round(a, 2), round(b, 2)])
    disponibles = []
    try:
        disponibles = sorted(f.name for f in carpeta_musica.iterdir() if f.is_file() and f.suffix.lower() in MUSICA_EXT)[:30]
    except OSError:
        pass
    subt = [[round(t0, 2), round(t1, 2), str(txt)[:80]] for txt, t0, t1 in items][:300]
    etapas = [["content_cut", f"Corto {max(0, len(pieces) - 1)} pausas" if len(pieces) > 1 else "Un solo tramo"],
              ["closed_caption", f"{len(subt)} subtitulos" if subt else "Sin subtitulos"],
              ["music_note", receta.musica or "Sin musica"]]
    if gancho:
        etapas.insert(0, ["bolt", "Gancho al inicio"])
    return {"duracion_s": round(dur, 2), "tramos": tramos, "subtitulos": subt, "musica": receta.musica,
            "musica_disponibles": disponibles, "etapas": etapas}


class Renderer:
    def __init__(self, settings: Settings, transcribir: Callable[[Path], dict]):
        self._s = settings
        self._transcribir = transcribir

    def validar(self, receta: Receta, plantilla: "str | Path") -> list[str]:
        """Revisa lo que se puede revisar sin renderizar (plantilla, regla, musica, pausas).
        Devuelve las advertencias; lanza TemplateNotFound / TemplateError / RenderError si no se puede cumplir."""
        s = self._s
        tpl = cargar_plantilla(plantilla, s.templates_dir)
        faltan = [x for x in missing_assets(tpl, s.templates_dir) if x not in tpl.color.lut]  # el LUT solo avisa
        if faltan:
            raise RenderError("A la plantilla le faltan archivos: " + ", ".join(faltan))
        regla = receta.reglas or tpl.cortes.regla_defecto
        if regla not in tpl.cortes.reglas:
            raise RenderError(
                f"La regla de corte '{regla}' no existe en la plantilla (disponibles: {', '.join(tpl.cortes.reglas)})")
        if receta.musica:
            _bajo(s.templates_dir / tpl.audio.musica.carpeta, receta.musica, "Musica")
        if receta.mejorada:
            _bajo(s.media_dir, receta.mejorada, "Voz mejorada")
        for fin, seg in receta.pausa:
            if not any(a - 0.05 <= fin <= b + TOLERANCIA_PAUSA_S for a, b in receta.tramos):
                raise RenderError(f"pausa [{fin}, {seg}]: el tiempo {fin} no cae dentro de ningun tramo de la receta")
        return _luts(tpl, s.templates_dir, receta.slog)[1]

    def render(self, video: Path, receta: Receta, plantilla: "str | Path", palabras=None, job: Path | None = None,
               cambios: list | None = None) -> Resultado:
        """`job`: carpeta de trabajo (la crea y la borra al fallar el propio Renderer solo si no se pasa)."""
        with _ocupado:
            propio = job is None
            if propio:
                job = self._s.work_dir / "jobs" / uuid.uuid4().hex
            job.mkdir(parents=True, exist_ok=True)
            try:
                return self._render(job, video, receta, plantilla, palabras, cambios)
            except BaseException:
                if propio:
                    shutil.rmtree(job, ignore_errors=True)
                raise

    def _render(self, job: Path, video: Path, receta: Receta, plantilla: "str | Path", palabras,
                cambios: list | None = None) -> Resultado:
        t_total = time.perf_counter()
        tiempos: dict[str, float] = {}
        s = self._s
        tpl = cargar_plantilla(plantilla, s.templates_dir)
        faltan = [x for x in missing_assets(tpl, s.templates_dir) if x not in tpl.color.lut]
        if faltan:
            raise RenderError("A la plantilla le faltan archivos: " + ", ".join(faltan))
        luts, advertencias = _luts(tpl, s.templates_dir, receta.slog)  # LUT ausente: se renderiza sin el y se avisa

        regla_nombre = receta.reglas or tpl.cortes.regla_defecto
        if regla_nombre not in tpl.cortes.reglas:
            raise RenderError(
                f"La regla de corte '{regla_nombre}' no existe en la plantilla "
                f"(disponibles: {', '.join(tpl.cortes.reglas)})"
            )
        regla = tpl.cortes.reglas[regla_nombre]

        musica = mejorada = None
        if receta.musica:
            musica = _bajo(s.templates_dir / tpl.audio.musica.carpeta, receta.musica, "Musica")
        if receta.mejorada:
            mejorada = _bajo(s.media_dir, receta.mejorada, "Voz mejorada")

        # palabras: las de la peticion o las del transcriptor configurado
        t0 = time.perf_counter()
        if palabras:
            words = _normalizar(palabras)
        else:
            words = _normalizar(self._transcribir(video)["words"])
        tiempos["palabras_s"] = round(time.perf_counter() - t0, 2)

        # cortes
        t0 = time.perf_counter()
        tramos = receta.tramos
        if receta.piezas:
            pieces = [(float(p), float(q)) for p, q in receta.piezas]
        else:
            wav = job / "audio.wav"
            extract_audio(video, wav)
            db = calcular_db(wav, tpl.cortes.paso_s)
            pieces = Cortador(db, words, tpl.cortes, regla, receta.sin_huecos).calcular(
                tramos, receta.tope, receta.piso)
        if not pieces:
            raise RenderError("Los cortes no dejaron ningun tramo")
        rev = tpl.revision
        if rev and not receta.piezas:  # las piezas a mano ya estan verificadas
            pieces, _ = revision.proteger_finales(pieces, words, rev.fin_palabra_min_s, receta.tope)
        pausas = asignar_pausas(receta, pieces)
        aplicada = None
        if cambios:  # cambios manuales con tiempos del clip entregado (las piezas de arriba)
            try:
                receta, pieces, pausas = aplicar_cambios(cambios, receta, pieces, pausas, words, tpl.subtitulos)
            except CambioError as e:
                raise RenderError(f"No se pudieron aplicar los cambios: {e}") from e
            tramos, aplicada = receta.tramos, receta
        dur = sum(q - p for p, q in pieces) + sum(pausas.values())
        tiempos["cortes_s"] = round(time.perf_counter() - t0, 2)

        # revisiones del corte: microcortes del microfono y saltos de imagen (solo avisan o reparan, nunca fallan)
        audio_src, pieces_audio = video, pieces
        if rev:
            t0 = time.perf_counter()
            avisos, reparado = _revisar(job, video, receta, tpl, pieces, pausas, bool(mejorada))
            advertencias += avisos
            if reparado is not None:  # la pasada de audio lee el audio reparado (empieza en `inicio` del original)
                audio_src = reparado.wav
                pieces_audio = [(round(p - reparado.inicio, 4), round(q - reparado.inicio, 4)) for p, q in pieces]
            tiempos["revision_s"] = round(time.perf_counter() - t0, 2)

        # subtitulos
        ass_path = None
        items_subs: list = []
        gancho = None  # (seccion de la plantilla, texto ASS, segundo en que termina)
        g = tpl.gancho
        if g is not None and g.activo:
            palabras_g, idx, avisos = subs.texto_gancho(receta, words, pieces, g.palabras_max)
            advertencias += avisos
            if palabras_g:
                texto_g, avisos = subs.texto_ass_gancho(palabras_g, idx, g, tpl.subtitulos, tpl.formato.ancho)
                advertencias += avisos
                gancho = (g, texto_g, round(min(g.duracion_s, dur), 2))
        elif receta.gancho is not None:
            advertencias.append("la receta trae gancho, pero la plantilla lo tiene apagado (gancho.activo): no se dibuja.")
        # 0.3.41 · rotulos por tramo (solo si la plantilla los activa; si no, se avisa y no se dibujan)
        rot = None
        if receta.rotulos:
            if tpl.rotulos and tpl.rotulos.activo:
                rot = (tpl.rotulos, [x for x in receta.rotulos if x.desde < dur])
            else:
                advertencias.append("la receta trae rotulos, pero la plantilla no los tiene activos: no se dibujan.")
        if receta.graficos and not (tpl.graficos and tpl.graficos.activo):
            advertencias.append("la receta trae graficos, pero la plantilla no los tiene activos: no se dibujan.")
        if receta.filtros and not (tpl.filtros and tpl.filtros.activo):
            advertencias.append("la receta trae filtros, pero la plantilla no los tiene activos: no se aplican.")
        marco = None  # 0.3.46 · marco de camara REC (lo pide la receta; se dibuja siempre dentro de las zonas seguras)
        if receta.marco is not None:
            if receta.marco.desde >= dur:
                advertencias.append(f"el marco REC empieza en el segundo {receta.marco.desde:g}, despues del final del clip: no se dibuja.")
            else:
                marco = (receta.marco, dur)
        for z in receta.zooms:  # 0.3.46: lo que empieza despues del final del clip no se ve
            if z.desde >= dur:
                advertencias.append(f"el zoom que empieza en el segundo {z.desde:g} queda despues del final del clip: no se aplica.")
        if receta.partida is not None and receta.partida.desde >= dur:
            advertencias.append(f"la pantalla partida empieza en el segundo {receta.partida.desde:g}, despues del final del clip: no se ve.")
        capa = None  # 0.3.43 · (patron de la secuencia de PNG, fps) de los subtitulos animados
        if tpl.subtitulos.activo or gancho or rot or marco:
            items = []
            if tpl.subtitulos.activo:
                bw = subs.bloques_palabras(words, tramos, pieces, receta, tpl.subtitulos.max_caracteres_bloque, pausas,
                                           tpl.subtitulos.palabras_por_bloque)
                if gancho:  # mientras dura el gancho no hay subtitulos
                    fin_g = gancho[2]
                    bw = [(t, max(a, fin_g), b, [p for p in pal if p[2] > fin_g]) for t, a, b, pal in bw
                          if b - max(a, fin_g) >= subs.MIN_BLOQUE_S]
                items = [(t, a, b) for t, a, b, _ in bw]
                advertencias += subs.avisos_zona(items, tpl.subtitulos, tpl.formato.ancho)
                items_subs = items
                if tpl.subtitulos.motor in ("remotion", "hyperframes"):  # 0.3.48: HyperFrames, alternativa a Remotion
                    capa_mod = capa_hyperframes if tpl.subtitulos.motor == "hyperframes" else capa_remotion
                    fps_capa = graph._fps_float(receta.fps) if receta.fps else tpl.formato.fps
                    try:
                        m_izq, m_der, margen_v = subs.margenes(tpl.subtitulos, tpl.formato.alto, receta.margen_v)
                        fuente_f = capa_mod.archivo_fuente(tpl.subtitulos, s.templates_dir)
                        props = capa_mod.propiedades(
                            capa_mod.paginas(bw), tpl.subtitulos, tpl.formato.ancho, tpl.formato.alto, fps_capa,
                            dur, (m_izq, m_der, margen_v), None)
                        t0 = time.perf_counter()
                        patron, n_fotos = capa_mod.renderizar(props, job, fuente_f)
                        capa = (patron, fps_capa)
                        tiempos[f"{tpl.subtitulos.motor}_s"] = round(time.perf_counter() - t0, 2)
                        items = []  # la capa ya trae los subtitulos: el ASS solo lleva el gancho y los rotulos
                    except (capa_remotion.RemotionNoDisponible, capa_hyperframes.HyperFramesNoDisponible) as e:
                        advertencias.append(f"No pude usar los subtitulos animados ({e}): usé los subtitulos de siempre.")
            if capa is None or gancho or rot or marco:  # sin capa animada: igual que siempre (el ASS lleva los subtitulos)
                ass_path = job / "subs.ass"
                ass_path.write_text(
                    subs.generar_ass(items, tpl.subtitulos, tpl.formato.ancho, tpl.formato.alto, receta.margen_v, gancho, rot,
                                   bool(receta.gancho and receta.gancho.escribir), marco),
                    encoding="utf-8",
                )
        fontsdir = None
        if tpl.subtitulos.carpeta_fuentes:
            fontsdir = str(s.templates_dir / tpl.subtitulos.carpeta_fuentes)

        # audio: volumen de la musica y de la voz mejorada
        t0 = time.perf_counter()
        mus_vol = g_mej = None
        if musica:
            objetivo = receta.mus_lufs if receta.mus_lufs is not None else tpl.audio.musica.lufs_defecto
            i_mus = _lufs(["-ss", str(receta.mus_off), "-t", f"{dur:.1f}", "-i", str(musica)])
            mus_vol = round(10 ** ((objetivo - i_mus) / 20), 3)
        if mejorada:
            i_mej = _lufs(["-i", str(mejorada)])
            g_mej = round(tpl.audio.objetivo_lufs - i_mej, 1)
        tiempos["medir_audio_s"] = round(time.perf_counter() - t0, 2)

        # pasada de audio: se mide y se corrige el objetivo de la voz hasta llegar al volumen de la plantilla
        t0 = time.perf_counter()
        entradas = graph.entradas_audio(bool(musica), bool(mejorada))
        wav_audio = job / "audio_final.wav"
        objetivo = tpl.audio.objetivo_lufs
        techo_pico = tpl.audio.pico_max_dbtp
        ducking = ""
        if musica and tpl.audio.ducking_db:  # la musica baja mientras se habla y vuelve en las pausas
            ducking = mezcla.filtro_ducking(mezcla.regiones_voz(words, pieces, pausas, subs.a_salida),
                                            tpl.audio.ducking_db)

        def pasada(voz_lufs: float) -> tuple[float, float]:
            sc = job / "audio.txt"
            sc.write_text(graph.construir_audio(pieces_audio, receta, tpl, dur, mus_vol, g_mej, entradas, voz_lufs,
                                                pausas, ducking), encoding="utf-8")
            cmd_a = graph.comando_audio(str(audio_src), str(musica) if musica else None,
                                        str(mejorada) if mejorada else None, str(sc), str(wav_audio))
            ra = subprocess.run(cmd_a, capture_output=True, text=True, timeout=1800)  # que el motor nunca se quede colgado
            if ra.returncode != 0 or not wav_audio.exists():
                raise RenderError("FFmpeg fallo en el audio: " + ra.stderr.strip()[-600:])
            return _medir(wav_audio)

        voz = receta.voz_I if receta.voz_I is not None else objetivo
        pruebas: list[tuple[float, float, float]] = []  # (voz_lufs, lufs medido, pico medido)
        for _ in range(AUDIO_INTENTOS):
            i_med, pico = pasada(voz)
            pruebas.append((voz, i_med, pico))
            if abs(objetivo - i_med) <= TOLERANCIA_LUFS:
                break
            voz = round(voz + (objetivo - i_med), 1)
        validas = [p for p in pruebas if p[2] <= techo_pico + TOLERANCIA_PICO_DB] or pruebas
        mejor = min(validas, key=lambda p: abs(objetivo - p[1]))
        if mejor is not pruebas[-1]:
            pasada(mejor[0])  # el ultimo intento no fue el mejor: se rehace con el mejor
        tiempos["audio_s"] = round(time.perf_counter() - t0, 2)
        tiempos["lufs_final"], tiempos["pico_dbtp"] = mejor[1], mejor[2]
        tiempos["intentos_audio"] = len(pruebas)

        # pasada de video, con el audio ya terminado
        sv = job / "video.txt"
        sv.write_text(graph.construir_video(pieces, receta, tpl, dur, luts,
                                            str(ass_path) if ass_path else None, fontsdir, pausas, capa is not None),
                      encoding="utf-8")
        nombre = re.sub(r"[^\w\- ]", "", receta.nombre or video.stem).strip() or "clip"
        out = job / f"{nombre}.mp4"
        t0 = time.perf_counter()
        pngs = []
        for g in graph.graficos_usados(receta, tpl):
            ruta = Path(g.archivo)
            if not ruta.is_file() or ruta.suffix.lower() != ".png":
                raise RenderError(f"No encontre el grafico {g.archivo} (tiene que ser un PNG del kit de la marca)")
            pngs.append(str(ruta))
        r = subprocess.run(graph.comando_video(str(video), str(wav_audio), str(sv), str(out), tpl, pngs, capa),
                           capture_output=True, text=True, timeout=1800)  # que el motor nunca se quede colgado
        tiempos["ffmpeg_video_s"] = round(time.perf_counter() - t0, 2)
        if r.returncode != 0 or not out.exists():
            raise RenderError("FFmpeg fallo: " + r.stderr.strip()[-600:])
        if tpl.audio.pico_real_max is not None:  # medicion final en el MP4 ya codificado; si no cumple, se corrige
            t0 = time.perf_counter()
            try:
                lufs_f, pico_f, n_corr, avisos = mezcla.asegurar_volumen_y_pico(out, wav_audio, tpl, job)
            except mezcla.MezclaError as e:
                raise RenderError(str(e)) from e
            tiempos["lufs_final"], tiempos["pico_dbtp"] = lufs_f, pico_f
            tiempos["correcciones_pico"] = n_corr
            tiempos["control_pico_s"] = round(time.perf_counter() - t0, 2)
            advertencias += avisos
        tiempos["total_s"] = round(time.perf_counter() - t_total, 2)
        log.info("render %s: %d piezas, %.1fs de clip, %.1fs en total", nombre, len(pieces), dur, tiempos["total_s"])
        pistas = _pistas(pieces, pausas, dur, items_subs, receta, s.templates_dir / tpl.audio.musica.carpeta, gancho)
        return Resultado(out, job, nombre, round(dur, 2), len(pieces), tiempos, advertencias, aplicada, pistas)
