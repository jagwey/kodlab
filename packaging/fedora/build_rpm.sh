#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
SPEC_FILE="$ROOT_DIR/packaging/fedora/kodlab.spec"
TOPDIR="/tmp/kodlab-rpmbuild"

if [[ ! -f "$SPEC_FILE" ]]; then
  echo "Hata: Spec dosyası bulunamadı: $SPEC_FILE" >&2
  exit 1
fi

for cmd in rpmbuild rpm tar; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Hata: Gerekli araç bulunamadı: $cmd" >&2
    exit 1
  fi
done

VERSION="$(awk '/^Version:[[:space:]]*/ { print $2; exit }' "$SPEC_FILE")"
VERSION="${VERSION:-3.0.0}"

STAGE_ROOT="$TOPDIR/stage"
STAGE_DIR="$STAGE_ROOT/lunax-note-${VERSION}"
TARBALL="$TOPDIR/SOURCES/lunax-note-${VERSION}.tar.gz"

echo "[1/4] RPM derleme dizini hazırlanıyor: $TOPDIR (v${VERSION})"
rm -rf "$TOPDIR"
mkdir -p "$TOPDIR"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS} "$STAGE_DIR/packs"

echo "[2/4] Kaynak arşivi oluşturuluyor: $TARBALL"
REQUIRED_FILES=(
  "server.py"
  "runner.py"
  "providers.py"
  "credentials.py"
  "notebooks.py"
  "seed_exam_packs.py"
  "kodlab_desktop.py"
  "README.md"
  "LICENSE"
)

for f in "${REQUIRED_FILES[@]}"; do
  if [[ ! -f "$ROOT_DIR/$f" ]]; then
    echo "Hata: Gerekli kaynak dosya bulunamadı: $ROOT_DIR/$f" >&2
    exit 1
  fi
  cp -a "$ROOT_DIR/$f" "$STAGE_DIR/$f"
done

if [[ ! -d "$ROOT_DIR/static" ]]; then
  echo "Hata: static/ dizini bulunamadı: $ROOT_DIR/static" >&2
  exit 1
fi
cp -a "$ROOT_DIR/static" "$STAGE_DIR/static"

shopt -s nullglob
BUILTIN_PACKS=("$ROOT_DIR"/packs/builtin_*.json)
shopt -u nullglob
if [[ ${#BUILTIN_PACKS[@]} -eq 0 ]]; then
  echo "Hata: packs/builtin_*.json dosyası bulunamadı." >&2
  exit 1
fi
cp -a "${BUILTIN_PACKS[@]}" "$STAGE_DIR/packs/"

# Ensure excluded artifacts never leak into the source tarball
find "$STAGE_DIR" -type d -name "__pycache__" -prune -exec rm -rf {} +
find "$STAGE_DIR" -type f \( -name "*.pyc" -o -name "*.pyo" \) -delete
rm -rf "$STAGE_DIR/data" "$STAGE_DIR/mobile" "$STAGE_DIR/.git" "$STAGE_DIR"/packs/custom_*

tar -C "$STAGE_ROOT" -czf "$TARBALL" "lunax-note-${VERSION}"
rm -rf "$STAGE_ROOT"

echo "[3/4] rpmbuild çalıştırılıyor..."
rpmbuild --define "_topdir $TOPDIR" -bb "$SPEC_FILE"

shopt -s nullglob
BUILT_RPMS=("$TOPDIR"/RPMS/noarch/lunax-note-"${VERSION}"-*.noarch.rpm)
shopt -u nullglob
if [[ ${#BUILT_RPMS[@]} -eq 0 ]]; then
  echo "Hata: Üretilen .noarch.rpm paketi bulunamadı: $TOPDIR/RPMS/noarch/" >&2
  exit 1
fi

mkdir -p "$ROOT_DIR/dist"
echo "[4/4] RPM paketleri kopyalanıyor: $ROOT_DIR/dist/"
for rpm_path in "${BUILT_RPMS[@]}"; do
  dest_rpm="$ROOT_DIR/dist/$(basename "$rpm_path")"
  cp -f "$rpm_path" "$dest_rpm"
  echo ""
  echo "=== Paket Bilgisi (rpm -qpi) ==="
  rpm -qpi "$dest_rpm"
  echo ""
  echo "=== Paket İçeriği (rpm -qpl) ==="
  rpm -qpl "$dest_rpm"
  echo ""
  echo "Hazır: $dest_rpm"
done
