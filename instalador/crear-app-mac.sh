#!/bin/bash
# Crea la plataforma de Creator OS como aplicación (Mac).
# Uso: bash "instalador/crear-app-mac.sh" "https://claude.ai/artifact/..." "Mi marca" [--revisar|--quitar] [chrome|edge|brave]
# Hace una app en ~/Applications (el cliente puede arrastrarla al Dock) con el icono de KENNY&CO que abre la plataforma
# en una ventana propia (modo aplicación de Chrome, Brave o Edge). No pide contraseña de administrador.
URL="$1"; NOMBRE="${2:-Creator OS}"; MODO=""; ELIGE=""
for a in "${@:3}"; do case "$a" in --revisar|--quitar) MODO="$a";; chrome) ELIGE="Google Chrome";; edge) ELIGE="Microsoft Edge";; brave) ELIGE="Brave Browser";; esac; done
case "$URL" in https://claude.ai/*) ;; *) echo "ERROR url: debe ser el link de la plataforma (https://claude.ai/...)"; exit 2;; esac
case "$URL" in *[!A-Za-z0-9:/._-]*) echo "ERROR url: caracteres no válidos"; exit 2;; esac
AQUI="$(cd "$(dirname "$0")" && pwd)"
LIMPIO="$(printf '%s' "$NOMBRE" | tr -d '/:\\"*?<>|' | sed 's/^ *//;s/ *$//')"; [ -z "$LIMPIO" ] && LIMPIO="Creator OS"
APP="$HOME/Applications/$LIMPIO · Creator OS.app"
if [ "$MODO" = "--quitar" ]; then rm -rf "$APP"; echo "OK quitada"; exit 0; fi
NAV=""
for n in ${ELIGE:+"$ELIGE"} "Google Chrome" "Brave Browser" "Microsoft Edge"; do
  if [ -d "/Applications/$n.app" ] || [ -d "$HOME/Applications/$n.app" ]; then NAV="$n"; break; fi
done
if [ -z "$NAV" ]; then echo "ERROR navegador: no encontré Chrome, Brave ni Edge"; exit 3; fi
if [ "$MODO" = "--revisar" ]; then echo "REVISAR navegador=$NAV"; echo "REVISAR crearía=$APP"; exit 0; fi
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/abrir" <<LANZA
#!/bin/bash
exec open -na "$NAV" --args --app="$URL"
LANZA
chmod +x "$APP/Contents/MacOS/abrir"
# Icono: .icns a partir del PNG (sips e iconutil vienen con macOS)
SET="$(mktemp -d)/icono.iconset"; mkdir -p "$SET"
for s in 16 32 128 256 512; do
  sips -z $s $s "$AQUI/icono/creator-os.png" --out "$SET/icon_${s}x${s}.png" >/dev/null 2>&1
  d=$((s*2)); sips -z $d $d "$AQUI/icono/creator-os.png" --out "$SET/icon_${s}x${s}@2x.png" >/dev/null 2>&1
done
iconutil -c icns "$SET" -o "$APP/Contents/Resources/icono.icns" >/dev/null 2>&1 || cp "$AQUI/icono/creator-os.png" "$APP/Contents/Resources/icono.png"
XML="$(printf '%s' "$LIMPIO" | sed 's/&/\&amp;/g')"
ID="com.kennyco.creatoros.$(printf '%s' "$LIMPIO" | tr -cd 'A-Za-z0-9' | tr 'A-Z' 'a-z')"
cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>$XML</string>
<key>CFBundleDisplayName</key><string>$XML · Creator OS</string>
<key>CFBundleIdentifier</key><string>$ID</string>
<key>CFBundleExecutable</key><string>abrir</string>
<key>CFBundleIconFile</key><string>icono</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
</dict></plist>
PLIST
touch "$APP"
echo "OK navegador=$NAV"; echo "OK app=$APP"
