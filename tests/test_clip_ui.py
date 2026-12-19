import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
STACK = ROOT / "bin/clipboard-stack"
if not STACK.exists():
    STACK = ROOT / ".local/bin/clipboard-stack"


class Clipboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(HOME=tmp.name, PATH=f"{tmp.name}:/usr/bin", TMPDIR=tmp.name,
                        XDG_CACHE_HOME=tmp.name, XDG_RUNTIME_DIR=tmp.name)
        self.db = self.home / "clipboard-stack/history.sqlite3"
        self.db.parent.mkdir()
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                       "digest TEXT UNIQUE, kind TEXT, content BLOB)")
            db.execute("INSERT INTO items (digest,kind,content) VALUES ('old','text',?)", (b"legacy",))
        db.close()
        self.stub("wl-copy", 'cat > "$HOME/copied"')
        self.stub("rofi", "exit 1")

    def stub(self, name, body):
        path = self.home / name
        path.write_text("#!/bin/sh\nset -eu\n" + body)
        path.chmod(0o700)

    def call(self, *args, data=b"", **env):
        return subprocess.check_output([STACK, *args], input=data, env=self.env | env,
                                       cwd=self.home, timeout=10)

    def editor(self, keys):
        if not Path("/usr/bin/nvim").exists():
            self.skipTest("Neovim unavailable")
        self.stub("ghostty", """while [ "$1" != -e ]; do shift; done
shift
test "$1" = /usr/bin/nvim
shift
exec /usr/bin/nvim --headless "$@" -c 'lua vim.api.nvim_feedkeys(vim.keycode(vim.env.KEYS), "xt", false)' -c 'qa!'
""")
        self.call(KEYS=keys)

    def test_editor(self):
        text = b"target\nsecond\tline\x1b[31m"
        self.call("store", "text", data=text)
        self.call("store", "image", data=b"image\x00")
        self.editor("Ggg/target<CR><CR>")
        self.assertEqual((self.home / "copied").read_bytes(), text)
        self.editor("jdd:pin<CR>:pause<CR>q")
        state = json.loads(self.call("ui"))
        self.assertTrue(state["paused"])
        self.assertEqual([i["label"] for i in state["items"]], ["legacy", "target ↵ second ⇥ line [31m"])
        self.editor(":resume<CR>:clear<CR>no<CR>q")
        self.assertEqual(len(json.loads(self.call("ui"))["items"]), 2)
        self.editor(":clear<CR>yes<CR>:unpin<CR>q")
        state = json.loads(self.call("ui"))
        self.assertFalse(state["paused"])
        self.assertEqual(len(state["items"]), 1)
        self.assertFalse(state["items"][0]["pinned"])

    def test_help_and_empty_cache(self):
        self.assertIn(b"store", self.call("--help"))
        self.call("store", "text", data=b"sample", XDG_CACHE_HOME="")
        self.assertTrue((self.home / ".cache/clipboard-stack/history.sqlite3").exists())

    def test_pin_survives_recopy(self):
        image = b"image\x00bytes"
        self.call("store", "image", data=image)
        self.editor(":pin<CR><CR>")
        self.assertEqual((self.home / "copied").read_bytes(), image)
        rows = json.loads(self.call("ui"))["items"]
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]["pinned"])
        self.assertGreater(rows[0]["id"], 2)

    def test_history(self):
        def state(*args):
            return json.loads(self.call("ui", *args))

        self.assertEqual(state()["items"][0]["label"], "legacy")
        state("pin", "1")
        for i in range(12):
            self.call("store", "text", data=str(i).encode())
        self.assertEqual(len(state()["items"]), 11)
        self.assertTrue(state()["items"][0]["pinned"])
        self.assertTrue(state("pause")["paused"])
        self.call("store", "text", data=b"paused")
        state("resume")
        for flag in ("sensitive", "nil", "clear"):
            self.call("store", "text", data=b"private", CLIPBOARD_STATE=flag)
        self.assertEqual(state()["items"][1]["label"], "11")
        self.assertEqual(state("unpin", "1")["items"][0]["label"], "legacy")


if __name__ == "__main__":
    unittest.main()