"""0.3.42 · Revisa el tramo elegido para un clip contra la transcripcion (sin render, sin configuracion).

Lo usa el Editor despues de escribir la receta (paso c de la ronda) y antes de editar:
- el clip empieza al inicio de una frase y termina al final de una (nunca a mitad);
- ningun corte parte una palabra;
- si el video tiene llamado («Comenta [PALABRA]», o el que diga el guion o el MD), el clip lo trae completo;
- si el video no tiene llamado, lo dice para que el Editor lo ponga en el reporte.
Los tiempos de la receta y de la transcripcion son segundos del video original.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

PAUSA_FRASE_S = 0.7      # un silencio asi de largo tambien cierra una frase (la transcripcion no siempre pone punto)
PAUSA_INICIO_S = 0.5     # tras un respiro asi, lo que sigue es un arranque limpio (incluye volver a empezar una frase)
HOLGURA_S = 0.05         # una palabra cuenta dentro del tramo aunque lo pase por esto
FIN_FRASE = (".", "?", "!", "…", "»", '"')
MULETILLAS = {"entonces", "bueno", "ok", "okay", "eh", "pues", "este", "mira"}
LLAMADO_DEFECTO = ("comenta", "comentame", "comentalo", "escribeme", "escribe")


def _norm(w: str) -> str:
    w = unicodedata.normalize("NFKD", str(w).lower())
    return re.sub(r"[^\w]", "", "".join(c for c in w if not unicodedata.combining(c)))


def _palabras(transcripcion: Path | dict) -> list[dict]:
    d = transcripcion if isinstance(transcripcion, dict) else json.loads(Path(transcripcion).read_text(encoding="utf-8"))
    ws = [w for w in d.get("words", []) if str(w.get("word", "")).strip() and w.get("end", 0) > w.get("start", 0) - 1e-9]
    return sorted(ws, key=lambda w: w["start"])


def fines_de_frase(ws: list[dict]) -> list[bool]:
    """fin[i] = la palabra i cierra una frase (punto, pregunta, exclamacion, pausa larga o ultima palabra)."""
    fin = []
    for i, w in enumerate(ws):
        txt = str(w["word"]).strip()
        ultima = i == len(ws) - 1
        pausa = not ultima and ws[i + 1]["start"] - w["end"] >= PAUSA_FRASE_S
        fin.append(ultima or pausa or txt.endswith(FIN_FRASE))
    return fin


def inicios_de_frase(ws: list[dict], fin: list[bool]) -> list[bool]:
    """ini[i] = la palabra i abre una frase. Tambien la que sigue a una muletilla de arranque («Entonces, ...»)."""
    ini = []
    for i in range(len(ws)):
        abre = i == 0 or fin[i - 1] or ws[i]["start"] - ws[i - 1]["end"] >= PAUSA_INICIO_S
        if not abre and i >= 1 and _norm(ws[i - 1]["word"]) in MULETILLAS and (i == 1 or fin[i - 2]):
            abre = True
        ini.append(abre)
    return ini


def _frase(ws: list[dict], fin: list[bool], i: int, hacia_atras: bool) -> str:
    """Texto de la frase que contiene la palabra i (para los mensajes)."""
    a = i
    while a > 0 and not fin[a - 1]:
        a -= 1
    b = i
    while b < len(ws) - 1 and not fin[b]:
        b += 1
    texto = " ".join(str(w["word"]).strip() for w in ws[a:b + 1])
    return texto if len(texto) <= 90 else (("…" + texto[-88:]) if hacia_atras else (texto[:88] + "…"))


def buscar_llamado(ws: list[dict], fin: list[bool], llamado: str | None = None) -> dict | None:
    """El llamado del video: la frase que empieza con el texto pedido (o «Comenta …»), con sus tiempos."""
    claves = [_norm(x) for x in (llamado or "").split() if _norm(x)]
    norm = [_norm(w["word"]) for w in ws]
    for i in range(len(ws)):
        if claves:
            # la primera palabra («Comenta») abre el llamado y las demas («prompt») estan en la misma frase,
            # aunque haya palabras en medio («Comenta la palabra prompt»)
            if norm[i] != claves[0]:
                continue
            fin_frase = i
            while fin_frase < len(ws) - 1 and not fin[fin_frase]:
                fin_frase += 1
            resto = norm[i + 1:fin_frase + 1]
            if not all(c in resto for c in claves[1:]):
                continue
        elif norm[i] not in LLAMADO_DEFECTO or i == len(ws) - 1:
            continue
        b = i
        while b < len(ws) - 1 and not fin[b]:
            b += 1
        if b == i and i < len(ws) - 1:
            b = i + 1  # «Comenta» seguido de la palabra, aunque haya pausa
        texto = " ".join(str(w["word"]).strip() for w in ws[i:b + 1])
        return {"texto": texto, "desde": ws[i]["start"], "hasta": ws[b]["end"]}
    return None


def revisar(tramos: list[tuple[float, float]], ws: list[dict], llamado: str | None = None) -> dict:
    errores: list[str] = []
    avisos: list[str] = []
    if not ws:
        return {"errores": ["La transcripcion no tiene palabras: no puedo revisar el tramo."], "avisos": [], "llamado": None}
    fin = fines_de_frase(ws)
    ini = inicios_de_frase(ws, fin)
    tramos = sorted((float(a), float(b)) for a, b in tramos)
    dentro = [i for i, w in enumerate(ws)
              if any(w["start"] >= a - HOLGURA_S and w["end"] <= b + HOLGURA_S for a, b in tramos)]
    for a, b in tramos:
        for corte in (a, b):
            for w in ws:
                if w["start"] + HOLGURA_S < corte < w["end"] - HOLGURA_S:
                    errores.append(f"El corte en {corte:g} s parte la palabra «{str(w['word']).strip()}» "
                                   f"({w['start']:g}-{w['end']:g} s).")
    if not dentro:
        errores.append("Ningun tramo de la receta tiene voz.")
        return {"errores": errores, "avisos": avisos, "llamado": None}
    p, u = dentro[0], dentro[-1]
    if not ini[p]:
        errores.append(f"El clip empieza a mitad de frase, en «{str(ws[p]['word']).strip()}» ({ws[p]['start']:g} s). "
                       f"Frase completa: «{_frase(ws, fin, p, True)}».")
    if not fin[u]:
        errores.append(f"El clip termina a mitad de frase, en «{str(ws[u]['word']).strip()}» ({ws[u]['end']:g} s). "
                       f"Frase completa: «{_frase(ws, fin, u, False)}».")
    if len(tramos) > 1:
        avisos.append(f"El clip une {len(tramos)} tramos: revisa en los avisos de editar que no haya saltos de imagen "
                      "en las uniones.")
    ll = buscar_llamado(ws, fin, llamado)
    info = None
    if ll is None:
        quien = f"«{llamado}»" if llamado else "«Comenta [PALABRA]»"
        avisos.append(f"El video no tiene llamado ({quien}): dilo en el reporte.")
    else:
        incluido = any(ll["desde"] >= a - HOLGURA_S and ll["hasta"] <= b + HOLGURA_S for a, b in tramos)
        info = {**ll, "incluido": incluido}
        if not incluido:
            errores.append(f"El llamado «{ll['texto']}» esta en el video ({ll['desde']:g}-{ll['hasta']:g} s) y el clip "
                           "no lo trae completo: agregalo al final del clip.")
    return {"errores": errores, "avisos": avisos, "llamado": info}


def revisar_receta(receta: Path | dict, transcripcion: Path | dict, llamado: str | None = None) -> dict:
    d = receta if isinstance(receta, dict) else json.loads(Path(receta).read_text(encoding="utf-8"))
    recetas = {"receta": d} if ("keep" in d or "piezas" in d) else {k: v for k, v in d.items() if isinstance(v, dict)}
    ws = _palabras(transcripcion)
    clips = {}
    for clave, r in recetas.items():
        tramos = r.get("keep") or r.get("piezas") or []
        clips[clave] = revisar([tuple(t) for t in tramos], ws, llamado)
    return {"ok": all(not c["errores"] for c in clips.values()), "clips": clips}
