#!/usr/bin/env python3
"""Mide el taller con un video real: tiempo de transcripcion, tiempo de render por clip, CPU y RAM.

Ejemplo (en el VPS, con la API levantada, dentro del venv con requirements-dev.txt):

  export PARTNER_API_KEY=...            # solo si la API tiene clave
  python scripts/medir.py --video entrevista-20min.mp4 \\
      --recetas clips.json --clips C1138 C1140 --plantilla kenny --salida medicion.json

--video es la ruta tal como la ve el servidor (relativa a MEDIA_DIR).
CPU y RAM: por defecto del sistema completo (psutil), pensado para correr en el propio VPS.
Con --contenedor NOMBRE se mide solo ese contenedor con `docker stats` (CPU en % de un nucleo,
puede pasar de 100).
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

_UNIDADES = {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "kib": 1024, "mib": 1024**2, "gib": 1024**3, "tib": 1024**4}


def parse_mem(texto: str) -> float:
    """'1.5GiB / 7.6GiB' -> MB (MiB) del primer valor."""
    primero = texto.split("/")[0].strip().lower()
    num = ""
    for ch in primero:
        if ch.isdigit() or ch == ".":
            num += ch
        else:
            break
    unidad = primero[len(num):].strip() or "b"
    return float(num) * _UNIDADES[unidad] / 1024**2


def parse_cpu(texto: str) -> float:
    return float(texto.strip().rstrip("%"))


class Sampler(threading.Thread):
    """Toma muestras de CPU y RAM cada `intervalo` segundos hasta que se detiene."""

    def __init__(self, contenedor: str | None = None, intervalo: float = 2.0):
        super().__init__(daemon=True)
        self.contenedor = contenedor
        self.intervalo = intervalo
        self.samples: list[tuple[float, float, float]] = []  # (t, cpu %, ram MB)
        self._parar_ev = threading.Event()  # no llamar _stop: lo usa threading.Thread
        if not contenedor:
            import psutil

            self._psutil = psutil
            psutil.cpu_percent(interval=None)  # la primera lectura siempre es 0

    def _tomar(self):
        if self.contenedor:
            out = subprocess.run(
                ["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}|{{.MemUsage}}", self.contenedor],
                capture_output=True, text=True, timeout=30,
            ).stdout.strip()
            cpu, mem = out.split("|", 1)
            return parse_cpu(cpu), parse_mem(mem)
        return self._psutil.cpu_percent(interval=None), self._psutil.virtual_memory().used / 1024**2

    def run(self):
        while not self._parar_ev.is_set():
            try:
                cpu, ram = self._tomar()
                self.samples.append((time.monotonic(), cpu, ram))
            except Exception:  # una muestra fallida no debe tumbar la medicion
                pass
            self._parar_ev.wait(self.intervalo)

    def parar(self):
        self._parar_ev.set()
        self.join(timeout=35)


def summarize(samples, t0: float | None = None, t1: float | None = None) -> dict:
    sel = [s for s in samples if (t0 is None or s[0] >= t0) and (t1 is None or s[0] <= t1)]
    if not sel:
        return {"muestras": 0, "cpu_pico_pct": None, "cpu_prom_pct": None, "ram_pico_mb": None, "ram_prom_mb": None}
    cpu = [s[1] for s in sel]
    ram = [s[2] for s in sel]
    return {
        "muestras": len(sel),
        "cpu_pico_pct": round(max(cpu), 1),
        "cpu_prom_pct": round(sum(cpu) / len(cpu), 1),
        "ram_pico_mb": round(max(ram)),
        "ram_prom_mb": round(sum(ram) / len(ram)),
    }


def post_json(url: str, payload: dict, api_key: str = "", timeout: float = 7200):
    data = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    seg = time.perf_counter() - t
    try:
        body = json.loads(raw)
    except ValueError:
        body = None
    return status, body, seg


def get_json(url: str, api_key: str = "", timeout: float = 60):
    headers = {"X-API-Key": api_key} if api_key else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except ValueError:
            return e.code, None


def render_y_esperar(base: str, payload: dict, api_key: str, timeout: float, cada_s: float = 1.0):
    """POST /render (devuelve el job_id) y consulta GET /jobs/{id} hasta que termina.
    Devuelve (http_del_post, estado_final_del_trabajo, segundos_desde_el_envio_hasta_terminar)."""
    t0 = time.perf_counter()
    status, body, _ = post_json(f"{base}/render", payload, api_key, timeout)
    if status != 202 or not body:
        return status, body, time.perf_counter() - t0
    while time.perf_counter() - t0 < timeout:
        st, job = get_json(f"{base}{body['estado_url']}", api_key)
        if st == 200 and job["estado"] in ("listo", "error"):
            return status, job, time.perf_counter() - t0
        time.sleep(cada_s)
    return status, {"estado": "error", "error": f"no termino en {timeout} s"}, time.perf_counter() - t0


def _servidor(contenedor):
    info = {"modo_medicion": f"docker stats ({contenedor})" if contenedor else "sistema completo (psutil)"}
    try:
        import psutil

        info["cpus_host"] = psutil.cpu_count()
        info["ram_total_host_mb"] = round(psutil.virtual_memory().total / 1024**2)
    except ImportError:
        pass
    return info


def run(args) -> dict:
    base = args.url.rstrip("/")
    api_key = os.environ.get("PARTNER_API_KEY", "")
    with urllib.request.urlopen(f"{base}/health", timeout=15) as r:
        if r.status != 200:
            raise SystemExit(f"/health respondio {r.status}")

    sampler = Sampler(args.contenedor, args.intervalo)
    sampler.start()
    resultado = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "servidor": _servidor(args.contenedor),
        "video": args.video,
    }
    try:
        a = time.monotonic()
        status, body, seg = post_json(f"{base}/transcribe", {"video": args.video}, api_key, args.timeout)
        b = time.monotonic()
        tr = {"estado": status, "segundos_cliente": round(seg, 2)}
        if status == 200 and body:
            dur = body["duration_s"]
            tr.update(
                audio_s=dur,
                palabras=len(body["words"]),
                **body["timing"],
                factor_tiempo_real=round(body["timing"]["transcribe_s"] / dur, 2) if dur else None,
            )
        else:
            tr["error"] = (body or {}).get("detail")
        tr["recursos"] = summarize(sampler.samples, a, b)
        resultado["transcripcion"] = tr

        render = {"disponible": True, "clips": []}
        if args.clips:
            recetas = json.load(open(args.recetas, encoding="utf-8"))
            for clip in args.clips:
                a = time.monotonic()
                status, job, seg = render_y_esperar(
                    base, {"video": args.video, "receta": recetas[clip], "plantilla": args.plantilla},
                    api_key, args.timeout,
                )
                b = time.monotonic()
                if status in (404, 405, 501):
                    render["disponible"] = False
                    render["nota"] = "El endpoint /render todavia no existe en este servidor."
                    break
                ok = status == 202 and job and job.get("estado") == "listo"
                render["clips"].append({
                    "clip": clip, "estado": "listo" if ok else (job or {}).get("error") or f"HTTP {status}",
                    "segundos": round(seg, 2), "clip_s": (job or {}).get("info", {}) and job["info"].get("duracion_s"),
                    "recursos": summarize(sampler.samples, a, b),
                })
        else:
            render["nota"] = "Sin --clips: no se midio render."
        resultado["render"] = render
    finally:
        sampler.parar()
    resultado["recursos_total"] = summarize(sampler.samples)
    return resultado


def _rec(r: dict) -> str:
    if not r or not r.get("muestras"):
        return "sin muestras"
    return f"CPU pico {r['cpu_pico_pct']}% (prom {r['cpu_prom_pct']}%), RAM pico {r['ram_pico_mb']} MB (prom {r['ram_prom_mb']} MB)"


def format_report(res: dict) -> str:
    s = res["servidor"]
    L = [f"# Medicion del taller ({res['fecha']})", ""]
    hw = f"{s.get('cpus_host', '?')} CPU, {round(s.get('ram_total_host_mb', 0) / 1024, 1)} GB RAM"
    L += [f"- Servidor: {hw} · medicion: {s['modo_medicion']}", f"- Video: {res['video']}", ""]
    t = res["transcripcion"]
    L.append("## Transcripcion")
    if t["estado"] != 200:
        L.append(f"- FALLO (HTTP {t['estado']}): {t.get('error')}")
    else:
        L += [
            f"- Audio: {t['audio_s']} s ({t['audio_s'] / 60:.1f} min), {t['palabras']} palabras",
            f"- Transcripcion: {t['transcribe_s']} s = {t['factor_tiempo_real']}x el tiempo real",
            f"- Extraccion de audio: {t['extract_s']} s · carga del modelo: {t['model_load_s']} s · total: {t['total_s']} s",
            f"- {_rec(t['recursos'])}",
        ]
    L += ["", "## Render por clip"]
    r = res["render"]
    if r.get("nota"):
        L.append(f"- {r['nota']}")
    if r["clips"]:
        L += ["", "| clip | estado | duracion del clip (s) | segundos de render | CPU pico | RAM pico |", "|---|---|---|---|---|---|"]
        for c in r["clips"]:
            rc = c["recursos"]
            L.append(f"| {c['clip']} | {c['estado']} | {c.get('clip_s')} | {c['segundos']} | {rc['cpu_pico_pct']}% | {rc['ram_pico_mb']} MB |")
    L += ["", "## Total de la corrida", f"- {_rec(res['recursos_total'])}"]
    return "\n".join(L)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--video", required=True, help="ruta del video como la ve el servidor (relativa a MEDIA_DIR)")
    p.add_argument("--recetas", help="clips.json con las recetas")
    p.add_argument("--clips", nargs="*", default=[], help="claves de clips.json a renderizar (ej. C1138)")
    p.add_argument("--plantilla", default="kenny")
    p.add_argument("--contenedor", help="medir solo este contenedor Docker en vez del sistema completo")
    p.add_argument("--intervalo", type=float, default=2.0, help="segundos entre muestras de CPU/RAM")
    p.add_argument("--timeout", type=float, default=7200, help="segundos maximos por llamada")
    p.add_argument("--salida", help="guarda el informe completo en este archivo JSON")
    args = p.parse_args(argv)
    if args.clips and not args.recetas:
        p.error("--clips necesita --recetas")

    res = run(args)
    print(format_report(res))
    if args.salida:
        with open(args.salida, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        print(f"\nInforme guardado en {args.salida}")
    return 0 if res["transcripcion"]["estado"] == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
