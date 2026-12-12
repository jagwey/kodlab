#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

ICON_SRC="$SCRIPT_DIR/static/icon.svg"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
ICON_DST="$ICON_DIR/kodlab.svg"

SYSTEMD_USER_DIR="$HOME/.config/systemd/user"
SERVICE_FILE="$SYSTEMD_USER_DIR/kodlab.service"

APPS_DIR="$HOME/.local/share/applications"
DESKTOP_FILE="$APPS_DIR/kodlab.desktop"

if [[ ! -f "$ICON_SRC" ]]; then
  echo "Hata: İkon dosyası bulunamadı: $ICON_SRC" >&2
  exit 1
fi

# 1. Red Moon SVG ikonunu kur
mkdir -p "$ICON_DIR"
cp "$ICON_SRC" "$ICON_DST"
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
fi
echo "[1/3] İkon kuruldu: $ICON_DST"

# 2. Kullanıcı PATH'ini (fnm, pnpm, local bin) derle ve systemd user servisini yaz
build_service_path() {
  local -a parts=()
  local dir

  add_dir() {
    local d="$1"
    [[ -n "$d" ]] || return 0
    local existing
    for existing in "${parts[@]:-}"; do
      if [[ "$existing" == "$d" ]]; then
        return 0
      fi
    done
    parts+=("$d")
  }

  add_dir "$HOME/.local/bin"
  add_dir "$HOME/.local/share/pnpm"

  shopt -s nullglob
  for dir in "$HOME/.local/share/fnm/node-versions/"*/installation/bin; do
    [[ -d "$dir" ]] && add_dir "$dir"
  done
  for dir in "$HOME/.fnm/node-versions/"*/installation/bin; do
    [[ -d "$dir" ]] && add_dir "$dir"
  done
  shopt -u nullglob

  add_dir "/usr/local/bin"
  add_dir "/usr/bin"
  add_dir "/bin"

  local IFS=':'
  printf '%s' "${parts[*]}"
}

SERVICE_PATH="$(build_service_path)"

mkdir -p "$SYSTEMD_USER_DIR"
cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=KodLab - Yerel Python Sınav IDE & AI Test Üretici
After=network.target

[Service]
Type=simple
WorkingDirectory=$SCRIPT_DIR
ExecStart=/usr/bin/python3 "$SCRIPT_DIR/server.py" --port 8765
Restart=on-failure
RestartSec=2
Environment=PYTHONUNBUFFERED=1
Environment="PATH=$SERVICE_PATH"

[Install]
WantedBy=default.target
EOF
echo "[2/3] systemd kullanıcı servisi yazıldı: $SERVICE_FILE"

if command -v systemctl >/dev/null 2>&1; then
  if systemctl --user daemon-reload 2>/dev/null && systemctl --user enable --now kodlab.service 2>/dev/null; then
    echo "      kodlab.service etkinleştirildi ve başlatıldı."
  else
    echo "Uyarı: systemd kullanıcı oturumuna erişilemedi; servis dosyası oluşturuldu ancak otomatik başlatılamadı." >&2
    echo "       Manuel başlatmak için: systemctl --user daemon-reload && systemctl --user enable --now kodlab.service" >&2
  fi
else
  echo "Uyarı: 'systemctl' bulunamadı; servis dosyası yazıldı ancak otomatik başlatılamadı." >&2
fi

# 3. Masaüstü başlatıcısını (.desktop) yaz
mkdir -p "$APPS_DIR"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=KodLab
Comment=Yerel Python Sınav IDE & AI Test Üretici
Icon=kodlab
Categories=Development;Education;IDE;
Exec=bash -c 'systemctl --user start kodlab.service 2>/dev/null || true; sleep 0.3; if ! curl -sf http://127.0.0.1:8765/api/health >/dev/null 2>&1; then nohup "$SCRIPT_DIR/start_kodlab.sh" --no-open >/tmp/kodlab.log 2>&1 & sleep 0.6; fi; xdg-open http://127.0.0.1:8765'
Terminal=false
StartupNotify=true
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS_DIR" 2>/dev/null || true
fi
echo "[3/3] Masaüstü kısayolu oluşturuldu: $DESKTOP_FILE"
echo ""
echo "Kurulum tamamlandı. Uygulama menüsünden 'KodLab' aratabilir veya http://127.0.0.1:8765 adresini açabilirsiniz."
