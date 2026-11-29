#!/usr/bin/env bash
# Crea l'eseguibile per Linux.   Uso:  ./build_linux.sh [nome]
set -e
cd "$(dirname "$0")"
NOME="${1:-mytool}"
python3 -m pip install --user --upgrade pyinstaller
python3 -m PyInstaller --onefile --console --name "$NOME" mytool.py
cp "dist/$NOME" "./$NOME"
chmod +x "./$NOME"
echo
echo "FATTO: ora hai l'eseguibile ./$NOME. Usa ./installa_linux.sh $NOME per installarlo."
