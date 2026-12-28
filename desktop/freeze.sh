#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYINSTALLER_CONFIG_DIR="$PWD/build/cache"
.venv/bin/python -m PyInstaller --noconfirm --clean --onedir --name scidb-server \
  --paths "$PWD/.." --add-data "$PWD/../research/static:research/static" \
  --copy-metadata model2vec --copy-metadata huggingface-hub \
  --distpath build/bundle --workpath build/work --specpath build backend.py
