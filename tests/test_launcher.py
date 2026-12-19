import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / ('.local/bin' if (ROOT / '.local/bin').exists() else 'bin')


class Launcher(unittest.TestCase):
    def test_modes(self):
        with tempfile.TemporaryDirectory() as d:
            mock = Path(d) / 'rofi'
            mock.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 1\n')
            mock.chmod(0o755)
            for mode in ['apps', 'tools']:
                p = subprocess.run([BIN / 'rofi-launch', mode], text=True, capture_output=True,
                                   env=dict(os.environ, PATH=d + ':' + os.environ['PATH']))
                args = p.stdout.splitlines()
                self.assertIn('fzf-v2', args)
                self.assertIn('drun', args)
                self.assertIn('Down,Control+n,Control+j', args)
                self.assertEqual('-drun-categories' in args, mode == 'tools')
                if mode == 'tools':
                    self.assertEqual(args[args.index('-drun-categories')+1], 'X-RofiTools')