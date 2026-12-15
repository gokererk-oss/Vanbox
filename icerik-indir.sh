#!/usr/bin/env bash
# Kiwix içeriklerini indirir: sudo ./icerik-indir.sh [liste-dosyası]
# Liste verilmezse betiğin yanındaki config/icerik.conf kullanılır (depodan
# çalıştırıldığında düzenlenen liste); o da yoksa kurulu kopya
# /opt/aile-kutusu/config/icerik.conf.
set -euo pipefail

if [ "${KUR_TEST_EUID:-$EUID}" -ne 0 ]; then
  echo "Bu betik root olarak çalışmalıdır: sudo $0" >&2
  exit 1
fi

DIZIN=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [ $# -eq 0 ] && [ -f "$DIZIN/config/icerik.conf" ]; then
  set -- "$DIZIN/config/icerik.conf"
fi

export PYTHONPATH="${PYTHONPATH:-/opt/aile-kutusu}"
exec python3 -m kutu.icerik "$@"
