import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Batch(unittest.TestCase):
    def test_reverse_order_repeat_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cmd = [sys.executable, str(ROOT / "convert.py"), str(ROOT / "examples/demo.enex"),
                   "--out", tmp, "--limit", "1"]
            subprocess.run(cmd, check=True)
            note, = (root / "raw").glob("*.md")
            text = note.read_text(encoding="utf-8")
            self.assertLess(text.index(".png"), text.index(".gif"))
            self.assertEqual(text.count(".png"), 2)
            self.assertEqual(len(list((root / "Assets").iterdir())), 2)
            note.write_text("edited", encoding="utf-8")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(note.read_text(encoding="utf-8"), "edited")
            subprocess.run(cmd + ["--start", "2"], check=True)
            self.assertEqual(len(list((root / "raw").iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
