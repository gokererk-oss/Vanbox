#!/usr/bin/env bash
# Çevrimdışı Türkiye haritasını indirir (~1,6 GB): sudo ./harita-indir.sh [--zorla]
# Aynı harita zaten varsa atlar; --zorla ile yeniden indirir.
set -euo pipefail

if [ "${KUR_TEST_EUID:-$EUID}" -ne 0 ]; then
  echo "Bu betik root olarak çalışmalıdır: sudo $0" >&2
  exit 1
fi

case ${TERM:-} in
  tmux*|screen*) ;;
  *)
    echo "İpucu: İndirme uzun sürer; SSH bağlantısı koparsa yarıda kalmasın diye tmux içinde çalıştırın:"
    echo "  tmux"
    echo "  sudo ./harita-indir.sh        (bağlantı koparsa yeniden bağlanıp: tmux attach)"
    ;;
esac

export PYTHONPATH="${PYTHONPATH:-/opt/aile-kutusu}"
exec python3 -m kutu.harita indir "$@"
