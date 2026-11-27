#!/bin/bash
# Instalador del taller de video de Creator OS (Mac y Linux). Doble clic en Mac; en Linux: bash "Instalar Creator OS.command".
# Se puede volver a correr. Revisa Python y ffmpeg, crea .venv, instala requirements y elige cómo transcribir.
set -u
MOTOR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$MOTOR" || exit 1
paso(){ printf "\n== %s\n" "$1"; }; ok(){ printf "   OK  %s\n" "$1"; }; falta(){ printf "   FALTA  %s\n" "$1"; }
INICIO=$(date +%s)
echo "Creator OS · instalador del taller de video"; echo "Carpeta del motor: $MOTOR"
paso "1/5 Python"
PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)' 2>/dev/null; then PY="$c"; ok "$($c --version 2>&1) ($c)"; break; fi
done
if [ -z "$PY" ]; then falta "Python 3.10 o más nuevo. En Mac: brew install python@3.12 (o python.org)."; read -r -p "Enter para salir"; exit 1; fi
paso "2/5 ffmpeg"
if command -v ffmpeg >/dev/null 2>&1; then ok "$(ffmpeg -version | head -1)"; else
  falta "ffmpeg (lo usa el editor)."
  if command -v brew >/dev/null 2>&1; then read -r -p "   ¿Lo instalo con brew ahora? (s/n) " r; [ "${r:-n}" = "s" ] && brew install ffmpeg; else echo "   En Mac: instala Homebrew (brew.sh) y luego: brew install ffmpeg"; fi
fi
paso "3/5 Entorno y librerías (la primera vez tarda 4 a 8 minutos)"
if [ ! -x .venv/bin/python ]; then "$PY" -m venv .venv && ok "Entorno .venv creado"; else ok "Entorno .venv ya existe"; fi
.venv/bin/python -m pip install --upgrade pip --quiet && .venv/bin/python -m pip install -r requirements.txt --quiet || { falta "No se pudieron instalar las librerías. Revisa tu internet y vuelve a correr."; read -r -p "Enter para salir"; exit 1; }
ok "Librerías instaladas"
paso "4/5 Cómo transcribir tus videos"
echo "   1) En tu computador (gratis, más lento)"; echo "   2) AssemblyAI (de pago, mucho más rápido; envía solo el AUDIO)"
read -r -p "   Elige 1 o 2 [1] " op
if [ "${op:-1}" = "2" ]; then read -r -s -p "   Pega tu clave de AssemblyAI (queda solo en este computador): " k; echo
  printf 'TRANSCRIBER=assemblyai\nASSEMBLYAI_API_KEY=%s\n' "$k" > creator-os.env; chmod 600 creator-os.env; ok "Transcripción con AssemblyAI"
else printf 'TRANSCRIBER=whisper\nWHISPER_MODEL=small\n' > creator-os.env; ok "Transcripción en tu computador (Whisper small)"; fi
paso "5/5 Revisión final"
if .venv/bin/python scripts/validar_recetas.py --help >/dev/null 2>&1; then ok "El motor responde"; else falta "El motor no responde: escribe al grupo de soporte con una captura."; fi
printf "\nListo en %s minutos.\n" "$(( ($(date +%s)-INICIO+59)/60 ))"
echo "Siguiente paso: abre la app de Claude (pestaña Code) y escribe /creator-os:instalar"
echo "Carpeta del motor (te la pedirá): $MOTOR"
read -r -p "Enter para cerrar" _
