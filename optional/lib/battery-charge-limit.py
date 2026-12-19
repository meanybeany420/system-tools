#!/usr/bin/env python3
"""Battery threshold control and bounded, systemd-supervised discharge."""
from pathlib import Path
import time
import fcntl
import os
import shlex
import signal
import subprocess
import sys

UNIT = 'battery-charge-limit-drain.service'
POWER = Path('/sys/class/power_supply')


def monitor(root=POWER, sleep=time.sleep):
    battery = root / 'BAT0'
    behaviour = battery / 'charge_behaviour'
    try:
        while (int((battery / 'capacity').read_text()) > 80
               and any(p.read_text().strip() == '1' for p in root.glob('*/online'))
               and (battery / 'charge_control_start_threshold').read_text().strip() == '75'
               and (battery / 'charge_control_end_threshold').read_text().strip() == '80'):
            behaviour.write_text('force-discharge\n')
            sleep(5)
    finally:
        behaviour.write_text('auto\n')


def apply(limit, root=POWER, run=subprocess.run):
    if limit not in (80, 100):
        raise ValueError('Only 80 or 100 is supported')
    battery = root / 'BAT0'
    behaviour = battery / 'charge_behaviour'
    # Stop synchronously before writing thresholds: the old worker must not
    # reset behaviour after a replacement worker has started.
    state = run(['systemctl', 'show', UNIT, '--property=LoadState', '--value'],
                check=True, capture_output=True, text=True)
    if getattr(state, 'stdout', '').strip() != 'not-found':
        run(['systemctl', 'stop', UNIT], check=True)
    supports_discharge = 'force-discharge' in behaviour.read_text().replace('[', '').replace(']', '').split()
    behaviour.write_text('auto\n')
    start_path = battery / 'charge_control_start_threshold'
    end_path = battery / 'charge_control_end_threshold'
    if limit == 80:
        start_path.write_text('75\n')
        end_path.write_text('80\n')
    else:
        end_path.write_text('100\n')
        start_path.write_text('95\n')
    expected = ('75', '80') if limit == 80 else ('95', '100')
    if (start_path.read_text().strip(), end_path.read_text().strip()) != expected:
        raise RuntimeError('Battery did not accept the requested thresholds')
    online = any(p.read_text().strip() == '1' for p in root.glob('*/online'))
    if limit == 80 and online and int((battery / 'capacity').read_text()) > 80:
        if not supports_discharge:
            raise RuntimeError('80% cap applied, but force-discharge is not supported')
        # Pass a snapshot, not a user-writable file path, to the root service.
        source = Path(__file__).read_text()
        cleanup = 'from pathlib import Path; Path(' + repr(str(behaviour)) + ').write_text("auto" + chr(10))'
        cleanup_command = shlex.join(['/usr/bin/python3', '-c', cleanup])
        run(['systemd-run', '--unit=' + UNIT, '--collect',
             '--service-type=exec', '--expand-environment=no',
             '--property=RuntimeMaxSec=6h', '--property=TimeoutStopSec=10s',
             '--property=Conflicts=sleep.target', '--property=Before=sleep.target',
             '--property=ExecStopPost=' + cleanup_command,
             '/usr/bin/python3', '-c', source, '--monitor'], check=True)
        # Type=exec confirms Python started, not that the controller accepted the mode.
        try:
            for _ in range(30):
                time.sleep(0.1)
                mode = behaviour.read_text().strip()
                if mode == 'force-discharge' or '[force-discharge]' in mode.split():
                    break
            else:
                raise RuntimeError('80% cap applied, but force-discharge was not confirmed. Check ' + UNIT)
        except (OSError, RuntimeError):
            # --collect may already have removed a failed worker.
            run(['systemctl', 'stop', UNIT], check=False)
            raise
        print('75/80% thresholds applied. Force-discharge selected; monitor checks every 5 seconds.')
    else:
        print(f'{expected[0]}/{expected[1]}% thresholds applied; normal charging behaviour restored.')
        if limit == 80 and not online:
            print('AC is disconnected. Run undercharged again after plugging in to actively drain to 80%.')


def main():
    if os.geteuid() != 0:
        raise PermissionError('This helper must be authenticated through pkexec')
    if sys.argv[1:] == ['--monitor']:
        def stop(_signum, _frame):
            raise SystemExit(0)
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        monitor()
    elif len(sys.argv) == 2 and sys.argv[1] in ('80', '100'):
        with open('/run/lock/battery-charge-limit.lock', 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            apply(int(sys.argv[1]))
    else:
        raise ValueError('Usage: battery-charge-limit.py {80|100}')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Battery mode failed: {error}', file=sys.stderr)
        sys.exit(1)
