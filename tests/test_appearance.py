import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / '.local/bin' if (ROOT / '.local').exists() else ROOT / 'bin'


def load(name):
    loader = importlib.machinery.SourceFileLoader(name, str((BIN if name != 'theme-switch' else ROOT / 'optional/bin') / name))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class Appearance(unittest.TestCase):
    def test_tab(self):
        tool = load('display-scale')
        monitors = [dict(name=name, id=i, width=1000, height=800, scale=1, focused=i == 0)
                    for i, name in enumerate(['eDP-1', 'HDMI-A-1'])]
        with patch.object(tool.display, 'monitors', return_value=monitors), \
             patch.object(tool, 'capture_window', create=True, return_value={}), \
             patch.object(tool.subprocess, 'run', side_effect=[Mock(returncode=10), Mock(returncode=0, stdout='130')]), \
             patch.object(tool, 'change') as change:
            tool.dialog()
            self.assertEqual(change.call_args.args[1:3], ('HDMI-A-1', 130))

    def test_theme(self):
        tool = load('theme-switch')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ['one', 'two']:
                (root / name).mkdir()
                (root / name / 'ghostty.conf').write_text('background = #abc123\n')
            (root / 'current').symlink_to('one')
            tool.switch(root, 'two', Mock(), Mock())
            self.assertEqual((root / '.previous').read_text().strip(), 'one')
            with patch.object(tool, 'ROOT', root), patch.object(tool.subprocess, 'run', side_effect=[
                    Mock(returncode=10, stdout='1'), Mock(returncode=11, stdout='0')]) as run:
                self.assertEqual(tool.choose(), 'one')
                self.assertIn('#abc123', run.call_args.kwargs['input'])
                self.assertIn('★', run.call_args.kwargs['input'])
                self.assertEqual(tool.selected(root), 'two')
