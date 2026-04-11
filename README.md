# ENEX to Obsidian 转换技能

将 Evernote ENEX 导出文件转换为 Obsidian Markdown 格式的 Claude Code 技能。

## 功能特性

- 📄 从印象笔记/ENEX导出转换为Obsidian
- 🖼️ 保持图片在原文中的正确顺序（使用MD5 hash匹配）
- 🔧 提取并保存内嵌图片
- 📝 修复HTML标签为Markdown
- 🧹 清理乱码和混乱符号
- ⏭️ 支持分批导出，每10篇确认后继续

## 触发关键词

`转md`、`导出印象笔记`、`enex转md`、`印象笔记导出`

## 核心原理

### 问题：图片顺序错乱

ENEX文件中，en-media标签引用的资源顺序与XML中resource元素的顺序不一致。常见的错误做法：
- ❌ 按XML中resource的原始顺序匹配
- ❌ 按类型（gif/png）分组后再分配

### 解决方案：MD5 hash匹配

1. 计算每个resource的MD5 hash
2. 与en-media标签中的hash值进行匹配
3. 确保每个引用对应正确的图片

## 安装

### 方式1：克隆仓库

```bash
git clone https://github.com/你的用户名/enex-to-obsidian.git ~/.claude/skills/enex-to-obsidian
```

### 方式2：手动复制

将技能文件夹复制到你的 Claude Code skills 目录。

## 使用方法

1. 准备好ENEX文件（从印象笔记导出或已有）
2. 调用技能，输入ENEX文件路径和输出目录
3. 技能会自动：
   - 解析ENEX结构
   - 通过hash匹配转换图片
   - 生成Markdown文件
   - 清理乱码

## 输出格式

```
输出目录/
├── raw/              # Markdown文件
│   ├── 0000_note_title.md
│   └── ...
└── Assets/           # 图片资源
    ├── image_0000.png
    ├── image_0000.jpg  # 备用扩展名
    └── ...
```

## 依赖工具

- Python 3.x
- evernote-backup（可选，如需从印象笔记导出）

```bash
pip install evernote-backup
```

## 技术细节

- 使用正则表达式解析ENEX（XML解析会丢失en-media标签）
- 通过MD5 hash确保图片顺序正确
- 支持图片备用扩展名（png/jpg/gif）
- 自动清理Markdown中的乱码

## 许可证

MIT License

## 作者

创建于 2026-04-11