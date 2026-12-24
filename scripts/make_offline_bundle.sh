#!/usr/bin/env bash
# AUTHOR SIDE (needs internet + Docker). Collects everything for the Pi and the laptop VM.
#   ./scripts/make_offline_bundle.sh ~/PatrolRobot_Offline
# To handle the Pi's ARM packages on an Intel PC, once:  sudo apt install docker.io qemu-user-static
set -euo pipefail
OUT=$(realpath -m "${1:?usage: $0 OUTPUT_FOLDER}")
ROOT=$(cd "$(dirname "$0")/.." && pwd)
case "$OUT/" in "$ROOT"/*) echo "choose a folder outside the project"; exit 1;; esac
mkdir -p "$OUT"
for ARCH in amd64 arm64; do
  FILES=("$ROOT/scripts/packages.txt")
  [ $ARCH = arm64 ] || FILES+=("$ROOT/scripts/packages_vm.txt")
  LIST=$(grep -hv '^#' "${FILES[@]}" | tr '\n' ' ')
  rm -rf "$OUT/apt/$ARCH.new"; mkdir -p "$OUT/apt/$ARCH.new"
  docker run --rm --platform linux/$ARCH -e LIST="$LIST" \
    -v "$OUT/apt/$ARCH.new:/debs" -v "$ROOT/scripts:/scripts:ro" ubuntu:24.04 bash /scripts/download_debs.sh /debs
  rm -rf "$OUT/apt/$ARCH"; mv "$OUT/apt/$ARCH.new" "$OUT/apt/$ARCH"
done
rsync -a --delete --exclude /build --exclude /install --exclude /log --exclude /upstream "$ROOT/" "$OUT/patrol_ws/"
[ ! -d "$ROOT/upstream" ] || rsync -a --delete "$ROOT/upstream/" "$OUT/upstream/"      # laptop only
install -m 755 "$ROOT/scripts/install.sh" "$OUT/install.sh"
cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
du -sh "$OUT"; echo "Bundle ready. NEXT: ./scripts/verify_bundle.sh $OUT"
