#!/usr/bin/env bash
# AUTHOR SIDE ONLY: needs internet and Docker on an Intel/AMD PC. Fills the folder offline/ with everything install.sh needs:
#
#   offline/apt/{amd64,arm64,all}/*.deb   all packages for laptop / Pi / both, with their index files "Packages"
#   offline/base/ubuntu-24.04-*.tar.gz    the small Ubuntu 24.04 for each processor
#   offline/prebuilt/arm64                the two C++ packages compiled for the Pi (build_prebuilt.sh)
#   offline/SHA256SUMS                    checked by install.sh before anything is installed
#
#   ./scripts/make_offline_bundle.sh            everything
#   ./scripts/make_offline_bundle.sh apt        only the packages     (after a change in packages*.txt)
#   ./scripts/make_offline_bundle.sh prebuilt   only the C++ programs (after a change of C++ source)
#
# WHEN TO RUN IT: only to add packages or to take newer versions. Changing this project's own code does not need it.
#
# GITHUB LIMITS, the reason for some decisions here:
#   - "Download ZIP" does NOT contain Git LFS files, submodules or release files. So everything is an ordinary Git file.
#   - A file over 100 MB is refused, therefore the packages stay single files instead of one big archive.
#   - Every new version of a package stays in the Git history for ever. Do not renew the packages without a reason.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); OUT=$ROOT/offline; WHAT=${1:-all}
mkdir -p "$OUT"

if [ "$WHAT" = all ] || [ "$WHAT" = apt ]; then
  # apt works out the dependencies for an EMPTY computer (empty "status" file), so nothing is forgotten because the
  # download container happens to have it. It can do this for ARM on an Intel PC: only downloading, nothing is executed.
  rm -rf "$OUT/apt.new"; mkdir -p "$OUT/apt.new"
  docker run --rm --platform linux/amd64 -v "$OUT/apt.new:/out" -v "$ROOT/scripts:/scripts:ro" -e OWNER="$(id -u):$(id -g)" \
    ubuntu:24.04 bash -c 'set -euo pipefail
    export DEBIAN_FRONTEND=noninteractive
    apt-get -qq update; apt-get -qq -y install curl ca-certificates apt-utils >/dev/null
    # The ROS package source and its key come as a package; "latest" is a link to its newest version.
    V=$(curl -fsSLI --retry 8 --retry-all-errors -o /dev/null -w "%{url_effective}" https://github.com/ros-infrastructure/ros-apt-source/releases/latest)
    V=${V##*/}
    curl -fsSL --retry 8 --retry-all-errors -o /tmp/ros.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/$V/ros2-apt-source_$V.noble_all.deb"
    dpkg -i /tmp/ros.deb >/dev/null
    fetch() {
      A=$1; shift; D=/tmp/$A; mkdir -p $D/lists/partial $D/debs/partial; : > $D/status
      if [ $A = amd64 ]; then U=http://archive.ubuntu.com/ubuntu; else U=http://ports.ubuntu.com/ubuntu-ports; fi
      for s in noble noble-updates noble-security; do echo "deb [arch=$A] $U $s main universe"; done > $D/src
      mkdir -p $D/parts; sed "s/^Types:.*/Types: deb/" $(ls /etc/apt/sources.list.d/ros2.sources) | grep -v "^Architectures:" \
        | sed "s/^Types: deb/&\nArchitectures: $A/" > $D/parts/ros2.sources
      LIST=$(grep -hv "^#" "$@" | tr "\n" " ")
      # Always-Include-Phased-Updates: otherwise Ubuntu gives some updates only to a part of all computers
      apt-get -y -o APT::Architecture=$A -o APT::Architectures::=$A -o Dir::State=$D -o Dir::State::status=$D/status \
        -o Dir::State::lists=$D/lists -o Dir::Cache::archives=$D/debs -o Dir::Etc::sourcelist=$D/src -o Dir::Etc::sourceparts=$D/parts \
        -o APT::Install-Recommends=0 -o APT::Get::Always-Include-Phased-Updates=1 -o APT::Sandbox::User=root \
        -o Acquire::Retries=5 -o APT::Keep-Downloaded-Packages=1 -q=2 update
      apt-get -y -o APT::Architecture=$A -o APT::Architectures::=$A -o Dir::State=$D -o Dir::State::status=$D/status \
        -o Dir::State::lists=$D/lists -o Dir::Cache::archives=$D/debs -o Dir::Etc::sourcelist=$D/src -o Dir::Etc::sourceparts=$D/parts \
        -o APT::Install-Recommends=0 -o APT::Get::Always-Include-Phased-Updates=1 -o APT::Sandbox::User=root \
        -o Acquire::Retries=5 -o APT::Keep-Downloaded-Packages=1 -q=2 --download-only install $LIST > $D/log 2>&1 \
        || { tail -20 $D/log; exit 1; }
    }
    fetch amd64 /scripts/packages.txt /scripts/packages_vm.txt & P=$!
    fetch arm64 /scripts/packages.txt & Q=$!
    wait $P; wait $Q
    mkdir /out/amd64 /out/arm64 /out/all
    cd /tmp/arm64/debs; for f in *_all.deb; do [ ! -e /tmp/amd64/debs/$f ] || cp $f /out/all/; done      # the same file for both
    for A in amd64 arm64; do
      cd /tmp/$A/debs; for f in *.deb; do [ -e /out/all/$f ] || cp $f /out/$A/; done
      # Paths in the index are relative to offline/apt: "amd64/x.deb" and "all/y.deb"
      cd /out; { apt-ftparchive packages $A; apt-ftparchive packages all; } > /tmp/P$A; mv /tmp/P$A /out/$A/Packages
    done
    chown -R $OWNER /out'
  rm -rf "$OUT/apt"; mv "$OUT/apt.new" "$OUT/apt"
  du -sh "$OUT"/apt/*
fi

if [ "$WHAT" = all ] || [ "$WHAT" = base ]; then
  mkdir -p "$OUT/base"
  for ARCH in amd64 arm64; do
    docker pull -q --platform linux/$ARCH ubuntu:24.04 >/dev/null
    C=$(docker create --platform linux/$ARCH ubuntu:24.04 true)
    docker export "$C" | gzip -9n > "$OUT/base/ubuntu-24.04-$ARCH.tar.gz"; docker rm "$C" >/dev/null
  done
  docker pull -q --platform linux/amd64 ubuntu:24.04 >/dev/null
fi

[ "$WHAT" != all ] && [ "$WHAT" != prebuilt ] || "$ROOT/scripts/build_prebuilt.sh"

cd "$OUT"; find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
BIG=$(find . -type f -size +95M); [ -z "$BIG" ] || { echo "TOO BIG FOR GITHUB: $BIG"; exit 1; }
du -sh "$OUT"; echo "Ready. NEXT: ./scripts/verify_zip.sh"
