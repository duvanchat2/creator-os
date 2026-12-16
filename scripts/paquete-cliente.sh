#!/usr/bin/env bash
# Arma la carpeta del repo de descarga para clientes (sin docs internos ni datos de otros clientes).
# Uso: scripts/paquete-cliente.sh <clon de github.com/duvanchat2/creator-os>
# Publicar una versión: sube "version" en plugin/.claude-plugin/plugin.json, corre esto sobre el clon,
# revisa que no haya claves y haz commit + push en creator-os. Los clientes verán el aviso en la campana.
set -euo pipefail
dst="${1:?carpeta destino}"; src="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$dst/docs/creator-os"
for p in app instalador plugin plataforma scripts templates fichas requirements.txt INSTALAR.md .claude-plugin; do cp -R "$src/$p" "$dst/"; done
# Subtitulos animados (0.3.43): se copia el proyecto sin las librerias (cada cliente las instala con npm install)
rm -rf "$dst/app/remotion/node_modules" "$dst/app/remotion/out"
# Subtitulos animados con HyperFrames (0.3.48): igual, sin las librerias (cada cliente las instala con npm install)
rm -rf "$dst/app/hyperframes/node_modules" "$dst/app/hyperframes/out"
cp -R "$src/docs/creator-os/plantillas" "$dst/docs/creator-os/"
cp "$src/docs/creator-os/CONTRATO-DATOS.md" "$dst/docs/creator-os/"
cp "$src/soporte/CLAUDE.md" "$src/soporte/SOPORTE.md" "$dst/"
cat > "$dst/README.md" <<'MD'
# Creator OS · KENNY&CO

Plantilla de Creator OS: plataforma, agentes, oficina y motor de video. Es igual para todos;
lo que la vuelve tuya es tu **MD** (cerebro de marca), que vive solo en tu computador.

**Para instalar:** abre la app de Claude → pestaña **Code** y pega:

```
Instala Creator OS siguiendo INSTALAR.md de https://github.com/duvanchat2/creator-os
```

Claude instala y configura todo (guía completa en [INSTALAR.md](INSTALAR.md)).
Para actualizar: `/creator-os:actualizar` cuando la campana de tu plataforma diga «Hay una actualización».
MD
printf '__pycache__/\n.venv/\ncreator-os.env\nclientes/\ninstalar.log\n' > "$dst/.gitignore"
echo "Listo: $dst"
