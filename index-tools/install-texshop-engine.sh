#!/bin/sh
# One-time setup per Mac: make TeXShop offer the "pdflatex-index" engine.
# Creates a link (not a copy), so engine updates arrive with the repo.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/Library/TeXShop/Engines"
chmod +x "$HERE/pdflatex-index.engine"
ln -sf "$HERE/pdflatex-index.engine" "$HOME/Library/TeXShop/Engines/pdflatex-index.engine"
echo "Installed. Restart TeXShop, then choose pdflatex-index in the engine menu."
