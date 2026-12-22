#!/usr/bin/env python3
"""Interactive, package-free selection for System Tools."""
import curses
import os
from pathlib import Path
import platform
import shutil
import sys

from install import ROOT, TOOLS, apply, desktop_files, xdg

# Commands to check, then extra files shared by the selected tools.
LEVELS = 'quick_levels.py quick-audio.rasi'
DISPLAY = 'system-tools.rasi system-tools-monitors.lua'
OPTIONS = {
    'terminal': ('zsh nvim', ''),
    'clipboard-stack': ('ghostty nvim wl-copy wl-paste flock', 'clipboard-ui.lua clipboard-watch'),
    'quick-audio': ('rofi wpctl', LEVELS),
    'quick-brightness': ('rofi brightnessctl', LEVELS),
    'quick-links': ('rofi xdg-open', ''),
    'docfinder': ('rofi xdg-open', ''),
    'keybindings': ('rofi', ''),
    'focus-mode': ('rofi notify-send', 'system-tools.rasi'),
    'display-menu': ('rofi hyprctl', DISPLAY),
    'display-scale': ('rofi hyprctl', 'display-menu ' + DISPLAY),
    'rofi-launch': ('rofi', ''),
    'system-tools-doctor': ('', ''),
}
LABELS = {**TOOLS, 'terminal': 'Zsh: Ctrl+X & scrollback', 'rofi-launch': 'Rofi launcher',
          'system-tools-doctor': 'System Tools doctor'}


DESCRIPTIONS = {
    'terminal': 'Edit prompts and search output',
    'clipboard-stack': 'Search and reuse copied items',
    'quick-audio': 'Adjust output volume',
    'quick-brightness': 'Adjust screen brightness',
    'quick-links': 'Save and open favourite links',
    'docfinder': 'Find PDF and HTML files',
    'keybindings': 'Look up keyboard shortcuts',
    'focus-mode': 'Start a focus timer',
    'display-menu': 'Switch monitor layouts',
    'display-scale': 'Change monitor scaling',
    'rofi-launch': 'Search apps and tools',
    'system-tools-doctor': 'Check dependencies and files',
}


def distro():
    try:
        info = platform.freedesktop_os_release()
    except (OSError, AttributeError):
        return platform.system() or 'Unknown OS'
    return info.get('PRETTY_NAME') or info.get('NAME') or info.get('ID') or 'Linux'


def missing(key):
    need = [cmd for cmd in OPTIONS[key][0].split() if not shutil.which(cmd)]
    if key.startswith('display-') and not os.getenv('HYPRLAND_INSTANCE_SIGNATURE'):
        need.append('Hyprland')
    if key == 'clipboard-stack':
        if not os.getenv('WAYLAND_DISPLAY'):
            need.append('Wayland')
        if not os.access('/usr/bin/nvim', os.X_OK):
            need.append('/usr/bin/nvim')
        # The standalone Oil version is newer than the bundled clipboard.
        for name in ('clipboard-stack', 'clipboard-ui.lua', 'clipboard-watch'):
            binary = Path.home() / '.local/bin' / name
            if binary.is_symlink() or (binary.is_file() and binary.read_bytes() != (ROOT / 'bin' / name).read_bytes()):
                need.insert(0, 'existing clipboard protected')
                break
    return need


def plan(chosen):
    names = set(chosen)
    for key in chosen:
        names.update(OPTIONS[key][1].split())
    files = desktop_files(names)
    if 'terminal' in chosen:
        data = xdg('XDG_DATA_HOME', str(Path.home() / '.local/share'))
        files.append((data / 'system-tools/terminal.zsh', (ROOT / 'optional/terminal.zsh').read_bytes(), 0o644))
    return files


def short_path(path, width):
    text = str(path)
    if path.is_relative_to(Path.home()):
        text = '~/' + str(path.relative_to(Path.home()))
    return text if len(text) <= width else '...' + text[-(width-3):]


def menu(screen):
    try:
        curses.curs_set(0)
    except curses.error:
        pass  # Some terminals cannot hide the cursor.
    keys = list(OPTIONS)
    blocked = {key: missing(key) for key in keys}
    available = {key for key in keys if not blocked[key]}
    chosen = set()
    cursor = offset = 0
    review = None
    system = distro()
    while True:
        height, width = screen.getmaxyx()
        screen.erase()

        def line(y, text, style=0):
            if y < height and width > 1:
                screen.addnstr(y, 0, text, width - 1, style)

        if height < 10 or width < 52:
            line(0, 'Resize to 52x10 or press q')
            if screen.getch() == ord('q'):
                return None
            continue
        line(0, ' SYSTEM TOOLS    /    ' + system, curses.A_BOLD)
        line(1, ' Local files only. No sudo, packages or shell edits.')
        rows = height - 7
        if review is None:
            wide = width >= 80
            line(2, ' ' + DESCRIPTIONS[keys[cursor]] if not wide else '', curses.A_BOLD)
            heading = f'{"DESCRIPTION":32} ' if wide else ''
            line(3, ' SELECT TOOLS                    ' + heading + 'CHECKS', curses.A_BOLD)
            start = max(0, cursor - rows + 1)
            for n, key in enumerate(keys[start:start + rows], start):
                mark = '-' if blocked[key] else 'x' if key in chosen else ' '
                status = ', '.join(blocked[key]) or 'OK'
                description = f'{DESCRIPTIONS[key]:32} ' if wide else ''
                line(4 + n - start, f' [{mark}] {LABELS[key]:27} {description}{status}',
                     curses.A_REVERSE if cursor == n else 0)
            line(height - 3, f' {len(chosen)} selected   [-] unavailable   {cursor+1}/{len(keys)}')
            line(height - 2, ' j/k move  Space toggle  a all  Enter review  q quit')
        else:
            line(3, f' REVIEW   {len(review)} files   Existing files backed up', curses.A_BOLD)
            for n, (path, _, _) in enumerate(review[offset:offset + rows]):
                action = 'exists' if os.path.lexists(path) else 'new'
                line(4 + n, f' {action:6}  {short_path(path, width - 10)}')
            line(height - 3, f' {offset+1}-{min(offset+rows,len(review))} of {len(review)}   j/k scroll')
            line(height - 2, ' y install   Esc back   q cancel', curses.A_BOLD)
        ch = screen.getch()
        if ch == ord('q'):
            return None
        delta = int(ch in (ord('j'), curses.KEY_DOWN)) - int(ch in (ord('k'), curses.KEY_UP))
        if review is not None:
            offset = max(0, min(offset + delta, len(review) - rows))
            if ch == 27:
                review = None
            elif ch == ord('y'):
                return review
        elif ch == 27:
            return None
        elif ch == ord('a'):
            chosen = set() if chosen == available else available.copy()
        elif ch == ord(' ') and keys[cursor] in available:
            chosen ^= {keys[cursor]}
        elif ch in (10, 13, curses.KEY_ENTER) and chosen:
            review, offset = plan(chosen), 0
        else:
            cursor = (cursor + delta) % len(keys)


if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit('Run --tui as a normal user in an interactive terminal.')
    try:
        files = curses.wrapper(menu)
        if files:
            apply(files)
            print('Installed. Commands live in ~/.local/bin. No watchers started.')
            for path, _, _ in files:
                if path.name == 'terminal.zsh':
                    import shlex
                    print('Enable in Zsh: source ' + shlex.quote(str(path)))
        else:
            print('Cancelled. Nothing installed.')
    except (OSError, ValueError, curses.error) as error:
        sys.exit(f'Installer: {error}')
