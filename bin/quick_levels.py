"""Shared Rofi level controls. Adjustments apply immediately; Esc closes."""
import re
import shutil
import subprocess


def number(text, limit):
    value = text.strip().removesuffix('%').strip()
    if not re.fullmatch('[0-9]{1,3}', value) or int(value) > limit:
        raise ValueError(f'Enter 0–{limit}')
    return int(value)


def step(value, code, limit):
    target = (value - 1, value + 1, (value - 1) // 10 * 10, (value // 10 + 1) * 10)[code - 10]
    return max(0, min(limit, target))


def run(*args):
    result = subprocess.run(args, text=True, capture_output=True, timeout=6)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f'{args[0]} failed')
    return result.stdout.strip()


def devices(audio):
    if audio:
        return [('Volume', ['wpctl'])]
    panels = [('Panel ' + name, ['brightnessctl', '--class=backlight', '--device', name])
              for name in re.findall(r"Device '([^']+)'", run('brightnessctl', '--class=backlight', '--list'))]
    if shutil.which('ddcutil'):
        try:
            buses = re.findall(r'/dev/i2c-([0-9]+)', run('ddcutil', 'detect', '--brief'))
            for bus in dict.fromkeys(buses):
                cmd = ['ddcutil', '--bus', bus, '--terse']
                try:
                    read_level(cmd)
                except (ValueError, RuntimeError, subprocess.TimeoutExpired):
                    continue
                panels.append(('Monitor i2c-' + bus, cmd))
        except (RuntimeError, subprocess.TimeoutExpired):
            if not panels:
                raise
    return panels or [('Panel', ['brightnessctl', '--class=backlight'])]


def read_level(cmd):
    if cmd[0] == 'wpctl':
        output = run(*cmd, 'get-volume', '@DEFAULT_AUDIO_SINK@')
        match = re.search(r'Volume:\s*([0-9.]+)', output)
        if not match:
            raise ValueError('Cannot read audio volume')
        return round(float(match[1]) * 100), 100, ' muted' if '[MUTED]' in output else ''
    if cmd[0] == 'ddcutil':
        match = re.search(r'\bC\s+(\d+)\s+(\d+)', run(*cmd, 'getvcp', '10'))
        if not match:
            raise ValueError('Cannot read monitor luminance')
        raw, maximum = map(int, match.groups())
    else:
        raw, maximum = int(run(*cmd, 'get')), int(run(*cmd, 'max'))
    if maximum <= 0:
        raise ValueError('Invalid brightness range')
    return round(raw * 100 / maximum), maximum, ''


def apply(cmd, value, maximum=100):
    if cmd[0] == 'wpctl':
        run(*cmd, 'set-volume', '@DEFAULT_AUDIO_SINK@', f'{value}%')
        if value:
            run(*cmd, 'set-mute', '@DEFAULT_AUDIO_SINK@', '0')
    elif cmd[0] == 'ddcutil':
        run(*cmd, 'setvcp', '10', str(round(value * maximum / 100)))
    else:
        run(*cmd, 'set', f'{value}%')


def control(audio, args, theme):
    limit = 150 if audio else 100
    usage = f'Usage: quick-{"audio" if audio else "brightness"} [0–{limit}]'
    if args in (['-h'], ['--help']):
        print(usage + '\nj/k: ±1, d/u: previous/next ten, Tab: cycle backlights. Esc closes.')
        return
    if len(args) > 1:
        raise ValueError(usage)
    if args:
        return apply(['wpctl'] if audio else ['brightnessctl', '--class=backlight'], number(args[0], limit))
    choices = devices(audio)
    index, warning = 0, ''
    while True:
        label, cmd = choices[index]
        current, maximum, suffix = read_level(cmd)
        hint = warning or f'{label} {current}%{suffix} · 0–{limit}'
        hint = re.sub(r'[^\w .%·–:-]', ' ', hint)
        result = subprocess.run(['rofi', '-no-config', '-theme', str(theme), '-dmenu', '-p', '',
            '-theme-str', 'window { width: 480px; } entry { placeholder: "' + hint + '"; }',
            '-kb-element-next', '', '-kb-custom-1', 'j', '-kb-custom-2', 'k',
            '-kb-custom-3', 'd', '-kb-custom-4', 'u', '-kb-custom-5', 'Tab'],
            input='', text=True, capture_output=True)
        code, warning = result.returncode, ''
        if code == 1:
            return
        if code == 14:
            index = (index + 1) % len(choices)
        elif 10 <= code <= 13:
            apply(cmd, step(current, code, limit), maximum)
        elif code == 0:
            try:
                value = number(result.stdout, limit)
            except ValueError as error:
                warning = str(error)
                continue
            return apply(cmd, value, maximum)
        else:
            raise RuntimeError(result.stderr.strip() or 'Rofi failed')
