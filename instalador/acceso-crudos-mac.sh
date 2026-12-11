#!/bin/bash
# Creator OS 0.3.39 · Alias «Crudos de Creator OS» en el Escritorio. Uso: bash instalador/acceso-crudos-mac.sh "<carpeta del cliente>" [--quitar]
set -e
CRUDOS="$1/CONTENIDO/Crudos"; ALIAS="$HOME/Desktop/Crudos de Creator OS"
if [ "$2" = "--quitar" ]; then rm -f "$ALIAS"; echo "Acceso directo quitado."; exit 0; fi
mkdir -p "$CRUDOS" "$1/CONTENIDO/Referencias"
ln -sfn "$CRUDOS" "$ALIAS"
echo "Listo: $ALIAS -> $CRUDOS"
