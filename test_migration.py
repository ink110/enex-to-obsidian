"""End-to-end migration tests use only synthetic ENEX and the bundled samples."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"


class Migration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.out = self.folder / "新目录"
        self.source = EXAMPLES / "trace.enex"

    def run_cli(self, *args, status=0):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "convert.py"),
                                 str(self.source), "--out", str(self.out), *args],
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout + result.stderr

    def fixture(self, content, fields="", resources=""):
        self.source = self.folder / "笔记.enex"
        self.source.write_text("<en-export><note><title>迁移 #1</title>"
                               f"<content><![CDATA[<en-note>{content}</en-note>]]></content>"
                               f"{fields}{resources}</note></en-export>", encoding="utf-8")

    def note(self):
        note, = (self.out / "raw").glob("*.md")
        return note

    def snapshot(self):
        return {p.relative_to(self.out): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.out.rglob("*") if p.is_file()}

    def test_default_omits_private_metadata_and_warns(self):
        output = self.run_cli()
        text = self.note().read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# 批量导入"))
        self.assertIn("第一轮访谈", text)
        for value in ("evernote://", "example.org", "created:", "tags:"):
            self.assertNotIn(value, text)
        self.assertIn("--metadata", output)
        self.assertFalse(list(self.out.glob("*.md")))

    def test_opt_in_traceability_and_review_backlink(self):
        before = self.source.read_bytes()
        self.run_cli("--metadata")
        text = self.note().read_text(encoding="utf-8")
        for value in ('source: "https://example.org/design/review"',
                      'created: "2026-06-03T01:45:00Z"', 'updated: "2026-06-04T09:45:00Z"',
                      '  - "交互设计"', '  - "用户访谈"', "[第一轮访谈](<evernote:///view/"):
            self.assertIn(value, text)
        report = (self.out / "待核对-0001.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] 第一轮访谈", report)
        self.assertIn("evernote:///view/", report)
        link = re.search(r"\]\((raw/[^)]+)\)", report).group(1)
        self.assertEqual(self.out / unquote(link), self.note())
        self.assertEqual(self.source.read_bytes(), before)

    def test_special_fields_and_uncertain_dates_survive(self):
        self.fixture("一段正文", '<tag>yes</tag><tag>研发: "A" #1</tag><tag/>'
                     '<created>20260231T120000Z</created><note-attributes>'
                     '<source-url>https://example.org/?a=1&amp;b=2#part</source-url></note-attributes>')
        self.run_cli("--metadata")
        text = self.note().read_text(encoding="utf-8")
        self.assertIn('created: "20260231T120000Z"', text)
        self.assertIn("a=1&b=2#part", text)
        self.assertNotIn("updated:", text)
        tags = [json.loads(line[4:]) for line in text.splitlines() if line.startswith("  - ")]
        self.assertEqual(tags, ["yes", '研发: "A" #1'])

    def test_app_and_web_links_are_distinct_from_ordinary_links(self):
        self.fixture('<a href="yinxiang://view/1">原稿</a> '
                     '<a href="https://www.evernote.com/shard/s1/nl/1/test">另一篇</a> '
                     '<a href="https://example.org/view/1">外链</a> '
                     '<a href="https://note.example.org/abc">附件</a> '
                     '<a href="javascript:void(0)">仅保留文字</a>')
        self.run_cli("--metadata")
        note = self.note().read_text(encoding="utf-8")
        self.assertTrue(note.startswith("# 迁移"))
        self.assertIn("[原稿](<yinxiang://view/1>)", note)
        self.assertIn("[外链](<https://example.org/view/1>)", note)
        self.assertNotIn("javascript:", note)
        self.assertIn("仅保留文字", note)
        self.assertEqual((self.out / "待核对-0001.md").read_text(encoding="utf-8").count("- [ ]"), 2)
        self.run_cli("--check-assets")

    def test_custom_assets_for_ordered_duplicate_images_and_relocation(self):
        self.source = EXAMPLES / "design.enex"
        args = ["--assets-dir", "raw/assets/evernote", "--metadata"]
        self.run_cli(*args)
        moved = self.folder / "移动 后"
        self.out.rename(moved)
        self.out = moved
        note = self.note()
        refs = re.findall(r"!\[image\]\((.*?)\)", note.read_text(encoding="utf-8"))
        self.assertEqual(len(refs), 3)
        self.assertEqual(refs[0], refs[2])
        self.assertNotEqual(refs[0], refs[1])
        source = ET.parse(self.source)
        resources = [base64.b64decode(t.text) for t in source.findall(".//resource/data")]
        self.assertEqual([(note.parent / p).read_bytes() for p in refs],
                         [resources[1], resources[0], resources[1]])
        self.assertEqual(len(list((self.out / "raw/assets/evernote").iterdir())), 2)
        self.assertFalse((self.out / "Assets").exists())
        before = self.snapshot()
        self.run_cli(*args, "--check-assets")
        self.assertEqual(self.snapshot(), before)

    def test_spaced_paths_and_non_image_files(self):
        data = b"%PDF-1.4 test"
        key = hashlib.md5(data, usedforsecurity=False).hexdigest().upper()
        self.fixture(f'<en-media hash="{key}"/>', resources='<resource><data>'
                     + base64.b64encode(data).decode() + '</data><mime>application/pdf</mime></resource>')
        self.run_cli("--assets-dir", "素材 库/第(1)批#1")
        text = self.note().read_text(encoding="utf-8")
        url = re.search(r"\[附件\]\((.*?)\)", text).group(1)
        self.assertIn("%20", url)
        self.assertIn("%23", url)
        self.assertTrue(url.endswith(".pdf"))
        self.assertEqual((self.note().parent / unquote(url)).read_bytes(), data)
        self.run_cli("--assets-dir", "素材 库/第(1)批#1", "--check-assets")

    def test_check_does_not_create_missing_folders(self):
        self.run_cli("--check-assets", status=1)
        self.assertFalse(self.out.exists())

    def test_check_catches_removed_corrupt_or_reordered_assets(self):
        self.source = EXAMPLES / "design.enex"
        self.run_cli()
        original = self.note().read_text(encoding="utf-8")
        a, b, _ = re.findall(r"!\[image\]\(.*?\)", original)
        for bad in (original.replace(a, "", 1), original.replace(a, "_a_").replace(b, a).replace("_a_", b)):
            self.note().write_text(bad, encoding="utf-8")
            self.assertIn("顺序", self.run_cli("--check-assets", status=1))
        self.note().write_text(original, encoding="utf-8")
        asset = next((self.out / "Assets").iterdir())
        asset.write_bytes(b"changed")
        before = self.snapshot()
        self.run_cli("--check-assets", status=1)
        self.assertEqual(self.snapshot(), before)
        asset.unlink()
        self.run_cli("--check-assets", status=1)
        self.assertFalse(asset.exists())

    def test_preexisting_review_and_modified_note_stay_untouched(self):
        self.out.mkdir()
        previous = self.out / "待核对-0001.md"
        previous.write_text("- [x] 已完成", encoding="utf-8")
        self.run_cli("--metadata")
        self.assertEqual(previous.read_text(encoding="utf-8"), "- [x] 已完成")
        self.assertTrue((self.out / "待核对-0001-2.md").exists())
        self.note().write_text("人工改过", encoding="utf-8")
        before = self.snapshot()
        self.run_cli("--metadata", "--assets-dir", "nested", status=1)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.out / "nested").exists())

    def test_bad_asset_paths(self):
        for bad in ("", ".", "/tmp/other", "..", "raw/../../bad", r"C:\shared", r"..\other"):
            with self.subTest(path=bad):
                self.run_cli("--assets-dir", bad, status=2)
                self.assertFalse(self.out.exists())

    def test_parent_symlink_does_not_receive_assets(self):
        self.source = EXAMPLES / "design.enex"
        other = self.folder / "elsewhere"
        other.mkdir()
        (self.out / "raw").mkdir(parents=True)
        try:
            (self.out / "raw/assets").symlink_to(other, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.run_cli("--assets-dir", "raw/assets/evernote", status=1)
        self.assertEqual(list(other.iterdir()), [])
        self.assertFalse(list((self.out / "raw").glob("*.md")))

    def test_missing_media_is_reported_and_not_silently_dropped(self):
        self.fixture('<en-media hash="bad"/>')
        self.assertIn("缺失 1", self.run_cli(status=1))
        self.assertIn("【附件缺失】", self.note().read_text(encoding="utf-8"))
        self.run_cli("--check-assets", status=1)

    def test_review_survives_a_later_failure(self):
        note = self.source.read_text(encoding="utf-8")
        self.source = self.folder / "broken.enex"
        self.source.write_text(note.replace("</en-export>", "<note><title>空白</title></note></en-export>"),
                               encoding="utf-8")
        self.assertIn("已导出 1 篇", self.run_cli("--metadata", status=1))
        self.assertTrue((self.out / "待核对-0001.md").exists())
        self.assertEqual(len(list((self.out / "raw").glob("*.md"))), 1)

    def test_attachment_collision_preserves_both_source_and_existing_data(self):
        self.source = EXAMPLES / "design.enex"
        raw = base64.b64decode(ET.parse(self.source).find(".//resource/data").text)
        target = self.out / "Assets" / (hashlib.md5(raw, usedforsecurity=False).hexdigest() + ".jpg")
        target.parent.mkdir(parents=True)
        target.write_bytes(b"already here")
        self.run_cli(status=1)
        self.assertEqual(target.read_bytes(), b"already here")
        self.assertFalse(list((self.out / "raw").glob("*.md")))


if __name__ == "__main__":
    unittest.main()
