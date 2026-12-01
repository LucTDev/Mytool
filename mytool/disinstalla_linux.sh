#!/usr/bin/env bash
# Uso:  ./disinstalla_linux.sh [nome]      (se hai usato "rinomina", scrivi il NUOVO nome)
NOME="${1:-mytool}"
rm -f "$HOME/.local/bin/$NOME" "/usr/local/bin/$NOME" 2>/dev/null
echo "$NOME disinstallato. (Configurazione rimasta in ~/.config/$NOME)"
