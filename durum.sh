#!/usr/bin/env bash
# Kutunun durumunu Türkçe özetler: ./durum.sh
set -euo pipefail

export PYTHONPATH="${PYTHONPATH:-/opt/aile-kutusu}"
exec python3 -m kutu.durum metin "$@"
