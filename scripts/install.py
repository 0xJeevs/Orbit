#!/usr/bin/env python3
"""Install or update Orbit for the current user on Hyprland."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from deploy import FLEA_FILES, check_destinations, deploy
from integration import APP, COMMAND, CONFIG, ROOT, block, hook_edits, hook_paths, installation, remove_block


def check_runtime():
    for asset in FLEA_FILES:
        if not (ROOT / asset).is_file():
            raise RuntimeError(f'Missing flea marker {asset}. Update your checkout and reinstall Orbit.')
    if not shutil.which('hyprctl'):
        raise RuntimeError('Missing hyprctl. Install Hyprland and start a session first.')
    # Use the same interpreter and layer-shell preload as the installed launcher.
    probe = subprocess.run(['python3', '-B', '-c', """
import sys
if sys.version_info < (3, 11):
    sys.exit("Orbit needs Python 3.11 or newer")
import cairo, gi, markdown_it
gi.require_version('Gtk', '4.0')
gi.require_version('Gtk4LayerShell', '1.0')
from gi.repository import Gtk, Gtk4LayerShell
from orbit import app, settings, settings_window
from pathlib import Path
for pet in settings.bundled_pets():
    for sheet in pet['spriteSheets'].values():
        path = Path(settings.sheet_path(sheet['sheet']))
        if not path.is_file():
            sys.exit(f'Missing sprite sheet {path}')
"""], cwd=ROOT, env={**os.environ, 'LD_PRELOAD': 'libgtk4-layer-shell.so.0',
                      'PYTHONPATH': str(ROOT / 'src'), 'PYTHONSAFEPATH': '1'}, capture_output=True, text=True)
    # The loader can ignore a missing preload and still exit successfully.
    preload_failed = 'libgtk4-layer-shell.so.0' in probe.stderr and 'cannot be preloaded' in probe.stderr
    if preload_failed or 'Namespace Gtk4LayerShell not available' in probe.stderr:
        raise RuntimeError(
            'GTK4 Layer Shell is missing or could not load. Orbit needs libgtk4-layer-shell.so.0 '
            'and Gtk4LayerShell-1.0.typelib.\n'
            'On Arch Linux, install or reinstall both with sudo pacman -S gtk4-layer-shell\n'
            'Then run python3 install.py --check as your normal user.'
        )
    if probe.returncode:
        raise RuntimeError('Check Python, PyGObject, Pycairo, GTK 4, gtk4-layer-shell and markdown-it-py.\n'
                           + probe.stderr.strip())
    probe = subprocess.run(['hyprctl', 'eval', 'assert(type(hl.window_rule)=="function")'],
                           capture_output=True, text=True, timeout=10)
    if probe.returncode or probe.stdout.strip() != 'ok':
        raise RuntimeError('Start a Hyprland session with the Lua API before installing Orbit.')
    if not all(shutil.which(tool) for tool in ('kitty', 'kitten')):
        print('Optional dependency missing. Install Kitty to use the Terminal button.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, help='Hyprland Lua configuration to integrate')
    parser.add_argument('--autostart', action=argparse.BooleanOptionalAction, help='Start Orbit on login')
    parser.add_argument('--no-start', action='store_true', help='Do not launch Orbit now')
    parser.add_argument('--hooks', action='store_true', help='Enable passive Claude Code and AGY hooks')
    parser.add_argument('--check', action='store_true', help='Check requirements without writing files')
    args = parser.parse_args()
    previous = installation()
    config = (args.config or Path(previous.get('config', CONFIG / 'hypr/hyprland.lua'))).expanduser().resolve()
    if not config.is_file():
        raise ValueError(f'Lua configuration not found at {config}. Pass --config /path/to/hyprland.lua.')
    check_runtime()
    check_destinations()
    text = remove_block(config.read_text())
    if text and not text.endswith('\n'):
        text += '\n'
    autostart = previous.get('autostart', True) if args.autostart is None else args.autostart
    edits = {config: text + block(autostart)}
    old_config = Path(previous.get('config', config))
    if old_config != config and old_config.is_file():
        edits[old_config] = remove_block(old_config.read_text())
    hooks = args.hooks or previous.get('hooks', False)
    record = {'root': str(APP), 'config': str(config), 'hooks': hooks, 'autostart': autostart}
    if hooks:
        claude, agy = hook_paths(previous)
        record.update(claude=str(claude), agy=str(agy))
        edits.update(hook_edits(previous, True))
    if args.check:
        print(f'Orbit dependencies and Hyprland Lua API available. Using {config}.')
        return
    deploy(record, edits, {config, old_config})
    print(f'Installed Orbit in {APP}. Launch it from the application menu or run {COMMAND}.')
    if hooks:
        print('Restart Claude and AGY to load hooks.')
    if not args.no_start:
        running = subprocess.run(['pgrep', '-u', str(os.getuid()), '-f', '^python3 -m orbit( |$)'],
                                 capture_output=True).returncode == 0
        if running:
            print('Orbit is running. Quit and reopen it to use the updated copy.')
        else:
            subprocess.Popen([str(COMMAND)], cwd=Path.home(), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, TypeError, AttributeError) as error:
        sys.exit(f'Could not install Orbit. {error}')
