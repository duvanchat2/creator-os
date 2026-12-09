#!/bin/bash
# Instalador del taller de video de Creator OS (Mac y Linux). Doble clic en Mac; en Linux: bash "Instalar Creator OS.command".
# Se puede volver a correr. Revisa Git, Python y ffmpeg y, si falta alguno en Mac, lo instala con Homebrew;
# crea .venv, instala requirements, elige cómo transcribir y descarga el modelo de transcripción.
#
# Opciones (desde una terminal: bash "Instalar Creator OS.command" --revisar):
#   --revisar         solo revisa: no instala, no descarga, no pregunta y no escribe creator-os.env.
#   --transcripcion=whisper|assemblyai   la elección que el cliente ya hizo en el chat: no se pregunta en la
#                     terminal; con assemblyai solo se abre la página y la ventana para pegar la clave.
#   --sin-preguntar   no hace preguntas: instala lo que falte sin pedir confirmación; transcripción en el
#                     computador (o como ya estaba en creator-os.env).
# En Mac, Homebrew y algunos programas piden la contraseña del Mac en esta ventana: la escribe la persona.
# En Linux no se instala nada solo: el instalador dice el comando (apt) para cada cosa que falte.
set -u
REVISAR=0; SIN_PREGUNTAR=0; TRANS=""
for a in "$@"; do case "$a" in --revisar) REVISAR=1;; --sin-preguntar) SIN_PREGUNTAR=1;; --transcripcion=whisper|--transcripcion=assemblyai) TRANS="${a#*=}";; esac; done
PREGUNTAR=1; [ "$REVISAR" = 1 ] || [ "$SIN_PREGUNTAR" = 1 ] && PREGUNTAR=0
MOTOR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$MOTOR" || exit 1
PENDIENTES=0
paso(){ printf "\n== %s\n" "$1"; }; ok(){ printf "   OK  %s\n" "$1"; }; falta(){ printf "   FALTA  %s\n" "$1"; PENDIENTES=$((PENDIENTES+1)); }; aviso(){ printf "   AVISO  %s\n" "$1"; }
pausa(){ [ "$SIN_PREGUNTAR" = 1 ] || read -r -p "Enter para salir" _; }
INICIO=$(date +%s)
ES_MAC=0; [ "$(uname -s)" = "Darwin" ] && ES_MAC=1

# Pregunta s/n (por defecto s). Sin preguntar (o en --sin-preguntar) responde que sí; en --revisar nunca se llama.
confirmar(){ [ "$PREGUNTAR" = 0 ] && return 0; local r; read -r -p "   Voy a instalar $1. ¿Continúo? (s/n) [s] " r; [ -z "$r" ] || [ "$r" = "s" ] || [ "$r" = "S" ]; }
# Deja `brew` disponible en esta ventana (Mac con Apple Silicon o Intel).
cargar_brew(){ command -v brew >/dev/null 2>&1 && return 0; for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$b" ] && eval "$("$b" shellenv)" && return 0; done; return 1; }
# Instala Homebrew (el instalador oficial de brew.sh); pide la contraseña del Mac en esta ventana.
instalar_brew(){
  cargar_brew && return 0
  [ "$ES_MAC" = 1 ] || return 1
  confirmar "Homebrew (el instalador de programas de Mac; te pedirá la contraseña del Mac aquí mismo)" || return 1
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" && cargar_brew
}
# instalar_con_brew <paquete> <nombre>
instalar_con_brew(){
  if [ "$ES_MAC" != 1 ]; then aviso "En Linux instala $2 con: sudo apt install $3"; return 1; fi
  instalar_brew || { aviso "Sin Homebrew no puedo instalar $2. Instálalo desde brew.sh y vuelve a abrir este instalador."; return 1; }
  confirmar "$2" || return 1
  brew install "$1"
}
buscar_python(){
  PY=""
  for c in python3 python /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)' 2>/dev/null; then PY="$c"; return 0; fi
  done
  return 1
}

# --- AssemblyAI: instrucciones, ventana para pegar la clave y comprobación (la clave NUNCA va por el chat) ---
# Deja la clave comprobada en $CLAVE y devuelve 0; devuelve 1 si la persona prefiere transcribir en su computador.
pedir_clave_assemblyai(){
  CLAVE=""
  echo ""; echo "   Cómo conseguir tu clave de AssemblyAI (3 pasos):"
  echo "   1) Crea tu cuenta en assemblyai.com (te abro la página; si ya tienes cuenta, inicia sesión)."
  echo "   2) En el menú entra a «API Keys» y toca copiar junto a tu clave."
  echo "   3) Vuelve aquí: se abre una ventana para pegar la clave (Cmd+V). La clave se escribe ahí, nunca en el chat."
  echo "   AssemblyAI cobra por uso: mira su precio en su página antes de seguir."
  if [ "$ES_MAC" = 1 ]; then open "https://www.assemblyai.com/dashboard/signup" 2>/dev/null
  elif command -v xdg-open >/dev/null 2>&1; then xdg-open "https://www.assemblyai.com/dashboard/signup" >/dev/null 2>&1
  else echo "   Abre a mano: https://www.assemblyai.com/dashboard/signup"; fi
  local i k r code
  for i in 1 2 3; do
    if [ "$ES_MAC" = 1 ] && command -v osascript >/dev/null 2>&1; then
      # Cancelar o cerrar la ventana = usar el computador. La respuesta va oculta.
      r="$(osascript -e 'text returned of (display dialog "En la página de AssemblyAI entra a API Keys, toca copiar junto a tu clave y pégala aquí con Cmd+V." default answer "" with hidden answer with title "Creator OS · Clave de AssemblyAI" buttons {"Usar mi computador (gratis)", "Guardar"} default button "Guardar" cancel button "Usar mi computador (gratis)")' 2>/dev/null)" || return 1
    else
      read -r -s -p "   Pega tu clave de AssemblyAI (o Enter para usar tu computador): " r; echo
      [ -z "$r" ] && return 1
    fi
    k="$(printf %s "$r" | tr -d '[:space:]')"
    [ -z "$k" ] && { aviso "No pegaste ninguna clave."; continue; }
    # La clave va por stdin para que no aparezca en la lista de procesos.
    code="$(printf 'header = "authorization: %s"\n' "$k" | curl -s -o /dev/null -w '%{http_code}' --max-time 20 -K - "https://api.assemblyai.com/v2/transcript?limit=1" 2>/dev/null)"
    case "$code" in
      200) ok "AssemblyAI aceptó tu clave"; CLAVE="$k"; return 0;;
      401|403) aviso "AssemblyAI no aceptó esa clave. Revisa que la copiaste completa (intento $i de 3).";;
      *) aviso "No pude comprobar la clave (¿internet?). La guardo tal cual; si falla, se cambia en creator-os.env."; CLAVE="$k"; return 0;;
    esac
  done
  return 1
}

echo "Creator OS · instalador del taller de video"; echo "Carpeta del motor: $MOTOR"
[ "$REVISAR" = 1 ] && echo "Modo revisar: no se instala nada."

paso "1/6 Git"
# En Mac, "git" sin las herramientas de Apple abre una ventana de instalación: se comprueba sin lanzarla.
git_ok(){ if [ "$ES_MAC" = 1 ]; then xcode-select -p >/dev/null 2>&1 || [ -x /opt/homebrew/bin/git ] || [ -x /usr/local/bin/git ]; else command -v git >/dev/null 2>&1; fi; }
if git_ok; then
  ok "$(git --version 2>/dev/null)"
else
  falta "Git (sirve para recibir las actualizaciones de Creator OS)."
  if [ "$REVISAR" = 0 ]; then
    if [ "$ES_MAC" = 1 ] && confirmar "las herramientas de línea de comandos de Apple (incluyen Git)"; then
      xcode-select --install 2>/dev/null; aviso "Acepta la ventana que apareció y espera a que termine; luego vuelve a abrir este instalador."
    elif [ "$ES_MAC" = 0 ]; then aviso "En Linux instala Git con: sudo apt install git"; fi
  fi
fi

paso "2/6 Python"
if buscar_python; then ok "$($PY --version 2>&1) ($PY)"; else
  falta "Python 3.10 o más nuevo."
  if [ "$REVISAR" = 0 ]; then
    instalar_con_brew python@3.12 "Python 3.12" "python3 python3-venv python3-pip" && cargar_brew
    if buscar_python; then PENDIENTES=$((PENDIENTES-1)); ok "Python instalado: $($PY --version 2>&1)"
    else aviso "Python no quedó listo. Cierra esta ventana, vuelve a abrir el instalador o instálalo desde python.org."; pausa; exit 1; fi
  fi
fi

paso "3/6 ffmpeg"
if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then ok "$(ffmpeg -version | head -1)"; else
  falta "ffmpeg y ffprobe (los usa el editor)."
  if [ "$REVISAR" = 0 ]; then
    if instalar_con_brew ffmpeg "ffmpeg" "ffmpeg" && command -v ffmpeg >/dev/null 2>&1; then PENDIENTES=$((PENDIENTES-1)); ok "ffmpeg instalado"
    else echo "   Puedes seguir, pero el editor no funcionará hasta instalarlo."; fi
  fi
fi

paso "4/6 Entorno y librerías (la primera vez tarda 4 a 8 minutos)"
if [ "$REVISAR" = 1 ]; then
  if [ -x .venv/bin/python ] && .venv/bin/python -c "import faster_whisper, fastapi, yaml, httpx, numpy, av" 2>/dev/null; then ok "Entorno y librerías instalados"; else falta "Falta el entorno o las librerías (sin --revisar se instalan)."; fi
else
  if [ ! -x .venv/bin/python ]; then "$PY" -m venv .venv && ok "Entorno .venv creado" || { falta "No se pudo crear el entorno. En Linux: sudo apt install python3-venv"; pausa; exit 1; }; else ok "Entorno .venv ya existe"; fi
  .venv/bin/python -m pip install --upgrade pip --quiet && .venv/bin/python -m pip install -r requirements.txt --quiet || { falta "No se pudieron instalar las librerías. Revisa tu internet y vuelve a correr."; pausa; exit 1; }
  ok "Librerías instaladas"
fi

paso "5/6 Cómo transcribir tus videos"
ACTUAL=""; [ -f creator-os.env ] && ACTUAL="$(grep -E '^TRANSCRIBER=' creator-os.env | head -1 | cut -d= -f2-)"
whisper_env(){ printf 'TRANSCRIBER=whisper
WHISPER_MODEL=small
' > creator-os.env; ok "$1"; }
if [ "$REVISAR" = 1 ]; then
  if [ -n "$ACTUAL" ]; then ok "Transcripción: $ACTUAL (ya estaba en creator-os.env)"; else echo "   Sin elegir todavía (sin --revisar se elige)."; fi
else
  # TRANS es lo que el cliente ya eligió en el chat (--transcripcion=…): así no se le pregunta en la terminal.
  if [ -z "$TRANS" ] && [ "$PREGUNTAR" = 1 ]; then
    echo "   1) En tu computador (gratis, más lento)"; echo "   2) AssemblyAI (de pago, mucho más rápido; envía solo el AUDIO)"
    read -r -p "   Elige 1 o 2 [1] " op
    if [ "${op:-1}" = "2" ]; then TRANS=assemblyai; else TRANS=whisper; fi
  fi
  if [ -z "$TRANS" ] && [ -n "$ACTUAL" ]; then ok "Transcripción: $ACTUAL (ya estaba en creator-os.env)"
  elif [ "$TRANS" = "assemblyai" ]; then
    if pedir_clave_assemblyai; then
      printf 'TRANSCRIBER=assemblyai
ASSEMBLYAI_API_KEY=%s
' "$CLAVE" > creator-os.env; chmod 600 creator-os.env; ok "Transcripción con AssemblyAI (la clave queda solo en este computador, en creator-os.env)"
    else whisper_env "Sin clave de AssemblyAI: transcripción en tu computador (Whisper small). Puedes volver a correr el instalador para cambiarlo."; fi
  else whisper_env "Transcripción en tu computador (Whisper small)"; fi
fi

# Con Whisper en el computador, el modelo (unos 500 MB) se baja una vez aquí y no en el primer video.
paso "6/6 Modelo de transcripción y revisión final"
MODO=""; MODELO="small"
if [ -f creator-os.env ]; then
  MODO="$(grep -E '^TRANSCRIBER=' creator-os.env | head -1 | cut -d= -f2-)"
  M="$(grep -E '^WHISPER_MODEL=' creator-os.env | head -1 | cut -d= -f2-)"; case "$M" in ""|*[!A-Za-z0-9._-]*) ;; *) MODELO="$M";; esac
fi
if [ "$MODO" = "assemblyai" ]; then ok "Transcripción con AssemblyAI: no hace falta descargar el modelo"
elif [ ! -x .venv/bin/python ]; then aviso "Sin entorno .venv no se puede preparar el modelo."
else
  HFH="${HF_HOME:-$HOME/.cache/huggingface}/hub"
  if [ -d "$HFH/models--Systran--faster-whisper-$MODELO" ]; then ok "Modelo de transcripción '$MODELO' ya descargado"
  elif [ "$REVISAR" = 1 ]; then aviso "El modelo '$MODELO' (unos 500 MB) todavía no está descargado; sin --revisar se descarga."
  else
    echo "   Descargando el modelo '$MODELO' (unos 500 MB, solo esta vez)..."
    if .venv/bin/python -c "from faster_whisper.utils import download_model; download_model('$MODELO')"; then ok "Modelo de transcripción '$MODELO' descargado"
    else aviso "No se pudo descargar ahora (¿internet?). No es grave: se descargará la primera vez que transcribas, y esa vez tardará más."; fi
  fi
fi
if [ -x .venv/bin/python ] && .venv/bin/python scripts/validar_recetas.py --help >/dev/null 2>&1; then ok "El motor responde"; else falta "El motor no responde: escribe al grupo de soporte con una captura."; fi

MIN="$(( ($(date +%s)-INICIO+59)/60 ))"
if [ "$PENDIENTES" -eq 0 ]; then
  printf "\nListo en %s minutos.\n" "$MIN"
  echo "Siguiente paso: abre la app de Claude (pestaña Code) y escribe /creator-os:instalar"
  echo "Carpeta del motor (te la pedirá): $MOTOR"
  [ "$SIN_PREGUNTAR" = 1 ] || read -r -p "Enter para cerrar" _
  exit 0
fi
printf "\nQuedaron %s cosas pendientes (%s minutos). Arréglalas y vuelve a abrir el instalador.\n" "$PENDIENTES" "$MIN"
[ "$SIN_PREGUNTAR" = 1 ] || read -r -p "Enter para cerrar" _
exit 1
