"""Arma el marca.json de un cliente a partir de su MD (documento de marca).

Lee el título, las cuentas y la sección «El estilo visual» (colores, tipografía y logo) y arma el `tema`
de la plataforma. Lo que no encuentra lo deja con un valor por defecto y lo anota en `faltan`.

Uso:
    python scripts/marca_desde_md.py <MD.md> --salida <marca.json> [--id <id>] [--programa founder]
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
DEF_FONDO, DEF_TEXTO, DEF_ACENTO = "#0b0f14", "#eef2f6", "#3d6bff"


def _rgb(h: str) -> tuple[int, int, int]:
    n = int(h[1:], 16)
    return n >> 16, (n >> 8) & 255, n & 255


def _hex(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(v))):02x}" for v in rgb)


def mezclar(a: str, b: str, t: float) -> str:
    """Color entre a y b (t=0 → a, t=1 → b)."""
    return _hex(x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b)))


def luminancia(h: str) -> float:
    def canal(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(v) for v in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def slug(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "cliente"


def _linea(md: str, *etiquetas: str) -> str:
    """Texto después de «**Etiqueta:**» en la primera línea que la tenga (sin el placeholder [..])."""
    for et in etiquetas:
        m = re.search(r"\*\*" + et + r"[^*]*:\*\*\s*(.+)", md, re.IGNORECASE)
        if m:
            v = m.group(1).strip()
            if v and not v.startswith("["):
                return v
    return ""


def colores(texto: str) -> dict:
    """Clasifica cada color por las palabras de su tramo: fondo, texto o (el resto) acento."""
    out = {}
    for tramo in re.split(r"[,;]", texto):
        for h in HEX.findall(tramo):
            t = tramo.lower()
            clave = "fondo" if "fondo" in t else "texto" if ("texto" in t or "letra" in t) else "acento"
            out.setdefault(clave, h.lower())
    return out


def tema_de(fondo: str, texto: str, acento: str, fuente: str) -> dict:
    t = {
        "ink": fondo, "panel": mezclar(fondo, texto, .05), "panel2": mezclar(fondo, texto, .03),
        "raise": mezclar(fondo, texto, .08), "line": mezclar(fondo, texto, .14), "line2": mezclar(fondo, texto, .20),
        "fg": texto, "soft": mezclar(texto, fondo, .20), "mute": mezclar(texto, fondo, .45),
        "acc": acento, "accSoft": mezclar(fondo, acento, .25), "accLine": mezclar(fondo, acento, .45),
        "accFg": mezclar(acento, "#ffffff", .55),
    }
    if fuente:
        t.update(head=fuente, body=fuente, fonts=fuente.replace(" ", "+") + ":wght@400;600;700")
    return t


def marca_desde_md(md: str, cid: str | None = None, programa: str = "founder") -> dict:
    faltan = []
    m = re.search(r"^#\s*MD de [^:]*:\s*(.+)$", md, re.MULTILINE)
    nombre = m.group(1).strip() if m and not m.group(1).strip().startswith("[") else ""
    if not nombre:
        faltan.append("nombre de la marca (título del MD)")
    cuentas = _linea(md, "Cuentas", "Canal principal")
    h = re.search(r"@[\w.]+", cuentas)
    handle = h.group(0).rstrip(".") if h else ""
    if not handle:
        faltan.append("cuenta de Instagram («Cuentas»)")

    col = colores(_linea(md, "Colores de marca"))
    if not col:
        faltan.append("colores de marca («El estilo visual»)")
    fondo, texto, acento = col.get("fondo", DEF_FONDO), col.get("texto", DEF_TEXTO), col.get("acento", DEF_ACENTO)
    if luminancia(fondo) > 0.4:
        # La plataforma está diseñada en oscuro: un fondo claro de marca no se usa como fondo.
        faltan.append(f"el fondo de marca {fondo} es claro: la plataforma usa fondo oscuro y lo deja de lado")
        fondo = DEF_FONDO
    if luminancia(texto) < 0.4:
        texto = DEF_TEXTO

    tip = _linea(md, "Tipograf")
    fuente = re.split(r"[(,;·]", tip)[0].strip() if tip else ""
    if not fuente:
        faltan.append("tipografía («El estilo visual»)")
    logo = _linea(md, "Logo")

    return {
        "version": 1, "id": cid or slug(nombre or "cliente"), "nombre": nombre or "Mi marca", "handle": handle,
        "programa": programa, "md": "MD.md", "tema": tema_de(fondo, texto, acento, fuente),
        "logo": logo, "faltan": faltan,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Arma marca.json desde el MD del cliente.")
    p.add_argument("md", type=Path)
    p.add_argument("--salida", type=Path, required=True)
    p.add_argument("--id")
    p.add_argument("--programa", default="founder")
    a = p.parse_args(argv)
    try:
        md = a.md.read_text(encoding="utf-8")
    except OSError as e:
        print(f"No se pudo leer {a.md}: {e}")
        return 1
    marca = marca_desde_md(md, a.id, a.programa)
    a.salida.write_text(json.dumps(marca, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"marca.json listo: {marca['nombre']} · acento {marca['tema']['acc']}")
    for f in marca["faltan"]:
        print(f"  falta: {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
