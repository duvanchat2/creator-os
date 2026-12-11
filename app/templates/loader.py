"""Carga y valida plantillas desde TEMPLATES_DIR/<nombre>.yaml."""
import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from app.templates.schema import Template

NOMBRE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


class TemplateError(Exception):
    """Plantilla invalida (nombre, YAML o campos)."""


class TemplateNotFound(TemplateError):
    pass


def _validar(data, etiqueta: str) -> Template:
    try:
        return Template.model_validate(data)
    except ValidationError as e:
        detalle = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        raise TemplateError(f"{etiqueta} no es valida: {detalle}") from e


def _leer_yaml(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise TemplateError(f"YAML invalido en {path.name}: {e}") from e
    except (OSError, UnicodeDecodeError) as e:
        raise TemplateError(f"No se pudo leer la plantilla {path}: {e}") from e


def load_template_file(path: Path) -> Template:
    """Plantilla desde una ruta cualquiera (la del cliente vive fuera del repo: <carpeta>/estilo/plantilla.yaml).
    Sus rutas internas (fuentes, LUT, musica) siguen siendo relativas a la carpeta de plantillas del motor."""
    path = Path(path)
    if not path.is_file():
        raise TemplateNotFound(f"No encontre el archivo de plantilla: {path}")
    return _validar(_leer_yaml(path), f"La plantilla {path}")


def cargar(plantilla: "str | Path", templates_dir: Path) -> Template:
    """`plantilla`: nombre en templates_dir (str) o ruta a un archivo YAML (Path)."""
    if isinstance(plantilla, Path):
        return load_template_file(plantilla)
    return load_template(plantilla, templates_dir)


def load_template(name: str, templates_dir: Path) -> Template:
    if not NOMBRE.match(name):
        raise TemplateError("Nombre de plantilla invalido (usa minusculas, numeros, - y _)")
    path = templates_dir / f"{name}.yaml"
    if not path.is_file():
        raise TemplateNotFound(f"Plantilla '{name}' no encontrada")
    tpl = _validar(_leer_yaml(path), path.name)
    if tpl.nombre != name:
        raise TemplateError(f"El campo nombre ('{tpl.nombre}') no coincide con el archivo ('{name}')")
    return tpl


def list_templates(templates_dir: Path) -> list[str]:
    if not templates_dir.is_dir():
        return []
    return sorted(p.stem for p in templates_dir.glob("*.yaml") if NOMBRE.match(p.stem))


def missing_assets(tpl: Template, templates_dir: Path) -> list[str]:
    """Archivos o carpetas que la plantilla pide y todavia no existen."""
    faltan = [p for p in tpl.color.lut if not (templates_dir / p).is_file()]
    if tpl.subtitulos.carpeta_fuentes and not (templates_dir / tpl.subtitulos.carpeta_fuentes).is_dir():
        faltan.append(tpl.subtitulos.carpeta_fuentes)
    if not (templates_dir / tpl.audio.musica.carpeta).is_dir():
        faltan.append(tpl.audio.musica.carpeta)
    return faltan
