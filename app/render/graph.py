"""Arma los filtros de FFmpeg de un clip. Portado de valor.py.

Dos pasadas: (1) audio solo, rapida, que se mide y se corrige hasta llegar al volumen de la plantilla;
(2) video, que recibe ese audio ya terminado. Los valores de estilo salen de la plantilla y los de
cada clip, de la receta; aqui solo esta la estructura del filtro.
"""
from app.render.receta import Receta
from app.templates.schema import Template

# Limitador previo a loudnorm para voces limpias con picos sueltos (receta: limitar_voz).
LIMITADOR_VOZ = "alimiter=limit=0.5:attack=2:release=50:level=false,"
RATE = 48000
MARGEN_PICO_DB = 0.2  # el pico real (entre muestras) sale ~0,1 dB sobre el techo de muestras del limitador


def _esc(valor: str) -> str:
    """Escapa una ruta para usarla dentro de un valor de filtro."""
    return valor.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _fps_float(fps: str | float) -> float:
    if isinstance(fps, str) and "/" in fps:
        a, b = fps.split("/", 1)
        return float(a) / float(b)
    return float(fps)


def entradas_audio(hay_musica: bool, hay_mejorada: bool) -> dict[str, int]:
    """Posicion de cada -i en la pasada de audio (0 = el video bruto, que aporta su audio)."""
    idx: dict[str, int] = {}
    n = 1
    if hay_musica:
        idx["musica"] = n
        n += 1
    if hay_mejorada:
        idx["mejorada"] = n
    return idx


def construir_audio(pieces, receta: Receta, tpl: Template, dur: float, mus_vol: float | None,
                    ganancia_mejorada_db: float | None, entradas: dict[str, int], voz_lufs: float,
                    pausas: dict[int, float] | None = None, ducking: str = "") -> str:
    """`pausas`: {indice de pieza: segundos de silencio que se agregan tras esa pieza}.
    `ducking`: filtro de volumen (mezcla.filtro_ducking) que baja la musica mientras se habla."""
    pausas = pausas or {}
    L: list[str] = []
    cortes = tpl.cortes
    for i, (s, e) in enumerate(pieces):
        d = e - s
        fi, fo = min(cortes.fade_in_pieza_s, d / 4), min(cortes.fade_out_pieza_s, d / 4)
        pad = f",apad=pad_dur={pausas[i]:.3f}" if i in pausas else ""
        L.append(
            f"[0:a]atrim=start={s}:end={e},asetpts=PTS-STARTPTS,afade=t=in:d={fi:.3f},"
            f"afade=t=out:st={d - fo:.3f}:d={fo:.3f}{pad}[a{i}];"
        )
    n_p = len(pieces)
    L.append("".join(f"[a{i}]" for i in range(n_p)) + f"concat=n={n_p}:v=0:a=1[ac];")

    a = tpl.audio
    # level=false: con el valor por defecto de FFmpeg el limitador vuelve a subir la mezcla a 0 dBFS y no limita.
    # El techo es el menor entre el limitador de la plantilla y su pico maximo en dBTP.
    techo = min(a.limitador_mezcla, 10 ** ((a.pico_max_dbtp - MARGEN_PICO_DB) / 20))
    limitador = f"alimiter=limit={techo:.4f}:level=false"
    lim = LIMITADOR_VOZ if receta.limitar_voz else ""
    norm = f"loudnorm=I={voz_lufs}:TP={a.pico_max_dbtp}:LRA={a.rango_lra}"
    if "mejorada" in entradas:
        m = entradas["mejorada"]
        L.append(
            f"[ac]anullsink;[{m}:a]atrim=duration={dur},asetpts=PTS-STARTPTS,aresample={RATE},"
            f"volume={ganancia_mejorada_db}dB,{lim}{norm},aresample={RATE}[voz];"
        )
    else:
        L.append(f"[ac]{lim}{norm},aresample={RATE}[voz];")
    if "musica" in entradas:
        mu = entradas["musica"]
        fi, fo = a.musica.fade_in_s, a.musica.fade_out_s
        L.append(
            f"[{mu}:a]atrim=start={receta.mus_off}:duration={dur + 1},asetpts=PTS-STARTPTS,aresample={RATE},"
            f"volume={mus_vol},afade=t=in:d={fi},afade=t=out:st={max(0, dur - fo):.2f}:d={fo}{ducking}[mus];"
        )
        L.append(f"[voz][mus]amix=inputs=2:duration=first:normalize=0,{limitador}[a]")
    else:
        L.append(f"[voz]{limitador}[a]")
    return "\n".join(L)


FILTRO_TIPO = {  # 0.3.41 · filtros de color por tramo (todos aceptan enable=)
    "bn": "hue=s=0",
    "calido": "colorbalance=rs=0.06:gs=0.02:bs=-0.06",
    "frio": "colorbalance=rs=-0.05:gs=0.0:bs=0.06",
}


def filtros_tramo(receta: Receta, tpl: Template) -> str:
    """Cadena de filtros de color con enable entre tiempos del clip. Vacio si la plantilla no los permite."""
    if not (tpl.filtros and tpl.filtros.activo and receta.filtros):
        return ""
    return "".join(f"{FILTRO_TIPO[x.tipo]}:enable='between(t,{x.desde:.3f},{x.hasta:.3f})'," for x in receta.filtros)


def graficos_usados(receta: Receta, tpl: Template) -> list:
    if not (tpl.graficos and tpl.graficos.activo):
        return []
    return list(receta.graficos[: tpl.graficos.max_por_clip])


def _fr(x: float) -> str:
    return f"{x:.6f}".rstrip("0").rstrip(".") or "0"


def zona_filtros(r, W: int, H: int, cx: float, src: str, dst: str, pref: str = "r") -> str:
    """0.3.46 · Cadena que parte de la etiqueta `[src]` y deja SOLO la zona `r` (RegionReceta) del bruto en un cuadro W x H,
    terminada en `[dst]`. `pref` da nombres propios a las etiquetas internas (varias zonas en un mismo grafo).
    - llenar: recorta la zona y, de ella, la franja del cuadro (a lo ancho, centrada en `cx`; si la zona es mas
      angosta que el cuadro, a lo alto).
    - centrar: la zona a lo ancho del cuadro, sobre una copia borrosa de si misma que llena el resto."""
    corte = (f"crop=iw*{_fr(r.x1 - r.x0)}:ih*{_fr(r.y1 - r.y0)}:iw*{_fr(r.x0)}:ih*{_fr(r.y0)}")
    if r.ajuste == "centrar":
        return (f"[{src}]{corte},split=2[{pref}a][{pref}b];"
                f"[{pref}a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:6[{pref}fondo];"
                f"[{pref}b]scale={W}:-2:flags=lanczos[{pref}frente];"
                f"[{pref}fondo][{pref}frente]overlay=(W-w)/2:(H-h)/2[{dst}];")
    R = f"({W}/{H})"
    # `ow`/`oh` son el ancho y el alto de la salida del crop: la franja nunca se sale de la zona
    llenar = (f"crop=min(iw\\,ih*{R}):min(ih\\,iw/{R}):max(0\\,min(iw-ow\\,iw*{cx}-ow/2)):(ih-oh)/2,"
              f"scale={W}:{H}:flags=lanczos")
    return f"[{src}]{corte},{llenar}[{dst}];"


def region_filtros(receta: Receta, f, cx: float, src: str = "vc") -> tuple[str, str]:
    """0.3.46 · (cadena de filtros, etiqueta) que dejan SOLO la zona elegida (`receta.region`) en el formato final.
    Termina en `[vr]`. La zona ya sale del tamano del formato (llenar: sin un segundo `scale` despues)."""
    r = receta.region
    if r.ajuste == "centrar":
        return zona_filtros(r, f.ancho, f.alto, cx, src, "vr"), "vr"
    R = f"({f.ancho}/{f.alto})"
    corte = (f"crop=iw*{_fr(r.x1 - r.x0)}:ih*{_fr(r.y1 - r.y0)}:iw*{_fr(r.x0)}:ih*{_fr(r.y0)}")
    llenar = (f"crop=min(iw\\,ih*{R}):min(ih\\,iw/{R}):max(0\\,min(iw-ow\\,iw*{cx}-ow/2)):(ih-oh)/2")
    return f"[{src}]{corte},{llenar}[vr];", "vr"


def region_para_analisis(receta: Receta, f, cx: float) -> str:
    """El mismo recorte que `region_filtros`, como cadena simple (para medir solo lo que se ve)."""
    r = receta.region
    corte = f"crop=iw*{_fr(r.x1 - r.x0)}:ih*{_fr(r.y1 - r.y0)}:iw*{_fr(r.x0)}:ih*{_fr(r.y0)},"
    if r.ajuste == "centrar":
        return corte
    R = f"({f.ancho}/{f.alto})"
    return (corte + f"crop=min(iw\\,ih*{R}):min(ih\\,iw/{R}):max(0\\,min(iw-ow\\,iw*{cx}-ow/2)):(ih-oh)/2,")


def _suave(a: float, b: float, e: float) -> str:
    """Expresion de FFmpeg (0 a 1): sube suave entre `a` y `a+e`, se queda en 1 y baja suave entre `b-e` y `b`."""
    p = f"min(clip((t-{_fr(a)})/{_fr(e)},0,1),clip(({_fr(b)}-t)/{_fr(e)},0,1))"
    return f"({p}*{p}*(3-2*{p}))"


def zoom_filtros(receta: Receta, f) -> str:
    """0.3.46 · Zoom de camara por tramo: la imagen ya en el formato final se acerca (suave), se queda y vuelve.
    Vacio si la receta no trae zooms. Los subtitulos y los graficos se dibujan despues: no se acercan."""
    if not receta.zooms:
        return ""
    zs = sorted(receta.zooms, key=lambda z: z.desde)
    ps = [_suave(z.desde, z.hasta, min(z.entrada_s, (z.hasta - z.desde) / 2)) for z in zs]
    zoom = "1+" + "+".join(f"{_fr(z.escala - 1)}*{p}" for z, p in zip(zs, ps))
    fx = "0.5+" + "+".join(f"{_fr(z.foco_x - 0.5)}*{p}" for z, p in zip(zs, ps))
    fy = "0.5+" + "+".join(f"{_fr(z.foco_y - 0.5)}*{p}" for z, p in zip(zs, ps))
    W, H = f.ancho, f.alto
    return (f"scale=w='trunc({W}*({zoom})/2)*2':h=-2:eval=frame:flags=bicubic,"
            f"crop={W}:{H}:x='(iw-{W})*({fx})':y='(ih-{H})*({fy})',")


def _par(x: float) -> int:
    return max(2, int(round(x / 2)) * 2)


def tamanos_partida(receta: Receta, f) -> list[tuple[int, int]]:
    """(ancho, alto) de cada uno de los dos paneles de la pantalla partida; suman el cuadro entero."""
    p = receta.partida
    if p.direccion == "vertical":
        h1 = _par(f.alto * p.proporcion)
        return [(f.ancho, h1), (f.ancho, f.alto - h1)]
    w1 = _par(f.ancho * p.proporcion)
    return [(w1, f.alto), (f.ancho - w1, f.alto)]


def partida_filtros(receta: Receta, f, dur: float, base: str, salida: str, fuentes: tuple[str, str]) -> list[str]:
    """0.3.46 · Lineas del grafo que arman la pantalla partida con las fuentes `fuentes` (dos copias del bruto ya unido)
    y la ponen sobre `[base]` en su tramo, dejando el resultado en `[salida]`."""
    p = receta.partida
    tam = tamanos_partida(receta, f)
    L = []
    for k, ((w, h), pan, fu) in enumerate(zip(tam, p.paneles, fuentes)):
        L.append(zona_filtros(pan.region, w, h, pan.cx, fu, f"pp{k}", f"p{k}"))
    apilar = "vstack" if p.direccion == "vertical" else "hstack"
    sep = ""
    if p.separador:
        g = 6
        pos = f"x=0:y={tam[0][1] - g // 2}:w={f.ancho}:h={g}" if p.direccion == "vertical" else f"x={tam[0][0] - g // 2}:y=0:w={g}:h={f.alto}"
        sep = f",drawbox={pos}:color=black:t=fill"
    L.append(f"[pp0][pp1]{apilar}=inputs=2{sep},format=yuv420p[ps];")
    fin = min(p.hasta if p.hasta is not None else dur, dur)
    L.append(f"[{base}][ps]overlay=0:0:eof_action=pass:enable='between(t,{p.desde:.3f},{fin:.3f})'[{salida}];")
    return L


def ampliacion(receta: Receta, f, ancho_bruto: int, alto_bruto: int) -> float:
    """0.3.46 · Cuantas veces se agranda la imagen del bruto al llegar al formato final (1 = nada; 2 = el doble)."""
    r = receta.region
    if r is None:
        return max(1.0, f.alto / alto_bruto if alto_bruto else 1.0)
    zw, zh = ancho_bruto * (r.x1 - r.x0), alto_bruto * (r.y1 - r.y0)
    if r.ajuste == "centrar":
        return f.ancho / zw if zw else 1.0
    cw = min(zw, zh * f.ancho / f.alto)   # ancho de la franja que se usa
    return f.ancho / cw if cw else 1.0


def ampliacion_zona(r, W: int, H: int, ancho_bruto: int, alto_bruto: int) -> float:
    """0.3.46 · Lo mismo que `ampliacion`, para una zona `r` que va a un cuadro de W x H (un panel de la pantalla partida)."""
    zw, zh = ancho_bruto * (r.x1 - r.x0), alto_bruto * (r.y1 - r.y0)
    if r.ajuste == "centrar":
        return W / zw if zw else 1.0
    cw = min(zw, zh * W / H)
    return W / cw if cw else 1.0


def construir_video(pieces, receta: Receta, tpl: Template, dur: float, luts: list[str],
                    ass: str | None, fontsdir: str | None, pausas: dict[int, float] | None = None,
                    capa: bool = False) -> str:
    """`pausas`: {indice de pieza: segundos}; en el video, el ultimo cuadro de esa pieza se mantiene.
    0.3.41: filtros de color por tramo y graficos PNG (entradas 2, 3...: ver comando_video)."""
    pausas = pausas or {}
    L: list[str] = []
    F = _fps_float(receta.fps) if receta.fps else None
    for i, (s, e) in enumerate(pieces):
        d = e - s
        pad = f",tpad=stop_mode=clone:stop_duration={pausas[i]:.3f}" if i in pausas else ""
        if F:  # cuadros enteros del bruto por pieza: sin cuadro repetido en cada corte (29,97)
            t0 = sum(b - a + pausas.get(k, 0) for k, (a, b) in enumerate(pieces[:i]))
            fa = round(s * F)
            n = round((t0 + d) * F) - round(t0 * F)
            L.append(f"[0:v]trim=start_frame={fa}:end_frame={fa + n},setpts=PTS-STARTPTS{pad}[v{i}];")
        else:
            L.append(f"[0:v]trim=start={s}:end={e},setpts=PTS-STARTPTS{pad}[v{i}];")
    n_p = len(pieces)
    L.append("".join(f"[v{i}]" for i in range(n_p)) + f"concat=n={n_p}:v=1:a=0[vc];")
    origen = "vc"
    if receta.partida is not None:  # 0.3.46: el bruto unido se copia: una para la imagen de siempre y una por panel
        L.append("[vc]split=3[vcb][vcp0][vcp1];")
        origen = "vcb"

    f = tpl.formato
    cx = 0.5 if f.recorte == "centro" else receta.cx
    ratio = f"{f.ancho}/{f.alto}"
    crop = f"crop=ih*{ratio}:ih:max(0\\,min(iw-ih*{ratio}\\,iw*{cx}-ih*{ratio}/2)):0"
    entrada, recorte_txt = origen, f"{crop},"
    if receta.region is not None:  # 0.3.46: la zona elegida ya sale en el formato final: no hay otro recorte
        etapa, entrada = region_filtros(receta, f, cx, origen)
        L.append(etapa)
        recorte_txt = ""
    lut_cadena = luts if receta.slog else luts[-1:]
    lut = "".join(f"lut3d=file='{_esc(p)}'," for p in lut_cadena)
    sub = ""
    if ass:
        fd = f":fontsdir='{_esc(fontsdir)}'" if fontsdir else ""
        sub = f"subtitles='{_esc(ass)}'{fd},"
    fps_out = receta.fps if receta.fps else f.fps
    graficos = graficos_usados(receta, tpl)
    # 0.3.43 · `capa`: subtitulos animados (secuencia de PNG transparentes), la ultima entrada de FFmpeg; va encima de todo
    cierre = f"fps={fps_out},format={tpl.salida.formato_pixel}[v]"
    if capa:
        cierre = (f"format=yuv420p[gs];[gs][{2 + len(graficos)}:v]overlay=0:0:format=auto:eof_action=pass,"
                  f"fps={fps_out},format={tpl.salida.formato_pixel}[v]")
    zoom = zoom_filtros(receta, f)  # 0.3.46
    if not graficos and receta.partida is None:
        L.append(
            f"[{entrada}]trim=duration={dur:.3f},{recorte_txt}scale={f.ancho}:{f.alto}:flags=lanczos,{lut}{filtros_tramo(receta, tpl)}"
            f"{zoom}{sub}{cierre}"
        )
        return "\n".join(L)
    # Con graficos o pantalla partida: base -> (pantalla partida en su tramo) -> cada PNG encima en su tramo (con fundido)
    # -> subtitulos encima de todo
    base = "gb" if receta.partida is not None else "g0"
    L.append(f"[{entrada}]trim=duration={dur:.3f},{recorte_txt}scale={f.ancho}:{f.alto}:flags=lanczos,{lut}{filtros_tramo(receta, tpl)}"
             f"{zoom}format=yuv420p[{base}];")
    if receta.partida is not None:
        L += partida_filtros(receta, f, dur, "gb", "g0", ("vcp0", "vcp1"))
    ancho_max = tpl.graficos.ancho_max if graficos else 0.0
    for i, g in enumerate(graficos):
        w = max(2, int(round(f.ancho * min(g.ancho, ancho_max) / 2)) * 2)
        fi = max(0.0, g.desde)
        fo = max(fi, g.hasta - 0.25)
        L.append(f"[{i + 2}:v]format=rgba,scale={w}:-1,fade=t=in:st={fi:.3f}:d=0.25:alpha=1,"
                 f"fade=t=out:st={fo:.3f}:d=0.25:alpha=1[p{i}];")
        L.append(f"[g{i}][p{i}]overlay=x=W*{g.x:.4f}-w/2:y=H*{g.y:.4f}-h/2:shortest=1:"
                 f"enable='between(t,{g.desde:.3f},{g.hasta:.3f})'[g{i + 1}];")
    L.append(f"[g{len(graficos)}]{sub}{cierre}")
    return "\n".join(L)


def comando_audio(src: str, musica: str | None, mejorada: str | None, script: str, salida_wav: str) -> list[str]:
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src]
    if musica:
        cmd += ["-i", musica]
    if mejorada:
        cmd += ["-i", mejorada]
    return cmd + ["-filter_complex_script", script, "-map", "[a]", "-c:a", "pcm_f32le", "-ar", str(RATE), salida_wav]


def comando_video(src: str, audio_wav: str, script: str, salida: str, tpl: Template,
                  graficos: list[str] | None = None, capa: tuple[str, float] | None = None) -> list[str]:
    """0.3.41 · `graficos`: rutas PNG en el mismo orden que la receta (entradas 2, 3...), en bucle.
    0.3.43 · `capa`: (patron de la secuencia de PNG de los subtitulos animados, fps); es la ultima entrada."""
    s = tpl.salida
    extra: list[str] = []
    for g in graficos or []:
        extra += ["-loop", "1", "-i", g]
    if capa:
        extra += ["-framerate", f"{capa[1]:g}", "-i", capa[0]]
    return [
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src, "-i", audio_wav, *extra,
        "-filter_complex_script", script, "-map", "[v]", "-map", "1:a",
        "-c:v", s.codec_video, "-preset", s.preset, "-crf", str(s.crf),
        "-c:a", s.codec_audio, "-b:a", s.bitrate_audio, "-movflags", "+faststart", "-shortest", salida,
    ]
