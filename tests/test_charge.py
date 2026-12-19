import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from shutil import which
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / '.local' if (ROOT / '.local').exists() else ROOT / 'optional'
spec = importlib.util.spec_from_file_location('charge', LOCAL / 'lib/battery-charge-limit.py')
assert spec and spec.loader
charge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(charge)


class Launch(unittest.TestCase):
    def test_desktop_authentication(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('bash', 'dirname', 'readlink'):
                executable = which(name)
                assert executable
                (Path(tmp) / name).symlink_to(executable)
            for name, body in {
                'pgrep': 'exit "$absent"',
                'systemctl': 'echo "$*" >> "$log"',
                'sleep': 'echo waiting >> "$log"',
                'pkexec': 'echo "$*" >> "$log"; exit "$result"',
                'notify-send': 'echo "$*" >> "$log"',
            }.items():
                cmd = Path(tmp) / name
                cmd.write_text('#!/bin/sh\n' + body + '\n')
                cmd.chmod(0o700)
            log = Path(tmp) / 'calls'
            for name, limit, absent, result in [('undercharged', '80', '1', '0'),
                                                ('overcharged', '100', '0', '126'),
                                                ('undercharged', '80', '0', '127')]:
                log.write_text('')
                p = subprocess.run([LOCAL / 'bin' / name], stdin=subprocess.DEVNULL,
                                   capture_output=True, text=True,
                                   env=dict(PATH=tmp, log=str(log), absent=absent,
                                            result=result, XDG_CURRENT_DESKTOP='Hyprland'))
                calls = log.read_text().splitlines()
                if absent == '1':
                    self.assertEqual(calls.pop(0), '--user start hyprpolkitagent.service')
                    self.assertEqual(calls.pop(0), 'waiting')
                self.assertTrue(calls[0].startswith('/usr/bin/python3 '))
                self.assertTrue(calls[0].endswith('battery-charge-limit.py ' + limit))
                self.assertEqual(p.returncode == 0, result == '0')
                if result == '126':
                    self.assertIn('cancelled', calls[-1].lower())
                elif result == '127':
                    self.assertIn('terminal', calls[-1])


class Battery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bat = self.root / 'BAT0'
        self.bat.mkdir()
        (self.root / 'AC').mkdir()
        (self.root / 'AC/online').write_text('1')
        (self.bat / 'capacity').write_text('100')
        self.mode = self.bat / 'charge_behaviour'
        self.mode.write_text('[auto] inhibit-charge force-discharge')
        self.start = self.bat / 'charge_control_start_threshold'
        self.end = self.bat / 'charge_control_end_threshold'
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, 'not-found'))

    def test_worker_start_alone_does_not_prove_discharge(self):
        with patch.object(charge.time, 'sleep'), self.assertRaisesRegex(RuntimeError, '80% cap'):
            charge.apply(80, self.root, self.runner)
        self.runner.assert_called_with(['systemctl', 'stop', charge.UNIT], check=False)
        self.assertEqual(self.mode.read_text().strip(), 'auto')

    def test_readback_error_stops_worker(self):
        with patch.object(charge.time, 'sleep', lambda _: self.mode.unlink()), self.assertRaises(OSError):
            charge.apply(80, self.root, self.runner)
        self.runner.assert_called_with(['systemctl', 'stop', charge.UNIT], check=False)

    def test_supervised_discharge_and_cutoff(self):
        def activate(_):
            self.mode.write_text('auto inhibit-charge [force-discharge]')
        with patch.object(charge.time, 'sleep', activate):
            charge.apply(80, self.root, self.runner)
        command = self.runner.call_args.args[0]
        self.assertEqual(command[0], 'systemd-run')
        for option in ('RuntimeMaxSec=6h', 'Conflicts=sleep.target', 'Before=sleep.target'):
            self.assertIn('--property=' + option, command)
        self.assertTrue(any(x.startswith('--property=ExecStopPost=') for x in command))
        self.assertEqual((self.start.read_text(), self.end.read_text()), ('75\n', '80\n'))

        def tick(seconds):
            self.assertEqual(seconds, 5)
            self.assertEqual(self.mode.read_text().strip(), 'force-discharge')
            (self.bat / 'capacity').write_text('80')
        charge.monitor(self.root, tick)
        self.assertEqual(self.mode.read_text().strip(), 'auto')

    def test_overcharged_stops_worker(self):
        self.runner.return_value.stdout = 'loaded'
        charge.apply(100, self.root, self.runner)
        self.runner.assert_called_with(['systemctl', 'stop', charge.UNIT], check=True)
        self.assertEqual((self.start.read_text(), self.end.read_text()), ('95\n', '100\n'))
        self.assertEqual(self.mode.read_text().strip(), 'auto')
