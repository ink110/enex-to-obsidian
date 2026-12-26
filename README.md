[![ENEX to Obsidian · 印象笔记迁移](.github/cover.png)](https://ink110.github.io/ink110/#enex-to-obsidian)

<p align="center">
  <strong><a href="https://ink110.github.io/ink110/#enex-to-obsidian">看图序演示 ↗</a></strong>　·　
  <a href="#先试一篇">快速试用</a>　·　
  <a href="#只查附件">只查附件</a>　·　
  <a href="SKILL.md">Skill</a>
</p>

# ENEX to Obsidian

**把印象笔记 / Evernote 的 ENEX 文件离线转成 Obsidian Markdown，图序不乱、出处不丢。**

解决迁移时常见的「插图错位、重复图片占空间、来源链接和标签丢失」问题。支持分批转换、可选保留来源元数据与内链待核对清单，以及只读校验附件完整性。

`纯本地离线` · `无需登录 / 零第三方包` · `Python 3.9+` · `支持 Claude Code Skill`

*Convert Evernote exports locally. Keep images in reading order, preserve optional source metadata and check attachments without rewriting your notes.*

## 迁移后，出处还在吗？

<picture>
  <source media="(max-width: 640px)" srcset=".github/trace-mobile.png">
  <img src=".github/trace.png" width="100%" alt="启用来源保留后，设计评审笔记带有来源、创建和更新时间、两个标签。正文保留第一轮访谈的原链接，并列出一条内链待办。">
</picture>

这是[合成笔记](examples/trace.enex)启用 `--metadata` 后的结果示意。网址、时间、标签写进 Markdown 顶部的属性区。正文中「第一轮访谈」指向原笔记，另有一张待核对清单，方便你逐条确认本地目标。

## 先试一篇

在终端执行下面三行。示例不涉及你的个人笔记。

```bash
git clone https://github.com/ink110/enex-to-obsidian.git
cd enex-to-obsidian
python3 convert.py examples/trace.enex --out trace-demo --metadata
```

打开 `trace-demo/raw/0001_批量导入的设计评审.md`，核对两个标签和两个时间。再看 `trace-demo/待核对-0001.md`，里面可以跳回这篇 Markdown。示例中的网址和笔记标识均为虚构数据。

## 同一张图出现两次怎么办？

```bash
python3 convert.py examples/demo.enex --out demo-output
```

[这两篇示例](examples/demo.enex)中，第一篇的附件先存 GIF，再存 PNG。打开 `demo-output/raw/0001_顺序测试.md`，会依次看到 **蓝色 PNG → 棕色 GIF → 蓝色 PNG**。第一处和第三处复用同一个文件。

## 用两张界面图验证顺序

[这份设计笔记](examples/design.enex)应该依次显示演示现场、书页、演示现场。用 `--assets-dir` 把附件放在目标库需要的位置。

```bash
python3 convert.py examples/design.enex --out design-demo --assets-dir raw/assets/evernote
```

此时 Markdown 和附件都在 `design-demo/raw/` 下面，整份移动仍保留相对位置。省略此参数时，附件在输出目录下的 `Assets/`，请与 `raw/` 一起移动。

## 只查附件

已经转过的笔记可以单独核对。使用原 ENEX、相同的输出路径、附件目录和批次范围。

```bash
python3 convert.py examples/design.enex --out design-demo --assets-dir raw/assets/evernote --check-assets
```

这个命令不改文件。它比对转换器生成的附件引用路径、顺序、重复次数，以及实际附件与源文件的字节。手动改了文件名、链接格式或目录结构后，请按提示人工复核。文件内容一致仍需抽查原图能否打开。

## 迁移自己的笔记

**保留 ENEX 原件，先导出到一个新目录。** 默认每批 10 篇。下面两条命令分别导出第 1 至 10 篇和第 11 至 20 篇。建议先核对第一批。

```bash
python3 convert.py "笔记.enex" --out "迁移结果" --metadata --start 1 --limit 10
python3 convert.py "笔记.enex" --out "迁移结果" --metadata --start 11 --limit 10
```

| 你需要的结果 | 使用方式 |
| --- | --- |
| 只保留正文和本地附件 | 默认模式仍保留普通网页链接。应用专用内链默认只保留文字 |
| 回查来源 | `--metadata` 写入原有的 `source`、`created`、`updated` 和 `tags`。标准时间保留 UTC，其他日期按原值保存 |
| 整理笔记内链 | 同样启用 `--metadata`。识别出的 Evernote、印象笔记内链保留原目标，逐批生成待核对清单。同名笔记不会自动相连 |
| 把附件放进自定目录 | `--assets-dir raw/assets/evernote`，路径相对于 `--out`，请勿使用绝对路径或 `..` |
| 迁移后查缺图 | 用相同的路径和批次参数加 `--check-assets` |

来源网址和原链接可能包含个人标识，公开分享前请检查笔记与清单。转换器不访问这些链接。能否回到原笔记取决于原应用和访问权限。

<details>
<summary>遇到缺图、同名文件或中断怎么办？</summary>

- **已有同名笔记**　停止该批次，保留手改稿。相同内容的附件可复用，若同名附件内容不同则停止。已有待核对清单不会被覆盖。
- **附件缺失**　正文会留下「【附件缺失】」。缺失或报错时返回非零状态。请查看逐篇记录，核对原件后用空目录重试。
- **分批继续**　下批首篇序号等于本批的起始序号加实际完成的篇数。若有错误，先处理失败篇，再继续。
- **复杂内容**　复杂表格、加密内容、手写笔迹、自定义排版需要人工复核。未知类型附件以 `.bin` 留存。

</details>

## 在 Claude Code 中使用

```bash
git clone https://github.com/ink110/enex-to-obsidian.git ~/.claude/skills/enex-to-obsidian
```

安装后可以这样说。

> 把这份 ENEX 的前 5 篇转到新目录，保留来源、时间和标签。附件放进 raw/assets/evernote。导出后检查图序和缺失，把需要我确认的内链列出来。

运行 `python3 -B -m unittest discover` 可在本机执行离线测试。[使用场景](evals/evals.json)均可用仓库样例复现。`evals/eval_metadata.json` 是早期评估记录，当前版本请以本地测试输出为准。

[使用说明](SKILL.md) · [Ink 的其他作品](https://ink110.github.io/ink110/) · MIT License
