import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BIN = Path(__file__).resolve().parents[1] / ".local/bin"
if not BIN.exists():
    BIN = BIN.parents[1] / "bin"


class Pickers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(HOME=tmp.name, PATH=tmp.name, XDG_CONFIG_HOME=str(self.home / "cfg"))
        (self.home / "python3").symlink_to(sys.executable)
        self.log = self.home / "log"
        for tool in ("rofi", "pdf-reader", "xdg-open", "browser"):
            path = self.home / tool
            path.write_text(r'''#!/usr/bin/env python3
from pathlib import Path
import sys

tool = Path(sys.argv[0]).name
if tool == "rofi":
    with open("menu", "a") as f:
        print(*sys.argv[1:], file=f)
        print(sys.stdin.read(), file=f)
    replies = Path("replies")
    lines = replies.read_text().splitlines()
    if not lines:
        sys.exit(1)
    print(lines.pop(0))
    replies.write_text("\n".join(lines))
else:
    with open("log", "a") as f:
        print(f"{tool}:{sys.argv[1]}", file=f)
''')
            path.chmod(0o700)

    def launch(self, tool, *answers, args=(), ok=True):
        self.assertTrue((BIN / tool).exists(), tool)
        (self.home / "replies").write_text("".join(a + "\n" for a in answers))
        menu = self.home / "menu"
        menu.write_text("")
        result = subprocess.run([BIN / tool, *args], env=self.env, cwd=self.home,
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        if "-dmenu" in menu.read_text():
            flags = menu.read_text()
            self.assertIn("-kb-row-down Down,Control+n,Control+j", flags)
            self.assertIn("-kb-row-up Up,Control+p,Control+k", flags)
            self.assertIn("-kb-remove-to-eol", flags)
            self.assertIn("-kb-accept-entry Control+m,Return,KP_Enter", flags)
        return result.stdout

    def test_links(self):
        self.env["QUICK_LINKS_SEED"] = "https://example.org"
        launch = lambda *answers, **kw: self.launch("quick-links", *answers, **kw)
        launch(":new", "Docs", "https://example.com")
        data = self.home / "cfg/rofi-tools/quick-links.json"
        self.assertEqual(data.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(json.loads(data.read_text())), 2)
        launch(":edit", "Docs", "Help", "https://example.com/help")
        launch("Help")
        self.assertEqual(self.log.read_text(), "xdg-open:https://example.com/help\n")
        before = data.read_bytes()
        launch(":delete", "Help", "Cancel")
        launch(":edit", "Help", "Oops")
        launch(":new", "Help", "https://example.net", ok=False)
        launch(":new", "Bad", "file:///tmp", ok=False)
        self.assertEqual(before, data.read_bytes())
        launch(":delete", "Help", "Delete")
        self.assertEqual(list(json.loads(data.read_text()).values()), ["https://example.org"])
        data.write_text("broken")
        launch(":new", "Test", "https://example.com", ok=False)
        self.assertEqual(data.read_text(), "broken")


    def test_documents(self):
        self.env.update(DOCFINDER_PATHS="~/Other Files", BROWSER="browser")
        pdf = self.home / "Documents/sub/a.PDF"
        html = self.home / "Downloads/b #.html"
        extra = self.home / "Other Files/c.htm"
        for path in (pdf, html, extra, self.home / "Downloads/hidden.txt"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.launch("docfinder", "0")
        menu = (self.home / "menu").read_text()
        self.assertNotIn("hidden.txt", menu)
        for path in (pdf, html, extra):
            self.assertIn(path.name, menu)
        (self.home / "pdf-reader").unlink()
        self.launch("docfinder", "0")
        self.launch("docfinder", "1")
        self.assertEqual(self.log.read_text().splitlines(),
                         [f"pdf-reader:{pdf}", f"xdg-open:{pdf}", f"browser:{html.as_uri()}"])


    def test_keys(self):
        cfg = self.home / "cfg"
        for folder in ("hypr", "tmux", "ghostty"):
            (cfg / folder).mkdir(parents=True)
        (cfg / "hypr/keys.lua").write_text('''-- hl.bind("unused", ignored)
local mainMod = "SUPER"
local bind = hl.bind(mainMod .. " + X", hl.dsp.exec_cmd("example")) -- open
hl.bind(
    "XF86AudioMute",
    hl.dsp.exec_cmd("mute"),
    { locked = true }
)
''')
        (self.home / ".tmux.conf").write_text("bind -n F6 new-window")
        (cfg / "tmux/tmux.conf").write_text("bind-key -r h select-pane -L")
        ghost = cfg / "ghostty/config.ghostty"
        ghost.write_text("# keybind = unused\nkeybind = ctrl+s=save")
        keys = lambda *args: self.launch("keybindings", args=args)
        rows = keys("--list")
        self.assertEqual(len(rows.splitlines()), 5)
        for token in ("SUPER + X", "XF86AudioMute", "mute", "new-window", "ctrl+s"):
            self.assertIn(token, rows)
        self.assertNotIn("unused", rows)
        self.assertIn("select-pane", keys("--app", "tmux", "--grep", "SELECT"))
        self.assertNotIn("select-pane", keys("--app", "ghostty", "--grep", "select"))
        ghost.write_text("keybind = ctrl+y=paste")
        self.launch("keybindings", "Ghostty")
        menu = (self.home / "menu").read_text()
        self.assertIn("ctrl+y", menu)
        self.assertNotIn("ctrl+s", menu)
        self.assertNotIn("new-window", menu)


if __name__ == "__main__":
    unittest.main()
