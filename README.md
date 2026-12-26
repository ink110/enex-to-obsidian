[![ENEX to Obsidian · 印象笔记迁移](.github/cover.png)](https://ink110.github.io/ink110/#enex-to-obsidian)

**[查看图片顺序 ↗](https://ink110.github.io/ink110/#enex-to-obsidian)**　·　[示例文件](examples/demo.enex)　·　[Claude Code 技能](SKILL.md)　·　[Ink 的全部作品](https://ink110.github.io/ink110/)

# ENEX to Obsidian

把印象笔记或 Evernote 导出的 ENEX 文件分批转成 Markdown。即使附件在文件里排错了顺序，正文里的图片也会按原来的引用位置出现。

*Convert Evernote exports into Markdown and local attachments in reading order. Python 3.9+, no external packages.*

## 先转两篇示例

```bash
git clone https://github.com/ink110/enex-to-obsidian.git
cd enex-to-obsidian
python3 convert.py examples/demo.enex --out demo-output
```

打开 `demo-output/raw/0001_顺序测试.md`。示例中先存 GIF，再存 PNG，正文却按 **PNG → GIF → PNG** 引用。转换器按正文里的资源标识查找文件，因此有三处图片引用，`Assets/` 中只有两个文件。打开阅读视图，依次会看到蓝色 PNG、棕色 GIF、蓝色 PNG。

## 用两张界面图验证顺序

[设计笔记示例](examples/design.enex)里有两张图，附件先存书页，再存演示现场。转换后打开第一篇笔记，应该依次看到演示现场、书页、演示现场。第一处和第三处引用同一张图。

```bash
python3 convert.py examples/design.enex --out design-output
```

## 迁移自己的笔记

保留 ENEX 原件，选择一个空目录。下面两条命令分别处理第 1 至 10 篇和第 11 至 20 篇。先核对第一批的图片与正文，再继续。

```bash
python3 convert.py "笔记.enex" --out "迁移结果" --start 1 --limit 10
python3 convert.py "笔记.enex" --out "迁移结果" --start 11 --limit 10
```

- 将 `raw/` 和 `Assets/` 一起移入同一个 Obsidian 目录，保留相对位置。相同内容的附件会复用。
- 已有同名笔记时停止，保留原文件。缺失引用标成「【附件缺失】」，退出状态为非零。检查源文件后，换一个空目录重试。
- 支持常见段落、标题、加粗、外链和多种图片。无法识别的附件类型以 `.bin` 留存。复杂表格、加密内容、手写笔迹、自定义排版和笔记元数据需要另行核对。

## 在 Claude Code 中使用

```bash
git clone https://github.com/ink110/enex-to-obsidian.git ~/.claude/skills/enex-to-obsidian
```

告诉助手「把这份 ENEX 的前 5 篇转成 Markdown，输出到新目录，检查图片顺序」。无需账号或联网即可处理已有导出文件。

运行 `python3 test_convert.py` 可验证图序、重复引用、防覆盖和分批继续。

## 许可证

MIT License
