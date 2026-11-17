# System tools

A few tools I use on my Arch / Hyprland setup. Volume, brightness, display switching, clipboard history and a focus timer.

Mostly little things I wanted a quick menu for.

## Install

```sh
git clone https://github.com/meanybeany420/system-tools.git
cd system-tools
./install.sh --dry-run
./install.sh
```

Run it as your normal user, not with `sudo`. The default install runs `sudo pacman -Syu --needed`, so it includes a full system upgrade. Check the package transaction before accepting, especially any audio-package conflicts.

Already have the dependencies in `packages/arch.txt`? Use `./install.sh --skip-packages` instead.

Commands go in `~/.local/bin`, with themes and launcher entries in your XDG directories. The installer backs up files it replaces and prints the location. It adds a Bash PATH block, but leaves your global rofi and Hyprland configs alone. Open a new Bash terminal afterwards.

## Use them

- `quick-audio` / `quick-brightness`: open a rofi prompt, or pass a number from 0 to 100.
- `display-menu`: pick a display layout.
- `display-scale`: one percentage box for the focused screen (mirrors use their source). Enter applies/saves, Esc cancels. Type `125` for 125%; whole numbers 50–300 snap to a compatible scale.
- `clipboard-watch`: record clipboard history while it's running. Start it yourself when you want it; don't run duplicate watchers.
- `clipboard-stack`: open that history. It stays local, but can still contain private stuff.
- `focus-mode 20`: start a 20-minute timer. `focus-mode stop` ends it.
- `system-tools-doctor`: check dependencies and installed files. Add `--session` for read-only desktop checks.

Each command has `--help`. You can also find the graphical tools in your application launcher.

## A few setup notes

These are Linux desktop tools. The menus need a working Wayland / Hyprland session, audio needs PipeWire and WirePlumber, and brightness needs a supported backlight with the right permissions. External-monitor brightness isn't supported.

Display tools need Hyprland 0.57+ with Lua config. They use preferred modes and handle one primary panel and at most one external output, not rotated, flipped or virtual outputs. Scale changes keep the current supported layout and save just that screen's role scale in the settings below; custom layouts are left alone. Run `display-menu` again after hotplug or a config reload.

For connector or scale overrides, create `~/.config/hypr/system-tools-displays.json` (under `$XDG_CONFIG_HOME` if set):

```json
{"laptop":"eDP-2","external":"DP-3","laptop_scale":2,"external_scale":1}
```

Use your own connector names. On a desktop, `laptop` means the primary/recovery output. Scales accept `"auto"` or 0.5 to 4; without overrides the helper reuses reported scales.

The focus timer works without Waybar. For optional mako notification silencing, add this to your mako config and reload it:

```ini
[mode=focus-timer]
invisible=1
```

Nothing starts automatically during installation. After pulling updates, rerun the installer. Keep clipboard data, logs and machine-specific settings out of Git.

## Checks

```sh
bash -n install.sh
bash -n bin/clipboard-watch
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Tests use temporary homes and mock package/hardware commands; they don't upgrade your machine or test your physical displays.

MIT. See [LICENSE](LICENSE).
