#!/usr/bin/env bash
# Kiwix içeriklerini indirir: sudo ./icerik-indir.sh [liste-dosyası]
set -euo pipefail

if [ "$EUID" -ne 0 ]; then
  echo "Bu betik root olarak çalışmalıdır: sudo $0" >&2
  exit 1
fi

export PYTHONPATH="${PYTHONPATH:-/opt/aile-kutusu}"
exec python3 -m kutu.icerik "$@"
