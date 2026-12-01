#!/usr/bin/env bash
# Installa il programma (eseguibile semplice oppure .AppImage) e lo rende richiamabile
# dal terminale: con sudo in /usr/local/bin, altrimenti in ~/.local/bin
# Uso:  ./installa_linux.sh [nome]      (default: mytool)
set -e
NOME="${1:-mytool}"
DIR="$(cd "$(dirname "$0")" && pwd)"
SRC=""
for c in "$DIR/$NOME" "$DIR/$NOME.AppImage" "$DIR/$NOME"-*.AppImage "$DIR/dist/$NOME"-*.AppImage; do
  if [ -f "$c" ]; then SRC="$c"; break; fi
done
[ -n "$SRC" ] || { echo "Non trovo '$NOME' (ne' come eseguibile ne' come .AppImage) accanto a questo script."; exit 1; }
if [ "$(id -u)" -eq 0 ]; then DEST="/usr/local/bin"; else DEST="$HOME/.local/bin"; fi
mkdir -p "$DEST"
install -m 755 "$SRC" "$DEST/$NOME"
case ":$PATH:" in
  *":$DEST:"*) ;;
  *)
    for f in "$HOME/.profile" "$HOME/.bashrc"; do
      [ -f "$f" ] || continue
      grep -qs "$DEST" "$f" || echo "export PATH=\"$DEST:\$PATH\"" >> "$f"
    done
    echo "Ho aggiunto $DEST al PATH: chiudi e riapri il terminale."
    ;;
esac
echo "Installato in $DEST/$NOME"
case "$SRC" in
  *.AppImage)
    echo "Se non parte (manca FUSE), aggiungi questa riga a ~/.profile:"
    echo "  export APPIMAGE_EXTRACT_AND_RUN=1"
    ;;
esac
echo "Prova:  $NOME --version"
