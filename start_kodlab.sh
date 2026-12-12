#!/usr/bin/env bash
# KodLab başlatıcı: ./start_kodlab.sh [--port N] [--no-open]
set -euo pipefail
cd "$(dirname "$0")"

PORT="${KODLAB_PORT:-8765}"
OPEN_BROWSER=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-open) OPEN_BROWSER=0; shift ;;
    --port)
      [[ $# -ge 2 ]] || { echo "--port bir sayı ister" >&2; exit 2; }
      PORT="$2"; shift 2 ;;
    --port=*) PORT="${1#--port=}"; shift ;;
    -h|--help)
      echo "Kullanım: $0 [--port N] [--no-open]"; exit 0 ;;
    *) echo "Bilinmeyen seçenek: $1" >&2; exit 2 ;;
  esac
done

if ! [[ "$PORT" =~ ^[0-9]+$ ]]; then
  echo "Geçersiz port: $PORT" >&2; exit 2
fi

command -v python3 >/dev/null 2>&1 || { echo "python3 bulunamadı." >&2; exit 1; }

mkdir -p packs data
if ! compgen -G "packs/builtin_*.json" >/dev/null; then
  echo "[KodLab] Yerleşik paketler oluşturuluyor..."
  python3 seed_exam_packs.py
fi

URL="http://127.0.0.1:$PORT"
echo "[KodLab] Adres: $URL"

if [[ "$OPEN_BROWSER" -eq 1 ]]; then
  (
    for _ in $(seq 1 50); do
      if python3 - "$URL" <<'PY' 2>/dev/null
import sys, urllib.request
with urllib.request.urlopen(sys.argv[1] + "/api/health", timeout=1) as r:
    sys.exit(0 if r.status == 200 else 1)
PY
      then
        if command -v xdg-open >/dev/null 2>&1; then
          xdg-open "$URL" >/dev/null 2>&1 || true
        else
          python3 -m webbrowser "$URL" >/dev/null 2>&1 || true
        fi
        exit 0
      fi
      sleep 0.2
    done
  ) &
fi

exec python3 server.py --port "$PORT" --strict-port
