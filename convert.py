#!/usr/bin/env python3
"""离线分批转换 ENEX，或只核对已导出的附件。仅使用 Python 标准库。"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from html.parser import HTMLParser
from itertools import count
from pathlib import Path, PureWindowsPath
from typing import NamedTuple
from urllib.parse import quote, urlsplit

SUFFIX = {"image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png",
          "image/gif": "gif", "image/webp": "webp", "image/bmp": "bmp",
          "application/pdf": "pdf", "audio/mpeg": "mp3", "audio/wav": "wav"}
MARKS = {"b": "**", "strong": "**", "i": "*", "em": "*", "code": "`", "s": "~~"}
BLOCKS = {"p", "div", "br", "li", "tr", "blockquote", "h1", "h2", "h3", "h4"}
ATTACHMENT = re.compile(r"!?\[(?:image|附件)\]\((?!<)[^)\n]*\)")


class Asset(NamedTuple):
    target: Path
    url: str
    data: bytes
    image: bool


def attachment_dir(value):
    """移动整个输出目录后，相对链接仍能工作。"""
    path = Path(value.replace("\\", "/"))
    if (not path.parts or path.is_absolute() or PureWindowsPath(value).drive
            or ".." in path.parts or ":" in value or not value.strip()):
        raise argparse.ArgumentTypeError("附件目录须是 --out 内的相对路径，不能包含 ..")
    return path


def output_folder(root, relative, check):
    folder = root
    for part in ("", *relative.parts):
        folder = folder / part
        if folder.is_symlink():
            raise ValueError(f"输出路径不能经过符号链接：{folder}")
        if check:
            if not folder.is_dir():
                raise ValueError(f"目录不存在：{folder}")
        else:
            folder.mkdir(parents=True, exist_ok=True)


def relative_url(target, start):
    return quote(Path(os.path.relpath(target, start)).as_posix(), safe="/")


def frontmatter(note):
    """只写源文件中存在的字段。JSON 字符串也是合法的 YAML 双引号值。"""
    fields = []
    for key, xpath in (("source", "note-attributes/source-url"),
                       ("created", "created"), ("updated", "updated")):
        value = (note.findtext(xpath) or "").strip()
        if not value:
            continue
        if key != "source" and re.fullmatch(r"\d{8}T\d{6}Z", value):
            try:
                value = datetime.strptime(value, "%Y%m%dT%H%M%SZ").isoformat() + "Z"
            except ValueError:
                pass  # 保留不符合日期规范的原值，不猜测时区或日期。
        fields.append(f"{key}: " + json.dumps(value, ensure_ascii=False))
    tags = [t.text.strip() for t in note.findall("tag") if t.text and t.text.strip()]
    if tags:
        fields.append("tags:")
        fields.extend("  - " + json.dumps(tag, ensure_ascii=False) for tag in tags)
    return "---\n" + "\n".join(fields) + "\n---\n\n" if fields else ""


def note_link(url):
    """只识别明确的笔记链接，不凭标题猜本地文件名。"""
    if url.lower().startswith(("evernote://", "yinxiang://")):
        return True
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return False
    if parts.scheme not in ("https", "http"):
        return False
    domains = ("evernote.com", "yinxiang.com")
    if not any(host == domain or host.endswith("." + domain) for domain in domains):
        return False
    return bool(re.search(r"/(?:nl|view|sh|note)/|[?&#]n=", url, re.I))


def link_target(url):
    # 保留已有的百分号编码和查询参数，阻止目标中的换行、尖括号脱离链接。
    return "<" + quote(url, safe="/:#?[]@!$&'()*+,;=%~-._") + ">"


class Body(HTMLParser):
    def __init__(self, assets, metadata=False):
        super().__init__()
        self.assets = assets
        self.metadata = metadata
        self.output = []
        self.missing = 0
        self.links = []
        self.references = []
        self.internal = []

    def handle_data(self, data):
        data = data.replace("\xa0", " ").replace("\u200b", "").replace("<", "&lt;")
        if self.links and self.links[-1][0]:
            data = re.sub(r"([\[\]\\])", r"\\\1", data)
        self.output.append(data)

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
            url = (attrs.get("href") or "").strip()
            internal = note_link(url)
            if not (url.lower().startswith(("https://", "http://", "mailto:"))
                    or (internal and self.metadata)):
                url = ""
            if url:
                self.output.append("[")
            self.links.append((url, internal, len(self.output)))
        elif tag == "en-todo":
            self.output.append("- [x] " if attrs.get("checked") == "true" else "- [ ] ")
        elif tag == "en-media":
            key = (attrs.get("hash") or "").strip().lower()
            asset = self.assets.get(key)
            if not asset:
                self.missing += 1
                self.output.append("【附件缺失】")
                return
            ref = ("![image]" if asset.image else "[附件]") + f"({asset.url})"
            self.references.append(ref)
            self.output.append(ref)

    def handle_endtag(self, tag):
        if tag in BLOCKS:
            self.output.append("\n")
        elif tag in MARKS:
            self.output.append(MARKS[tag])
        elif tag == "a" and self.links:
            url, internal, first = self.links.pop()
            if internal:
                label = " ".join("".join(self.output[first:]).split())
                # 清单在输出根目录，不能直接复用正文内以 raw/ 为基准的图片相对路径。
                label = ATTACHMENT.sub("附件", label)
                self.internal.append((label or "笔记链接", url))
            if url:
                if len(self.output) == first:
                    self.output.append("笔记链接" if internal else "链接")
                self.output.append("](" + link_target(url) + ")")
        elif tag in ("td", "th"):
            self.output.append(" ")


def verify_file(target, data):
    if target.is_symlink() or not target.is_file() or target.read_bytes() != data:
        raise ValueError(f"附件缺失、不是普通文件或与源文件不同：{target.name}")


def convert(note, number, root, *, metadata=False, assets_dir=Path("Assets"),
            check=False, review=None):
    title = " ".join((note.findtext("title") or "Untitled").split())
    safe = re.sub(r'[\\/:*?"<>|#\[\]^\x00-\x1f]', "_", title)[:55].strip(". ") or "Untitled"
    dest = root / "raw" / f"{number:04d}_{safe}.md"
    if not check and os.path.lexists(dest):
        raise FileExistsError(f"同名笔记已存在，未覆盖：{dest.name}")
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
        target = root / assets_dir / f"{key}.{ext}"
        path = relative_url(target, dest.parent)
        assets[key] = Asset(target, path, raw, mime.startswith("image/") and ext != "bin")

    body = Body(assets, metadata)
    body.feed(note.findtext("content") or "")
    body.close()
    text = re.sub(r"(?m)^[ \t]+$", "", "".join(body.output))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise ValueError(f"第 {number} 篇没有可提取的正文")
    header = frontmatter(note) if metadata and not check else ""
    output_folder(root, Path("raw"), check)
    output_folder(root, assets_dir, check)
    if check:
        if dest.is_symlink() or not dest.is_file():
            raise ValueError(f"找不到原位置的 Markdown 笔记：{dest.name}")
        actual = ATTACHMENT.findall(dest.read_text(encoding="utf-8"))
        if actual != body.references:
            raise ValueError(f"{dest.name} 附件引用的路径、数量或顺序与源文件不符")
    for asset in assets.values():
        if not check:
            try:
                with asset.target.open("xb") as stream:
                    stream.write(asset.data)
            except FileExistsError:
                pass
        verify_file(asset.target, asset.data)

    if not check:
        with dest.open("x", encoding="utf-8") as stream:
            stream.write(f"{header}# {title}\n\n{text}\n")
        if review is not None and metadata and body.internal:
            review.append((number, relative_url(dest, root), body.internal))
    summary = f"{dest.name} · {len(assets)} 个附件 · {len(body.references)} 处引用 · 缺失 {body.missing}"
    if body.internal and not check:
        summary += f" · 笔记内链 {len(body.internal)} 处"
        if not metadata:
            summary += "（启用 --metadata 可保留目标并生成清单）"
    print(summary)
    return body.missing


def write_review(root, start, review):
    """每批一张清单，不修改上次已经核对过的勾选项。"""
    if not review:
        return
    lines = ["# 待核对的笔记内链", "",
             "以下链接保留了原目标。确认对应笔记后，可把正文链接替换成 Obsidian 内链。", ""]
    for number, path, links in review:
        lines += [f"## [打开第 {number} 篇笔记]({path})", ""]
        for label, url in links:
            lines.append(f"- [ ] {label} · [原链接]({link_target(url)})")
        lines.append("")
    for n in count(1):
        suffix = "" if n == 1 else f"-{n}"
        report = root / f"待核对-{start:04d}{suffix}.md"
        try:
            with report.open("x", encoding="utf-8") as stream:
                stream.write("\n".join(lines))
        except FileExistsError:
            continue
        print(f"内链待核对 {sum(len(links) for _, _, links in review)} 处 · {report.name}")
        return


def batch(stream, start, limit):
    number = 0
    for _, note in ET.iterparse(stream, events=("end",)):
        if note.tag != "note":
            continue
        number += 1
        if number >= start:
            yield number, note
        note.clear()
        if number >= start + limit - 1:
            break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", required=True, type=Path, help="独立输出目录")
    parser.add_argument("--start", type=int, default=1, help="首篇序号，从 1 开始")
    parser.add_argument("--limit", type=int, default=10, help="本次篇数，默认 10")
    parser.add_argument("--metadata", action="store_true", help="保留来源、时间、标签和原笔记内链，列出待核对项")
    parser.add_argument("--assets-dir", type=attachment_dir, default=Path("Assets"),
                        help="相对输出目录的附件位置，默认 Assets")
    parser.add_argument("--check-assets", action="store_true",
                        help="只核对现有附件的文件内容、引用顺序与数量，不写文件")
    args = parser.parse_args()
    if args.start < 1 or args.limit < 1:
        parser.error("--start 和 --limit 均须为正整数")
    completed = missing = 0
    review = []
    action = "核对" if args.check_assets else "导出"
    failed = False
    try:
        with args.source.open("rb") as stream:
            for number, note in batch(stream, args.start, args.limit):
                missing += convert(note, number, args.out, metadata=args.metadata,
                                   assets_dir=args.assets_dir, check=args.check_assets,
                                   review=review)
                completed += 1
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"第 {args.start + completed} 篇附近停止处理。{exc}", file=sys.stderr)
        failed = True
    # 后续笔记失败时，已导出部分的内链仍需交付。
    try:
        write_review(args.out, args.start, review)
    except (OSError, ValueError) as exc:
        print(f"未能保存内链清单。{exc}", file=sys.stderr)
        failed = True
    print(f"已{action} {completed} 篇，缺失 {missing} 处附件引用")
    return int(failed or not completed or bool(missing))


if __name__ == "__main__":
    sys.exit(main())
