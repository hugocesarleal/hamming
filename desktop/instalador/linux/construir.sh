#!/usr/bin/env bash
# Copyright (c) 2026 Hugo Leal. Licenciado sob a GPL-3.0. Ver LICENSE e NOTICE.
# Monta dist/Hamming-X.Y.Z-x86_64.AppImage (Linux x86_64). Precisa de Python com o Hamming e
# o PyInstaller instalados (pip install -e . pyinstaller). Baixa o appimagetool na 1ª vez.
set -euo pipefail
cd "$(dirname "$0")/../.."  # pasta desktop
PY="${PYTHON:-python3}"
VERSAO="$("$PY" -c 'import hamming; print(hamming.__version__)')"

"$PY" -m PyInstaller --noconfirm --clean --distpath dist --workpath build/pyinstaller instalador/hamming.spec

APPDIR=build/Hamming.AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/hamming"
cp -a dist/Hamming/. "$APPDIR/usr/lib/hamming/"
install -m 755 instalador/linux/AppRun "$APPDIR/AppRun"
cp instalador/linux/hamming.desktop "$APPDIR/hamming.desktop"
cp hamming/web/static/hamming-256.png "$APPDIR/hamming.png"
ln -sf hamming.png "$APPDIR/.DirIcon"

FERRAMENTA=build/appimagetool-x86_64.AppImage
if [ ! -x "$FERRAMENTA" ]; then
  curl -fsSL -o "$FERRAMENTA" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$FERRAMENTA"
fi
SAIDA="dist/Hamming-$VERSAO-x86_64.AppImage"
ARCH=x86_64 "$FERRAMENTA" --appimage-extract-and-run --no-appstream "$APPDIR" "$SAIDA"
chmod +x "$SAIDA"
echo "Pronto: $SAIDA"
