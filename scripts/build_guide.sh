#!/usr/bin/env bash
# AUTHOR SIDE. Makes docs/6_COMPLETE_GUIDE.pdf from the chapters in docs/guide and the program code.  ./scripts/build_guide.sh
# Needs Docker, and internet the first time. Run it again after a change of a chapter or of a file printed in the appendix.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
docker build -q -t patrol_guide_builder - <<'D' >/dev/null
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    weasyprint python3-markdown python3-pygments graphviz fonts-dejavu fonts-liberation poppler-utils
D
docker run --rm --network none -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$ROOT:/p" patrol_guide_builder \
  bash -c 'python3 /p/scripts/guide/figures.py /p/docs/guide/img && python3 /p/scripts/guide/build.py /p /p/docs/6_COMPLETE_GUIDE.pdf'
