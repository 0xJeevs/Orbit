# Contributing

Follow the [installation guide](README.md#install) for Linux or macOS. Quit any running instance and use `./start.sh --windowed` to test the portable UI. Use `./start.sh` inside a Hyprland Lua session to test the overlay.

## Checks

```sh
python3 install.py --check
python3 -m unittest discover -s tests -p '*_test.py'
python3 tests/ui/windowed_gtk.py
python3 tests/ui/downloads_gtk.py
node tests/downloads_browser.cjs
python3 tests/ui/notes_gtk.py
python3 tests/ui/usage_gtk.py
# Linux desktop services
dbus-run-session -- python3 tests/ui/music_gtk.py
dbus-run-session -- python3 tests/ui/inbox_gtk.py
git diff --check
```

The installer tests run in temporary homes with a simulated compositor. The UI tests need a GTK display. For manual checks, verify click-through transparency, toolbar visibility, pinned panels while dragging, usage selection, notes, settings and terminal session continuity.

Keep personal data, credentials, logs, installation manifests and the original sprite download out of commits. Keep upstream licenses and attribution with bundled assets. See [sprite sources](assets/library/SOURCES.md) for the optional artwork tools.

Describe the change and its verification in your pull request.
