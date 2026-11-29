#!/usr/bin/env bash
# Installa il programma: con sudo in /usr/local/bin, altrimenti in ~/.local/bin
# Uso:  ./installa_linux.sh [nome]      (default: mytool)
set -e
NOME="${1:-mytool}"
DIR="$(cd "$(dirname "$0")" && pwd)"
[ -f "$DIR/$NOME" ] || { echo "Non trovo il file '$NOME' accanto a questo script."; exit 1; }
if [ "$(id -u)" -eq 0 ]; then DEST="/usr/local/bin"; else DEST="$HOME/.local/bin"; fi
mkdir -p "$DEST"
install -m 755 "$DIR/$NOME" "$DEST/$NOME"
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
echo "Prova:  $NOME --version"
