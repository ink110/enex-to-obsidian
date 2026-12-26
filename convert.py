#!/usr/bin/env python3
"""Convert one batch from an Evernote export. No network or third-party packages."""
import argparse
import base64
import binascii
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

SUFFIX = {"image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png",
          "image/gif": "gif", "image/webp": "webp", "image/bmp": "bmp",
          "application/pdf": "pdf", "audio/mpeg": "mp3", "audio/wav": "wav"}
MARKS = {"b": "**", "strong": "**", "i": "*", "em": "*", "code": "`", "s": "~~"}
BLOCKS = {"p", "div", "br", "li", "tr", "blockquote", "h1", "h2", "h3", "h4"}


class Body(HTMLParser):
    def __init__(self, assets):
        super().__init__()
        self.assets = assets
        self.output = []
        self.missing = 0
        self.links = []

    def handle_data(self, data):
        self.output.append(data.replace("\xa0", " ").replace("\u200b", "").replace("<", "&lt;"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in BLOCKS:
            self.output.append("\n")
        if tag in MARKS:
            self.output.append(MARKS[tag])
        elif tag in ("h1", "h2", "h3", "h4"):
            self.output.append("#" * int(tag[1]) + " ")
        elif tag == "li":
            self.output.append("- ")
        elif tag == "a":
            url = attrs.get("href") or ""
            self.links.append(url if url.startswith(("https://", "http://", "mailto:")) else "")
            if self.links[-1]:
                self.output.append("[")
        elif tag == "en-todo":
            self.output.append("- [x] " if attrs.get("checked") == "true" else "- [ ] ")
        elif tag == "en-media":
            key = (attrs.get("hash") or "").lower()
            asset = self.assets.get(key)
            if not asset:
                self.missing += 1
                self.output.append("【附件缺失】")
                return
            name, _, image = asset
            self.output.append(("![image]" if image else "[附件]") + f"(../Assets/{name})")

    def handle_endtag(self, tag):
        if tag in BLOCKS:
            self.output.append("\n")
        elif tag in MARKS:
            self.output.append(MARKS[tag])
        elif tag == "a" and self.links:
            url = self.links.pop()
            if url:
                self.output.append("](<" + url.replace(">", "%3E") + ">)")
        elif tag in ("td", "th"):
            self.output.append(" ")


def convert(note, number, root):
    title = " ".join((note.findtext("title") or "Untitled").split())
    safe = re.sub(r'[\\/:*?"<>|#\[\]^\x00-\x1f]', "_", title)[:55].strip(". ") or "Untitled"
    dest = root / "raw" / f"{number:04d}_{safe}.md"
    assets = {}
    for resource in note.findall("resource"):
        data = "".join((resource.findtext("data") or "").split())
        if not data:
            continue
        raw = base64.b64decode(data, validate=True)
        # ENEX uses the resource's MD5 as its reference ID.
        key = hashlib.md5(raw, usedforsecurity=False).hexdigest()
        mime = (resource.findtext("mime") or "").lower().strip()
        ext = SUFFIX.get(mime, "bin")
        assets[key] = (f"{key}.{ext}", raw, mime.startswith("image/") and ext != "bin")

    body = Body(assets)
    body.feed(note.findtext("content") or "")
    body.close()
    text = re.sub(r"\n{3,}", "\n\n", "".join(body.output)).strip()
    if not text:
        raise ValueError(f"第 {number} 篇没有可提取的正文")
    for folder in (root / "raw", root / "Assets"):
        if folder.is_symlink():
            raise ValueError("请使用没有符号链接的输出目录")
        folder.mkdir(parents=True, exist_ok=True)
    for name, data, _ in assets.values():
        target = root / "Assets" / name
        try:
            with target.open("xb") as stream:
                stream.write(data)
        except FileExistsError:
            if target.is_symlink() or target.read_bytes() != data:
                raise ValueError(f"已有不同内容的附件 {name}")
    with dest.open("x", encoding="utf-8") as stream:
        stream.write(f"# {title}\n\n{text}\n")
    print(f"{dest.name} · {len(assets)} 个附件 · 缺失 {body.missing}")
    return body.missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--start", type=int, default=1, help="首篇序号，从 1 开始")
    parser.add_argument("--limit", type=int, default=10, help="本次篇数，默认 10")
    args = parser.parse_args()
    if args.start < 1 or args.limit < 1:
        parser.error("--start 和 --limit 均须为正整数")
    number = written = missing = 0
    try:
        with args.source.open("rb") as stream:
            for _, note in ET.iterparse(stream, events=("end",)):
                if note.tag != "note":
                    continue
                number += 1
                if number >= args.start:
                    missing += convert(note, number, args.out)
                    written += 1
                note.clear()
                if written == args.limit:
                    break
    except (OSError, ValueError, binascii.Error, ET.ParseError) as exc:
        print(f"已完成 {written} 篇，停止转换。{exc}", file=sys.stderr)
        return 1
    print(f"已导出 {written} 篇，缺失 {missing} 处附件引用")
    return int(not written or bool(missing))


if __name__ == "__main__":
    sys.exit(main())
