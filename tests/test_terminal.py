import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('zsh'), 'optional Zsh integration')
class Terminal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(HOME=tmp.name, TMPDIR=tmp.name, PATH=f'{tmp.name}:/usr/bin')
        fake = self.home / 'nvim'
        fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/args"\ncat > "$HOME/input"\n')
        fake.chmod(0o700)

    def shell(self, command, **env):
        return subprocess.run(['zsh', '-fc', 'source optional/terminal.zsh || exit 2; ' + command],
                              cwd=ROOT, env=self.env | env, input=b'', capture_output=True, timeout=5)

    def test_pipe_and_prompt(self):
        result = self.shell("bindkey '^x'; printf 'example' | scrollback")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b'edit-command-line', result.stdout)
        self.assertEqual((self.home / 'input').read_bytes(), b'example')
        self.assertIn('nomodeline', (self.home / 'args').read_text())

    def test_clipboard_in_place(self):
        result = self.shell('clips')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(ROOT / 'bin/clipboard-ui.lua'), (self.home / 'args').read_text())

    def test_tmux_targets_originating_pane(self):
        fake = self.home / 'tmux'
        fake.write_text('#!/bin/sh\ntest "$*" = "capture-pane -p -S - -t %7" || exit 2\nprintf retained\n')
        fake.chmod(0o700)
        result = self.shell('scrollback --tmux', TMUX='fixture', TMUX_PANE='%7')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.home / 'input').read_bytes(), b'retained')
        self.assertNotEqual(self.shell('scrollback --tmux').returncode, 0)
