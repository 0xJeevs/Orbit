#!/bin/sh
# Compatibility with existing Hyprland autostart entries.
exec "$(dirname -- "$0")/start.sh" "$@"
