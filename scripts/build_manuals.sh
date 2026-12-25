#!/usr/bin/env bash
# AUTHOR SIDE (internet + Docker, 5-15 min). Renews the offline manuals in docs/manuals from their official sources.
#   ./scripts/build_manuals.sh
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); H=$ROOT/scripts/manuals OUT=$ROOT/docs/manuals
W=${WORK:-$(mktemp -d)}; mkdir -p "$W"; echo "working in $W"
get() { [ -d "$W/$1" ] || git clone -q --depth 1 -b jazzy "$2" "$W/$1"; }
get ros2 https://github.com/ros2/ros2_documentation.git & A=$!
get nav2 https://github.com/ros-navigation/docs.nav2.org.git & B=$!
get slam https://github.com/SteveMacenski/slam_toolbox.git & C=$!
wait $A; wait $B; wait $C
git -C "$W/ros2" checkout -q -- conf.py; cat "$H/ros2_conf_offline.py" >> "$W/ros2/conf.py"
git -C "$W/nav2" clean -fdxq docs                 # links left by an earlier build
cp "$H/nav2_offline.yml" "$W/nav2/offline.yml"
box() {   # name, extra apt packages, commands
  docker run --rm -v "$W:/w" -v "$H:/h:ro" -e U="$(id -u):$(id -g)" ubuntu:24.04 bash -c "set -e
    apt-get update -qq; apt-get install -qq -y --no-install-recommends python3-pip python3-pil git ca-certificates $2 >/dev/null
    pip() { for i in 1 2 3 4; do pip3 install -q --cache-dir /w/pip_cache --timeout 30 --retries 5 --break-system-packages \"\$@\" && return; done; return 1; }
    git config --global --add safe.directory '*'
    $3
    chown -R \$U /w/$1" > "$W/$1.log" 2>&1
}
box ros2 graphviz 'pip -r /w/ros2/requirements.txt -c /w/ros2/constraints.txt
    cd /w/ros2; rm -rf out; python3 -m sphinx -q -j 4 -b html -d /tmp/doctrees -c . source out; python3 /h/shrink.py out' & A=$!
box nav2 '' 'pip -r /w/nav2/requirements.txt
    cd /w/nav2; rm -rf out; mkdocs -q build -f offline.yml -d /w/nav2/out; python3 /h/shrink.py out' & B=$!
OK=1; wait $A || OK=0; wait $B || OK=0; tail -n 1 "$W/ros2.log" "$W/nav2.log"
[ $OK = 1 ] || { echo "FAILED, see $W/*.log"; exit 1; }
mkdir -p "$OUT/slam_toolbox"
rsync -a --delete "$W/ros2/out/" "$OUT/ros2/"; cp "$W/ros2/LICENSE" "$OUT/ros2/LICENSE"
rsync -a --delete "$W/nav2/out/" "$OUT/nav2/"; cp "$W/nav2/LICENSE" "$OUT/nav2/LICENSE"
cp "$W/slam/README.md" "$W/slam/LICENSE" "$OUT/slam_toolbox/"
cp "$H/index.html" "$OUT/index.html"
touch "$OUT/../COLCON_IGNORE"
{ echo "# Offline manuals: where they come from"
  echo "Built by scripts/build_manuals.sh. Changed for offline use: animations are still pictures, videos are links or"
  echo "removed, web statistics removed. The authors of the originals do not endorse this copy."
  echo
  echo "| Folder | Work, authors | Source and exact version | Licence |"
  echo "|---|---|---|---|"
  echo "| ros2 | ROS 2 Documentation: Jazzy, Open Robotics and contributors | https://github.com/ros2/ros2_documentation $(git -C "$W/ros2" rev-parse HEAD) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), ros2/LICENSE |"
  echo "| nav2 | Nav2 documentation, Open Navigation LLC and contributors | https://github.com/ros-navigation/docs.nav2.org $(git -C "$W/nav2" rev-parse HEAD) | Apache 2.0, nav2/LICENSE |"
  echo "| slam_toolbox | SLAM Toolbox README, Steve Macenski and contributors | https://github.com/SteveMacenski/slam_toolbox $(git -C "$W/slam" rev-parse HEAD) | LGPL 2.1, slam_toolbox/LICENSE |"
} > "$OUT/SOURCES.md"
du -sh "$OUT"/*
