"""obilisim fork: devices --sync-once --commit (otomatik git turu) senaryoları."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "template/.claude/scripts"))

import beyin_v3_devices as devices


def git(cwd, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=env).stdout


class AutoGitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bare = self.tmp / "kasa.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.bare))
        seed = self.tmp / "seed"
        git(self.tmp, "clone", "-q", str(self.bare), str(seed))
        comp = seed / "🔮 850-Companion"
        comp.mkdir()
        (comp / "Last-Session.md").write_text("# Last Session\n\n## eski kart\n", encoding="utf-8")
        (seed / "not.md").write_text("satir 1\n", encoding="utf-8")
        (seed / ".gitattributes").write_text("\n".join(devices._UNION_RULES) + "\nreceipts/** -text\n", encoding="utf-8")
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "ilk")
        git(seed, "push", "-q", "origin", "HEAD:main")
        self.a, self.b = self._clone("a"), self._clone("b")

    def _clone(self, name):
        vault = self.tmp / name
        git(self.tmp, "clone", "-q", str(self.bare), str(vault))
        state = self.tmp / (name + "-state")
        state.mkdir()
        (state / devices.SETTINGS_FILE).write_text(json.dumps(
            {"schema": 1, "level": "computers", "phone_sync": None, "auto_git": True}), encoding="utf-8")
        return vault, state

    def run_sync(self, clone, name):
        os.environ["BEYIN_DEVICE_NAME"] = name
        try:
            return devices.sync_once(clone[0], clone[1], push=True, commit=True, sync_callback=lambda: None)
        finally:
            os.environ.pop("BEYIN_DEVICE_NAME", None)

    def test_settings_valid_and_enabled(self):
        self.assertTrue(devices.auto_enabled(self.a[1]))
        self.assertTrue(devices.auto_due(self.a[1], min_interval=60))
        self.assertFalse(devices.auto_due(self.a[1], min_interval=60))

    def test_auto_git_needs_computers(self):
        with self.assertRaises(devices.DevicesError):
            devices.normalize({"level": "solo", "auto_git": True}, self.a[1])
        self.assertFalse(devices.normalize({"level": "solo"}, self.a[1])["auto_git"])

    def test_parallel_cards_merge_by_union(self):
        last = "🔮 850-Companion/Last-Session.md"
        for clone, card in ((self.a, "a kart"), (self.b, "b kart")):
            path = clone[0] / last
            path.write_text(path.read_text(encoding="utf-8").replace("# Last Session\n\n", "# Last Session\n\n## " + card + "\n"),
                            encoding="utf-8")
        first = self.run_sync(self.a, "desktop")
        self.assertEqual(first["status"], "synced", first)
        self.assertEqual(first["committed"], 1)
        second = self.run_sync(self.b, "zenbook")
        self.assertEqual(second["status"], "synced", second)
        self.assertTrue(second["rebased"])
        third = self.run_sync(self.a, "desktop")
        self.assertIn(third["status"], ("synced", "up_to_date"), third)
        text = (self.a[0] / last).read_text(encoding="utf-8")
        self.assertIn("a kart", text)
        self.assertIn("b kart", text)
        log = git(self.a[0], "log", "--format=%an %s")
        self.assertIn("beyin@zenbook", log)
        self.assertIn("beyin@desktop", log)

    def test_conflict_is_rolled_back(self):
        (self.a[0] / "not.md").write_text("A degisti\n", encoding="utf-8")
        (self.b[0] / "not.md").write_text("B degisti\n", encoding="utf-8")
        self.assertEqual(self.run_sync(self.a, "desktop")["status"], "synced")
        result = self.run_sync(self.b, "zenbook")
        self.assertEqual(result["status"], "conflict")
        self.assertTrue(result["aborted"])
        # Ağaç temiz, yerel commit duruyor, rebase yarım değil.
        self.assertEqual(git(self.b[0], "status", "--porcelain"), "")
        self.assertFalse((self.b[0] / ".git" / "rebase-merge").exists())
        self.assertIn("B degisti", (self.b[0] / "not.md").read_text(encoding="utf-8"))

    def test_launch_files_are_not_committed(self):
        (self.a[0] / "kotu.py").write_text("print(1)\n", encoding="utf-8")
        (self.a[0] / "yeni-not.md").write_text("iyi\n", encoding="utf-8")
        result = self.run_sync(self.a, "desktop")
        self.assertEqual(result["status"], "synced", result)
        self.assertEqual(result["committed"], 1)
        self.assertEqual([s["path"] for s in result["skipped"]], ["kotu.py"])
        tracked = git(self.a[0], "ls-files")
        self.assertIn("yeni-not.md", tracked)
        self.assertNotIn("kotu.py", tracked)


if __name__ == "__main__":
    unittest.main()
