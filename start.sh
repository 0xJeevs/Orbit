#!/bin/sh
# Resolve the per-user command symlink before locating the application.
set -eu
here=$(dirname -- "$(readlink -f -- "$0")")
export PYTHONDONTWRITEBYTECODE=1
case "${1:-}" in
    --uninstall) shift; exec python3 "$here/uninstall.py" "$@" ;;
    --check) exec python3 "$here/install.py" "$@" ;;
    --help|-h)
        echo 'Usage: orbit [--check | --uninstall | --help]'
        echo 'Launch Orbit or toggle its visibility. Use --check to verify dependencies.'
        exit 0 ;;
esac
if [ -z "${WAYLAND_DISPLAY:-}" ]; then
    echo 'Start Orbit inside a Hyprland Wayland session.' >&2
    exit 1
fi
# Load layer-shell before libwayland-client. Keep the working directory off sys.path.
export LD_PRELOAD="libgtk4-layer-shell.so.0${LD_PRELOAD:+:$LD_PRELOAD}"
export PYTHONPATH="$here/src${PYTHONPATH:+:$PYTHONPATH}"
export GDK_BACKEND=wayland
export PYTHONSAFEPATH=1
exec python3 -m orbit "$@"
