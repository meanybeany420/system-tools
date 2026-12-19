import sys
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

BIN = Path(__file__).resolve().parents[1] / '.local/bin'
if not BIN.exists():
    BIN = BIN.parents[1] / "bin"
sys.path.insert(0, str(BIN))


class Levels(unittest.TestCase):
    def test_steps_and_entry(self):
        self.assertTrue((BIN / 'quick_levels.py').is_file())
        import quick_levels as q
        for current, expected in [(47, [46, 48, 40, 50]), (50, [49, 51, 40, 60]),
                                  (0, [0, 1, 0, 10]), (100, [99, 100, 90, 100])]:
            self.assertEqual([q.step(current, code, 100) for code in range(10, 14)], expected)
        self.assertEqual(q.number(' 150% ', 150), 150)
        self.assertEqual(q.number('0', 100), 0)
        for text in ['-1', '1.5', '101', '１２', '']:
            with self.assertRaises(ValueError):
                q.number(text, 100)

    def test_skip_unsupported_monitor(self):
        import quick_levels as q
        with patch.object(q.shutil, 'which', return_value='ddcutil'), patch.object(q, 'run', side_effect=[
                "Device 'panel'", '/dev/i2c-4 /dev/i2c-5', 'unsupported', 'VCP 10 C 50 100']):
            self.assertEqual([label for label, _ in q.devices(False)], ['Panel panel', 'Monitor i2c-5'])

    def test_simulated_devices(self):
        import quick_levels as q
        def output(*args):
            if 'get-volume' in args: return 'Volume: 0.47'
            if '--list' in args: return "Device 'panel' of class 'backlight':"
            if 'detect' in args: return 'I2C bus: /dev/i2c-8'
            if 'getvcp' in args: return 'VCP 10 C 100 200'
            return '100'
        for audio, codes, expected in [(True, [13, 0], ('wpctl', 'set-volume', '@DEFAULT_AUDIO_SINK@', '150%')),
                                       (False, [14, 12, 1], ('ddcutil', '--bus', '8', '--terse', 'setvcp', '10', '80'))]:
            with patch.object(q, 'run', side_effect=output) as commands, patch.object(q.shutil, 'which', return_value='ddcutil'), \
                 patch.object(q.subprocess, 'run', side_effect=[CompletedProcess([], c, '150') for c in codes]):
                q.control(audio, [], 'example.rasi')
                commands.assert_any_call(*expected)
