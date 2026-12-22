# System tools

A few tools I use on my Arch / Hyprland setup. Volume, brightness, display switching, clipboard history and a focus timer.

Mostly little things I wanted a quick menu for.

## Pick what to install

From the checkout run `./install.sh --tui` (Python 3.10+ with curses). It reads your distro name, checks for required commands and shows unavailable tools. It doesn't install packages, upgrade the OS or edit shell startup files.

Move with `j/k` or arrows. Each tool has a short description above the list on narrow terminals or beside its name on wider ones. Space selects, `a` toggles all available, Enter reviews files and `y` installs. `q` cancels. Changed files get private backups. The menu protects an existing custom clipboard. Display Scale also installs Display Menu.

Select Zsh for Ctrl+X and scrollback, then use the printed `source` command. Full history needs tmux. The checks don't verify hardware or running audio services.

## Just the terminal tools

From the checkout in Zsh, with `nvim` on PATH:

```zsh
source ./optional/terminal.zsh
printf 'one\ntwo\n' | scrollback
```

- Ctrl+X edits your pending command in Neovim. Ctrl+X again saves it back to the prompt. Only shell Enter runs it. This takes over Zsh's Ctrl+X prefix.
- `scrollback` in a tmux pane opens its retained history. Elsewhere use `command | scrollback`. A pipe only sees that command's output. `y` uses Neovim's system clipboard provider where available.
- `clips` opens the bundled clipboard in the current terminal. It still needs Python and Wayland clipboard tools. Start `bin/clipboard-watch` separately to record copies. History is unencrypted.

For the newer [Oil Clipboard Stack](https://github.com/meanybeany420/oil-clipboard-stack), set `CLIPBOARD_STACK_DIR` to its absolute `.local/bin` directory and use that checkout's watcher instead. Don't run both watchers. For the native Ghostty shortcuts see [Ghostty scrollback](https://github.com/meanybeany420/ghostty-scrollback-nvim).

This doesn't run the installer or change your startup files. To keep it, source the module by absolute path at the end of `.zshrc`. Skip that step if you already have a custom Ctrl+X widget you want to keep.

## Install the desktop tools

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

- `rofi-launch apps`: one app list. `rofi-launch tools`: just the tools. Both use fuzzy matching, fzf-v2 sorting and Ctrl+j/k. I bind them to Alt+Space and Alt+R.
- `quick-audio` / `quick-brightness`: j/k adjust by one, d/u jump to the previous/next ten. Changes are immediate. Type a percentage and press Enter, or pass it on the command line. Audio allows 150% (can distort); brightness stops at 100%. Tab cycles backlights.
- `quick-links`: type `:new`, `:edit` or `:delete`. Links stay in your local config.
- `keybindings`: filter by app and search. Reads Hyprland, Ghostty and tmux config files on launch, not runtime overrides. Try `keybindings --app tmux --grep copy`.
- `docfinder`: find PDFs and HTML in Documents and Downloads. Add folders with `DOCFINDER_PATHS` (colon-separated). Uses `pdf-reader` if installed, otherwise your default viewer.
- `display-menu`: pick a display layout.
- `display-scale`: Tab or Shift+Tab to choose an active screen (mirrors use their source). Enter applies/saves, Esc cancels. Type `125` for 125%; whole numbers 50–300 snap to a compatible scale.
- `clipboard-watch`: record clipboard history while it's running. Start it yourself when you want it; don't run duplicate watchers.
- `clipboard-stack`: open history in a separate Ghostty/Neovim buffer (Super+V on my setup). Enter copies, `dd` deletes, `/` searches previews. Use `:pin`, `:unpin`, `:pause`, `:resume`, `:clear` or `:refresh`. History stays on disk and may contain private data. Clear keeps pins.
- `focus-mode 20`: start a 20-minute timer. `focus-mode stop` ends it.
- `system-tools-doctor`: check dependencies and installed files. Add `--session` for read-only desktop checks.

Each command has `--help`. You can also find the graphical tools in your application launcher.

## A few setup notes

These are Linux desktop tools. The menus need a working Wayland / Hyprland session, audio needs PipeWire and WirePlumber, and brightness needs a supported backlight with the right permissions. External brightness needs optional `ddcutil`, I²C permissions and DDC/CI support. Use a Rofi build with `fzf-v2` and Neovim 0.10 or newer.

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

`optional/` isn't installed automatically. The theme switcher expects my desktop-themes layout, with a `current` symlink. F2 toggles favourites and F3 restores the previous theme. The battery wrappers need a compatible BAT0, systemd and polkit. Review the helper before running: Undercharged can actively discharge to 80% while plugged in. Keep the `bin/` and `lib/` directories together.

## Checks

```sh
bash -n install.sh
bash -n bin/clipboard-watch
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

Tests use temporary homes and mock package/hardware commands; they don't upgrade your machine or test your physical displays.

MIT. See [LICENSE](LICENSE).
