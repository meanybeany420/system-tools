import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import install_tui as tui


class Menu(unittest.TestCase):
    def test_every_tool_has_a_short_description(self):
        self.assertEqual(set(tui.DESCRIPTIONS), set(tui.OPTIONS))
        for text in tui.DESCRIPTIONS.values():
            self.assertTrue(0 < len(text.strip()) <= 32)

    def test_distro(self):
        for name in ['Arch Linux', 'Ubuntu 24.04 LTS', 'Fedora Linux']:
            with patch('platform.freedesktop_os_release', return_value={'PRETTY_NAME': name}):
                self.assertEqual(tui.distro(), name)
        with patch('platform.freedesktop_os_release', side_effect=OSError):
            self.assertIn('Linux', tui.distro())

    def test_missing(self):
        with patch('shutil.which', return_value=None):
            self.assertIn('wpctl', tui.missing('quick-audio'))
        with patch.dict(os.environ, {}, clear=True):
            self.assertIn('Hyprland', tui.missing('display-menu'))

    def test_review_keeps_filename_visible(self):
        self.assertTrue(tui.short_path(Path('/' + 'long/' * 40 + 'terminal.zsh'), 39).endswith('terminal.zsh'))

    def test_existing_clipboard_protected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'HOME': tmp}, clear=True):
            other = Path(tmp) / '.local/bin/clipboard-watch'
            other.parent.mkdir(parents=True)
            other.write_text('custom watcher')
            self.assertIn('existing clipboard protected', tui.missing('clipboard-stack'))

    def test_selective_install(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'HOME': tmp}, clear=True):
            home = Path(tmp)
            files = tui.plan({'quick-audio', 'terminal'})
            self.assertFalse(list(home.iterdir()))
            tui.apply(files)
            self.assertTrue((home / '.local/bin/quick_levels.py').exists())
            self.assertTrue((home / '.config/rofi/quick-audio.rasi').exists())
            self.assertTrue((home / '.local/share/applications/system-tools-quick-audio.desktop').exists())
            self.assertTrue((home / '.local/share/system-tools/terminal.zsh').exists())
            self.assertFalse((home / '.local/bin/quick-brightness').exists())
            self.assertFalse((home / '.bashrc').exists())
            self.assertFalse((home / '.zshrc').exists())
            self.assertFalse((home / '.local/bin/clipboard-stack').exists())

    def test_no_package_fallback(self):
        for args in (['--tui'], ['--tui', '--dry-run']):
            proc = subprocess.run(['./install.sh', *args], stdin=subprocess.DEVNULL,
                                  capture_output=True, cwd=tui.ROOT, timeout=5)
            self.assertNotEqual(proc.returncode, 0)
            self.assertNotIn(b'FULL SYSTEM UPGRADE', proc.stdout)
