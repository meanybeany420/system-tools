"""Display-scale tests; no real compositor or launcher is contacted."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class DisplayScaleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='display-scale-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        env = dict(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / 'config'),
                   XDG_STATE_HOME=str(self.home / 'state'), XDG_RUNTIME_DIR='')
        context = patch.dict(os.environ, env)
        context.start()
        self.addCleanup(context.stop)

    def load(self):
        loader = importlib.machinery.SourceFileLoader('display_scale_test', str(ROOT / 'bin/display-scale'))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        assert spec is not None
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module

    def test_snaps_every_percentage_to_clean_logical_pixels(self):
        tool = self.load()
        for width, height in ((1920, 1080), (2560, 1440), (3840, 2160),
                              (1600, 1000), (2256, 1504), (1366, 768)):
            monitor = dict(width=width, height=height)
            # Independently enumerate integer logical widths, not gcd divisors.
            import math
            import struct
            candidates = set()
            for logical in range(math.ceil(width / 3), width * 2 + 1):
                if height * logical % width:
                    continue
                factor = struct.unpack('f', struct.pack('f', width / logical))[0]
                if (width / factor).is_integer() and (height / factor).is_integer():
                    candidates.add(factor)
            for step in range(60, 361):
                factor = step / 120
                if (width / factor).is_integer() and (height / factor).is_integer():
                    candidates.add(factor)
            for percent in range(50, 301):
                scale = tool.nearest_scale(monitor, percent / 100)
                expected = min(candidates, key=lambda factor: (abs(factor - percent / 100), -factor))
                self.assertEqual(scale, expected, (monitor, percent))
                self.assertTrue(0.5 <= scale <= 3)
                self.assertTrue((width / scale).is_integer(), (monitor, percent, scale))
                self.assertTrue((height / scale).is_integer(), (monitor, percent, scale))
                # Simulate compositor float storage before both validation branches.
                actual = struct.unpack('f', struct.pack('f', scale))[0]
                zero = round(actual * 120) / 120
                direct = (width / actual).is_integer() and (height / actual).is_integer()
                grid = (width / zero).is_integer() and (height / zero).is_integer()
                self.assertTrue(direct or grid, (monitor, percent, actual))
        self.assertEqual(tool.nearest_scale(dict(width=1920, height=1080), .94), .9375)
        self.assertEqual(tool.nearest_scale(dict(width=1920, height=1080), 1.25), 1.25)
        with self.assertRaises(ValueError):
            tool.nearest_scale(dict(width=0, height=1080), 1)

    @staticmethod
    def snapshot():
        return [dict(name='eDP-7', id=3, width=1600, height=1000, scale=1.25,
                     x=0, y=0, transform=0, mirrorOf='none', disabled=False,
                     focused=False, availableModes=['1600x1000@60.00Hz']),
                dict(name='DP-4', id=9, width=1920, height=1080, scale=1,
                     x=1280, y=0, transform=0, mirrorOf='none', disabled=False,
                     focused=True, availableModes=['1920x1080@60.00Hz'])]

    def test_target_keeps_focused_output_and_resolves_mirrors(self):
        tool = self.load()
        a, b = self.snapshot()
        self.assertEqual(tool.target_monitor([a, b]), b)
        for source in (a['name'], a['id'], str(a['id'])):
            self.assertEqual(tool.target_monitor([a, dict(b, mirrorOf=source)]), a)
        self.assertEqual(tool.target_monitor([dict(a, disabled=True), b]), b)
        with self.assertRaises(ValueError):
            tool.target_monitor([dict(a, disabled=True), dict(b, disabled=True)])

    def test_one_input_only_box_cancel_and_invalid_are_read_only(self):
        from unittest.mock import Mock
        tool = self.load()
        for result in (Mock(returncode=1, stdout=''), Mock(returncode=0, stdout='125')):
            with patch.object(tool.display, 'monitors', return_value=self.snapshot()), \
                 patch.object(tool.subprocess, 'run', return_value=result) as run, \
                 patch.object(tool, 'change', create=True, return_value=0) as change:
                self.assertEqual(tool.dialog(), 0)
                self.assertEqual(run.call_count, 1)
                args = run.call_args.args[0]
                self.assertIn('-no-config', args)
                self.assertIn('-theme', args)
                self.assertIn('children: [ inputbar ]', args[args.index('-theme-str') + 1])
                self.assertEqual(run.call_args.kwargs['input'], '')
                if result.returncode:
                    change.assert_not_called()
                else:
                    self.assertEqual(change.call_args.args[1], 'DP-4')
                    self.assertEqual(change.call_args.args[2], 125)
        for value in ('1.25', '49', '301', '125%', '', '-50', '1e2', 'hello'):
            with self.subTest(value=value), \
                 patch.object(tool.display, 'monitors', return_value=self.snapshot()), \
                 patch.object(tool.subprocess, 'run', return_value=Mock(returncode=0, stdout=value)), \
                 patch.object(tool, 'change', create=True) as change:
                with self.assertRaisesRegex(ValueError, '50 to 300'):
                    tool.dialog()
                change.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])

    def prepare(self, tool):
        import json
        tool.display.MODULE.parent.mkdir(parents=True, exist_ok=True)
        tool.display.MODULE.write_text('-- fixture, never executed')
        settings: dict = dict(laptop='eDP-7', external='DP-4', laptop_scale=2, external_scale=1)
        tool.display.SETTINGS.write_text(json.dumps(settings))
        tool.display.PATH.write_text('left\n')  # stale saved layout must NOT win
        return settings

    def test_change_preserves_observed_layout_focus_and_other_settings(self):
        import copy
        import json
        tool = self.load()
        settings = self.prepare(tool)
        state = self.snapshot()
        state[0]['focused'], state[1]['focused'] = True, False
        applied = []

        def apply(mode, outputs):
            self.assertEqual(mode, 'right')
            self.assertEqual(outputs['laptop_scale'], 1.25)  # not stale override 2
            applied.append(copy.deepcopy(outputs))
            state[1]['scale'] = outputs['external_scale']
            return copy.deepcopy(state)

        with patch.object(tool.display, 'monitors', side_effect=lambda: copy.deepcopy(state)), \
             patch.object(tool.display, 'hypr', return_value='true') as hypr, \
             patch.object(tool.display, 'apply', side_effect=apply):
            self.assertEqual(tool.change(copy.deepcopy(state), 'DP-4', 125), 0)
        settings['external_scale'] = 1.25
        self.assertEqual(json.loads(tool.display.SETTINGS.read_text()), settings)
        self.assertEqual(tool.display.PATH.read_text(), 'left\n')
        self.assertEqual(len(applied), 1)
        self.assertIn(('dispatch', 'focusmonitor', state[0]['name']), [c.args for c in hypr.call_args_list])

    def test_apply_or_save_failure_restores_current_scales_and_settings(self):
        import copy
        tool = self.load()
        self.prepare(tool)
        original = tool.display.SETTINGS.read_bytes()
        for failure in ('apply', 'save', 'wrong-scale'):
            state = self.snapshot()
            calls = []

            def apply(mode, outputs):
                calls.append((mode, dict(outputs)))
                if len(calls) == 1 and failure == 'apply':
                    raise RuntimeError('mock apply failure')
                state[1]['scale'] = outputs['external_scale'] if failure != 'wrong-scale' or len(calls) > 1 else 1
                return copy.deepcopy(state)

            with self.subTest(failure=failure), \
                 patch.object(tool.display, 'monitors', side_effect=lambda: copy.deepcopy(state)), \
                 patch.object(tool.display, 'hypr', return_value='true'), \
                 patch.object(tool.display, 'apply', side_effect=apply), \
                 patch.object(tool, 'save_settings', side_effect=OSError('mock save failure')) as save:
                with self.assertRaisesRegex((RuntimeError, OSError), 'mock|scale'):
                    tool.change(copy.deepcopy(state), 'DP-4', 125)
                self.assertEqual([mode for mode, _ in calls], ['right', 'right'])
                self.assertEqual(calls[1][1]['external_scale'], 1)
                self.assertEqual(calls[1][1]['laptop_scale'], 1.25)
                self.assertEqual(tool.display.SETTINGS.read_bytes(), original)
                if failure != 'save':
                    save.assert_not_called()

    def test_changed_or_custom_layout_is_refused_before_apply(self):
        tool = self.load()
        self.prepare(tool)
        cases = [self.snapshot(), self.snapshot(), self.snapshot()]
        cases[0][1]['x'] = 100  # overlapping/custom geometry
        cases[1][0]['width'] = 800  # not preferred resolution
        cases[2][0]['transform'] = 1
        for current in cases:
            with self.subTest(current=current), \
                 patch.object(tool.display, 'monitors', return_value=current), \
                 patch.object(tool.display, 'apply') as apply:
                with self.assertRaises((RuntimeError, ValueError)):
                    tool.change(current, 'DP-4', 125)
                apply.assert_not_called()
        with patch.object(tool.display, 'monitors', return_value=[self.snapshot()[0]]), \
             patch.object(tool.display, 'apply') as apply:
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                tool.change(self.snapshot(), 'DP-4', 125)
            apply.assert_not_called()

    def test_main_opens_the_box_and_bad_arguments_do_not(self):
        tool = self.load()
        with patch.object(tool, 'dialog', return_value=0) as dialog:
            with patch.object(tool.sys, 'argv', ['display-scale']):
                self.assertEqual(tool.main(), 0)
                dialog.assert_called_once()
            dialog.reset_mock()
            with patch.object(tool.sys, 'argv', ['display-scale', '125']), patch.object(tool.sys, 'stderr'):
                self.assertEqual(tool.main(), 2)
                dialog.assert_not_called()

    def test_all_supported_layouts_keep_mode_when_scales_change(self):
        import copy
        import json
        tool = self.load()
        self.prepare(tool)
        a, b = self.snapshot()
        layouts = {
            'laptop': [dict(a, focused=True), dict(b, disabled=True, focused=False)],
            'external': [dict(a, disabled=True), dict(b, x=0)],
            'right': [a, b],
            'left': [dict(a, x=1920), dict(b, x=0)],
            'mirror': [dict(a, focused=True), dict(b, x=0, focused=False, mirrorOf=a['id'])],
        }
        for expected, initial in layouts.items():
            state = copy.deepcopy(initial)
            target = tool.target_monitor(state)['name']

            def apply(mode, outputs):
                self.assertEqual(mode, expected)
                for monitor in state:
                    role = 'laptop' if monitor['name'] == outputs['laptop'] else 'external'
                    monitor['scale'] = outputs[role + '_scale']
                if mode == 'right':
                    state[1]['x'] = round(state[0]['width'] / state[0]['scale'])
                if mode == 'left':
                    state[0]['x'] = round(state[1]['width'] / state[1]['scale'])
                return copy.deepcopy(state)

            with self.subTest(mode=expected), \
                 patch.object(tool.display, 'monitors', side_effect=lambda: copy.deepcopy(state)), \
                 patch.object(tool.display, 'hypr', return_value='true'), \
                 patch.object(tool.display, 'apply', side_effect=apply):
                self.assertEqual(tool.change(copy.deepcopy(state), target, 150), 0)
                saved = json.loads(tool.display.SETTINGS.read_text())
                role = 'laptop' if target == a['name'] else 'external'
                self.assertEqual(saved[role + '_scale'], tool.nearest_scale(next(m for m in state if m['name'] == target), 1.5))
                self.assertEqual(tool.display.PATH.read_text(), 'left\n')

    def test_real_atomic_save_failure_keeps_file_and_cleans_temporary(self):
        import copy
        tool = self.load()
        self.prepare(tool)
        original = tool.display.SETTINGS.read_bytes()
        state = self.snapshot()
        calls = []

        def apply(mode, outputs):
            calls.append(mode)
            state[1]['scale'] = outputs['external_scale']
            return copy.deepcopy(state)

        with patch.object(tool.display, 'monitors', side_effect=lambda: copy.deepcopy(state)), \
             patch.object(tool.display, 'hypr', return_value='true'), \
             patch.object(tool.display, 'apply', side_effect=apply), \
             patch.object(tool.os, 'replace', side_effect=OSError('disk failure')):
            with self.assertRaisesRegex(OSError, 'disk failure'):
                tool.change(copy.deepcopy(state), 'DP-4', 125)
        self.assertEqual(calls, ['right', 'right'])
        self.assertEqual(state[1]['scale'], 1)
        self.assertEqual(tool.display.SETTINGS.read_bytes(), original)
        self.assertEqual(list(tool.display.SETTINGS.parent.glob('.display-scale-*')), [])

    def test_empty_xdg_paths_and_first_use_save_only_target_role(self):
        import copy
        import json
        with patch.dict(os.environ, {k: '' for k in ('XDG_CONFIG_HOME', 'XDG_STATE_HOME', 'XDG_RUNTIME_DIR')}):
            tool = self.load()
            self.assertEqual(tool.display.SETTINGS, self.home / '.config/hypr/system-tools-displays.json')
            self.assertEqual(tool.display.RUNTIME, self.home / '.local/state/system-tools/runtime')
            tool.display.MODULE.parent.mkdir(parents=True)
            tool.display.MODULE.write_text('-- test fixture')
            state = [dict(self.snapshot()[0], focused=True)]

            def apply(mode, outputs):
                self.assertEqual(mode, 'laptop')
                state[0]['scale'] = outputs['laptop_scale']
                return copy.deepcopy(state)

            with patch.object(tool.display, 'monitors', side_effect=lambda: copy.deepcopy(state)), \
                 patch.object(tool.display, 'hypr', return_value='true'), \
                 patch.object(tool.display, 'apply', side_effect=apply):
                self.assertEqual(tool.change(copy.deepcopy(state), state[0]['name'], 150), 0)
            self.assertEqual(json.loads(tool.display.SETTINGS.read_text()), {'laptop_scale': state[0]['scale']})
            self.assertFalse(tool.display.PATH.exists())

    def test_help_without_desktop_or_writes(self):
        command = ROOT / 'bin/display-scale'
        self.assertTrue(command.is_file(), 'display-scale command is missing')
        result = subprocess.run(['python3', str(command), '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Usage:', result.stdout)
        self.assertEqual(list(self.home.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
