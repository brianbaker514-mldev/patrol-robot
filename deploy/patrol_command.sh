#!/usr/bin/env bash
# Installed as /usr/local/bin/patrol on Ubuntu 22 and Raspberry Pi OS.
#   patrol                      opens a terminal in which all ROS commands of the guides work (leave it with: exit)
#   patrol ros2 topic list      runs one command
exec sudo DISPLAY="${DISPLAY:-}" XAUTHORITY="${XAUTHORITY:-}" XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-}" \
  LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-}" /opt/patrol/enter "$(id -un)" "$@"
