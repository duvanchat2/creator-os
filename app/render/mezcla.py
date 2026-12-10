"""Música con ducking y control final de volumen y pico real (M3).

Adaptado de las ideas de mix_music.py del repositorio ai-video-editor
(https://github.com/duvanchat2/ai-video-editor). Copyright (c) 2026 Liam Johnston. Licencia MIT:
  Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
  associated documentation files (the "Software"), to deal in the Software without restriction,
  including without limitation the rights to use, copy, modify, merge, publish, distribute,
  sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
  furnished to do so, subject to the following conditions: The above copyright notice and this
  permission notice shall be included in all copies or substantial portions of the Software.
  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED.

Qué cambia respecto al original: en vez de un compresor con la voz como llave, la música baja con una
envolvente hecha con los tiempos de las palabras (ya los tenemos): baja exactamente `ducking_db` mientras
se habla y vuelve en las pausas, sin bombear entre palabras. La auditoría (volumen integrado y pico real)
se hace sobre el MP4 ya codificado y, si no cumple, se corrige el audio y se vuelve a medir.
"""
import re
import shutil
import subprocess
from pathlib import Path

ATAQUE_S = 0.15        # la música empieza a bajar este tiempo antes de la primera palabra
SUELTA_S = 0.40        # y vuelve en este tiempo tras la última
UNIR_S = 0.60          # pausas más cortas que esto no hacen volver la música (no bombea entre palabras)
INTENTOS = 4
TOLERANCIA_LUFS = 0.5
MARGEN_PICO_DB = 0.3   # el limitador apunta este margen bajo el techo de pico real
SOBREMUESTREO = 4      # el pico real se controla limitando a 4x la frecuencia (como un medidor de dBTP)


class MezclaError(Exception):
    pass


def regiones_voz(words, pieces, pausas, a_salida) -> list[tuple[float, float]]:
    """Tramos del clip (tiempo de salida) en los que se habla, ya unidos."""
    reg: list[list[float]] = []
    for _, s, e in sorted(words, key=lambda w: w[1]):
        if not any(p - 0.05 <= s < q for p, q in pieces):
            continue
        a, b = a_salida(s, pieces, pausas), a_salida(min(e, max(q for _, q in pieces)), pieces, pausas)
        if b <= a:
            continue
        if reg and a - reg[-1][1] < UNIR_S:
            reg[-1][1] = max(reg[-1][1], b)
        else:
            reg.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in reg]


def filtro_ducking(regiones: list[tuple[float, float]], ducking_db: float) -> str:
    """`,volume=...` para la cadena de la música, o "" si no hay nada que bajar.

    m(t) va de 0 (pausa) a 1 (voz) con rampas; las regiones están separadas más que las rampas,
    así que la suma no pasa de 1. Ganancia = 10^(-ducking_db * m / 20)."""
    if not regiones or ducking_db <= 0:
        return ""
    partes = [f"clip(min((t-{a - ATAQUE_S:.3f})/{ATAQUE_S},({b + SUELTA_S:.3f}-t)/{SUELTA_S}),0,1)"
              for a, b in regiones]
    m = "+".join(partes)
    return f",volume='pow(10,-{ducking_db:g}*min(1,{m})/20)':eval=frame"


def medir(archivo: Path) -> tuple[float, float]:
    """(volumen integrado en LUFS, pico real en dBTP) del audio de un archivo."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(archivo), "-vn",
                        "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, timeout=1800)
    resumen = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+|-?inf)\s+LUFS", resumen)
    p = re.search(r"Peak:\s+(-?[\d.]+|-?inf)\s+dBFS", resumen)
    if not i or not p:
        raise MezclaError("No se pudo medir el volumen final: " + r.stderr.strip()[-300:])

    def num(x):
        return -120.0 if "inf" in x.group(1) else float(x.group(1))

    return num(i), num(p)


def _corregir(wav: Path, mp4: Path, job: Path, ganancia_db: float, techo_db: float, tpl) -> None:
    """Aplica la ganancia, limita el pico real (sobremuestreado) y vuelve a poner el audio en el MP4."""
    fijo = job / "audio_pico.wav"
    lim = max(0.0625, 10 ** (techo_db / 20))
    af = (f"volume={ganancia_db:.2f}dB,aresample={48000 * SOBREMUESTREO},"
          f"alimiter=limit={lim:.4f}:attack=1:release=60:level=false,aresample=48000")
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(wav), "-af", af,
                        "-c:a", "pcm_f32le", str(fijo)], capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        raise MezclaError("FFmpeg fallo al corregir el pico: " + r.stderr.strip()[-300:])
    tmp = mp4.with_name(mp4.stem + ".pico.mp4")
    s = tpl.salida
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(mp4), "-i", str(fijo),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", s.codec_audio, "-b:a", s.bitrate_audio,
                        "-movflags", "+faststart", "-shortest", str(tmp)], capture_output=True, text=True, timeout=1800)
    fijo.unlink(missing_ok=True)
    if r.returncode != 0 or not tmp.exists():
        raise MezclaError("FFmpeg fallo al rehacer el audio: " + r.stderr.strip()[-300:])
    shutil.move(str(tmp), mp4)


def asegurar_volumen_y_pico(mp4: Path, wav: Path, tpl, job: Path) -> tuple[float, float, int, list[str]]:
    """Mide el MP4 final; si el pico real no queda bajo `pico_real_max` o el volumen se aleja del objetivo,
    corrige el audio y vuelve a medir. Devuelve (LUFS, dBTP, correcciones, avisos)."""
    a = tpl.audio
    objetivo, maximo = a.objetivo_lufs, a.pico_real_max
    lufs, pico = medir(mp4)
    ganancia, techo, n = 0.0, maximo - MARGEN_PICO_DB, 0
    while (pico >= maximo or abs(lufs - objetivo) > TOLERANCIA_LUFS) and n < INTENTOS:
        ganancia += objetivo - lufs
        if pico >= maximo and n:
            techo -= pico - maximo + MARGEN_PICO_DB
        _corregir(wav, mp4, job, ganancia, techo, tpl)
        lufs, pico = medir(mp4)
        n += 1
    avisos = []
    if pico >= maximo:
        avisos.append(f"el pico real quedó en {pico:g} dBTP (máximo {maximo:g}): revisa el audio antes de publicar.")
    if abs(lufs - objetivo) > 1.0:
        avisos.append(f"el volumen quedó en {lufs:g} LUFS (objetivo {objetivo:g}).")
    return lufs, pico, n, avisos
