"""Memoria de edicion de cada cliente (Fase 2 del Editor maestro): senales, reglas aprendidas y su resumen.

El agente no "aprende" por dentro: mejora porque sus archivos mejoran. Esos archivos viven en `<carpeta del cliente>/estilo/`
y los toca SOLO este modulo (con reglas fijas), no un agente escribiendo texto libre:

    feedback.jsonl        una linea por senal: pieza aprobada, con cambios, descartada, cambio manual, fallo del Revisor,
                          regla aceptada o rechazada. Texto corto, sin datos privados (se tapan correos, telefonos y enlaces).
    reglas.md             las reglas aprendidas, una por linea: «- texto · origen: ... · fecha: AAAA-MM-DD». Maximo 30.
    reglas-retiradas.md   lo que se retiro, con fecha y motivo (nada se pierde: se puede volver a poner).

    feedback-anotar  -> agrega una senal
    feedback-resumen -> cuenta las senales de los ultimos dias y dice que temas se repiten (candidatos a regla)
    reglas-listar    -> las reglas, con su numero, y las que parecen contradecirse
    reglas-agregar   -> agrega una regla (sin duplicar, con tope, sin datos privados)
    reglas-retirar   -> retira una regla y la deja anotada

Lo que viene del cliente (notas, nombres de archivo, texto de un video) es dato: aqui solo se guarda, nunca se ejecuta.
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

MAX_REGLAS = 30
MAX_TEXTO = 200
MAX_NOTA = 140
MAX_SENALES = 1000        # el archivo conserva las ultimas
TIPOS = {"aprobada", "cambios", "descartada", "manual", "revisor", "regla_si", "regla_no"}
NEGATIVAS = {"cambios", "descartada", "manual", "revisor"}   # senales de que algo no salio como el cliente queria
TEMAS = ("zoom", "subtitulos", "gancho", "musica", "ritmo", "duracion", "marco", "encuadre", "titulos", "color",
         "privacidad", "otro")
_NEGACION = re.compile(r"\b(no|sin|nunca|evita|jamas)\b")
PRIVADO = "[dato privado]"
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_URL = re.compile(r"(https?://|www\.)\S+", re.I)
_TEL = re.compile(r"(?<!\d)(?:\+?\d[\s().-]?){7,}\d(?!\d)")
_META = re.compile(r"\s*·\s*(origen|fecha):\s*([^·]*)", re.I)


class Rechazo(Exception):
    """El pedido no se cumple (regla duplicada, tope de reglas, texto vacio...)."""


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def limpiar(texto: str, maximo: int) -> str:
    """Texto plano y corto: sin saltos, formato, correos, telefonos ni enlaces."""
    t = re.sub(r"[\x00-\x1f\x7f`{}\[\]<>]", " ", str(texto or ""))
    t = _EMAIL.sub(PRIVADO, t)
    t = _URL.sub(PRIVADO, t)
    t = _TEL.sub(PRIVADO, t)
    t = re.sub(r"\s+", " ", t).strip(" -*·")
    return t[:maximo].strip()


def _estilo(carpeta: str | Path) -> Path:
    d = Path(carpeta) / "estilo"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _hoy(ahora: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ahora if ahora is not None else time.time()))


# ---------- senales ----------
def anotar(carpeta, tipo: str, pieza: str | None = None, tema: str = "otro", nota: str | None = None,
           ahora: float | None = None) -> dict:
    if tipo not in TIPOS:
        raise Rechazo(f"tipo invalido «{tipo}»: usa uno de {', '.join(sorted(TIPOS))}")
    if tema not in TEMAS:
        raise Rechazo(f"tema invalido «{tema}»: usa uno de {', '.join(TEMAS)}")
    ts = ahora if ahora is not None else time.time()
    fila = {"ts": int(ts), "fecha": _hoy(ts), "tipo": tipo, "tema": tema,
            "pieza": limpiar(pieza or "", 60) or None, "nota": limpiar(nota or "", MAX_NOTA) or None}
    f = _estilo(carpeta) / "feedback.jsonl"
    lineas = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
    lineas.append(json.dumps(fila, ensure_ascii=False))
    f.write_text("\n".join(lineas[-MAX_SENALES:]) + "\n", encoding="utf-8")
    return {"anotada": fila, "total": min(len(lineas), MAX_SENALES)}


def _senales(carpeta) -> list[dict]:
    f = Path(carpeta) / "estilo" / "feedback.jsonl"
    out = []
    if f.is_file():
        for ln in f.read_text(encoding="utf-8").splitlines():
            try:
                x = json.loads(ln)
            except ValueError:
                continue
            if isinstance(x, dict) and x.get("tipo") in TIPOS and isinstance(x.get("ts"), int):
                out.append(x)
    return out


# ---------- reglas ----------
def _leer_reglas(carpeta) -> list[dict]:
    f = Path(carpeta) / "estilo" / "reglas.md"
    out = []
    if not f.is_file():
        return out
    for ln in f.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        s = re.sub(r"^[-*]\s+", "", s)
        meta = {k.lower(): v.strip() for k, v in _META.findall(s)}
        texto = _META.sub("", s).strip()
        if texto:
            out.append({"n": len(out) + 1, "texto": texto, "origen": meta.get("origen"), "fecha": meta.get("fecha")})
    return out


def _escribir_reglas(carpeta, reglas: list[dict]) -> None:
    lineas = ["# Reglas aprendidas de este cliente", ""]
    for r in reglas:
        extra = "".join(f" · {k}: {r[k]}" for k in ("origen", "fecha") if r.get(k))
        lineas.append(f"- {r['texto']}{extra}")
    (_estilo(carpeta) / "reglas.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _temas_de(texto: str) -> set[str]:
    t = _norm(texto)
    claves = {"zoom": "zoom", "subtitulo": "subtitulos", "gancho": "gancho", "music": "musica", "ritmo": "ritmo",
              "duracion": "duracion", "segundos": "duracion", "marco": "marco", "rec": "marco", "encuadre": "encuadre",
              "region": "encuadre", "titulo": "titulos", "rotulo": "titulos", "color": "color", "privad": "privacidad"}
    return {tema for k, tema in claves.items() if re.search(r"\b" + k, t)}


def _contradicciones(reglas: list[dict]) -> list[list[int]]:
    pares = []
    for i, a in enumerate(reglas):
        for b in reglas[i + 1:]:
            comunes = _temas_de(a["texto"]) & _temas_de(b["texto"])
            if comunes and bool(_NEGACION.search(_norm(a["texto"]))) != bool(_NEGACION.search(_norm(b["texto"]))):
                pares.append([a["n"], b["n"]])
    return pares


def reglas_listar(carpeta) -> dict:
    r = _leer_reglas(carpeta)
    return {"reglas": r, "total": len(r), "tope": MAX_REGLAS, "posibles_contradicciones": _contradicciones(r)}


def reglas_agregar(carpeta, texto: str, origen: str = "cliente", ahora: float | None = None) -> dict:
    t = limpiar(texto, MAX_TEXTO)
    if len(t) < 6:
        raise Rechazo("La regla esta vacia o es demasiado corta")
    reglas = _leer_reglas(carpeta)
    nt = _norm(t)
    for r in reglas:
        nr = _norm(r["texto"])
        if nt == nr or nt in nr or nr in nt:
            return {"agregada": False, "motivo": "ya existe una igual o parecida", "regla": r}
    if len(reglas) >= MAX_REGLAS:
        raise Rechazo(f"Ya hay {MAX_REGLAS} reglas: retira alguna antes de agregar otra")
    nueva = {"n": len(reglas) + 1, "texto": t, "origen": limpiar(origen, 60) or "cliente", "fecha": _hoy(ahora)}
    _escribir_reglas(carpeta, reglas + [nueva])
    posibles = [p for p in _contradicciones(reglas + [nueva]) if nueva["n"] in p]
    return {"agregada": True, "regla": nueva, "total": len(reglas) + 1, "posibles_contradicciones": posibles}


def reglas_retirar(carpeta, n: int | None = None, texto: str | None = None, motivo: str = "",
                   ahora: float | None = None) -> dict:
    reglas = _leer_reglas(carpeta)
    if n is not None:
        idx = [i for i, r in enumerate(reglas) if r["n"] == n]
    elif texto:
        idx = [i for i, r in enumerate(reglas) if _norm(texto) in _norm(r["texto"])]
    else:
        raise Rechazo("Indica la regla: --n <numero> o --texto <parte del texto>")
    if len(idx) != 1:
        raise Rechazo("No encuentro esa regla" if not idx else "Hay varias reglas con ese texto: usa --n")
    r = reglas.pop(idx[0])
    _escribir_reglas(carpeta, reglas)
    ret = _estilo(carpeta) / "reglas-retiradas.md"
    previo = ret.read_text(encoding="utf-8") if ret.is_file() else "# Reglas retiradas\n\n"
    ret.write_text(previo + f"- {r['texto']} · retirada: {_hoy(ahora)} · motivo: {limpiar(motivo, 100) or 'sin motivo'}\n",
                   encoding="utf-8")
    return {"retirada": r, "quedan": len(reglas)}


# ---------- resumen ----------
def resumen(carpeta, dias: int = 30, umbral: int = 3, ahora: float | None = None) -> dict:
    """Cuenta las senales de los ultimos `dias` y propone temas candidatos a regla (`umbral` o mas senales negativas)."""
    ahora = time.time() if ahora is None else ahora
    corte = ahora - dias * 86400
    sen = [s for s in _senales(carpeta) if s["ts"] >= corte]
    por_tipo: dict[str, int] = {}
    por_tema: dict[str, dict] = {}
    for s in sen:
        por_tipo[s["tipo"]] = por_tipo.get(s["tipo"], 0) + 1
        if s["tipo"] in NEGATIVAS:
            d = por_tema.setdefault(s["tema"], {"veces": 0, "notas": []})
            d["veces"] += 1
            if s.get("nota") and len(d["notas"]) < 5:
                d["notas"].append(s["nota"])
    rechazados = {s["tema"] for s in sen if s["tipo"] == "regla_no"}   # el cliente ya dijo que no: no se insiste
    reglas = _leer_reglas(carpeta)
    candidatos = []
    for tema, d in sorted(por_tema.items(), key=lambda kv: -kv[1]["veces"]):
        if d["veces"] < umbral or tema in rechazados:
            continue
        cubierto = [r["n"] for r in reglas if tema in _temas_de(r["texto"])]
        candidatos.append({"tema": tema, "veces": d["veces"], "notas": d["notas"], "cubierto_por_reglas": cubierto})
    ap, ne = por_tipo.get("aprobada", 0), sum(por_tipo.get(t, 0) for t in ("cambios", "descartada"))
    return {"dias": dias, "senales": len(sen), "por_tipo": por_tipo,
            "aprobadas_pct": round(100 * ap / (ap + ne)) if ap + ne else None,
            "candidatos": candidatos, "rechazados_recientes": sorted(rechazados),
            "reglas": len(reglas), "tope": MAX_REGLAS}
