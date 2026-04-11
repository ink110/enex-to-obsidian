---
name: enex-to-obsidian
description: |
  将 Evernote ENEX 导出文件转换为 Obsidian Markdown 格式。

  使用此技能当用户需要：
  - 从印象笔记/ENEX导出转换为Obsidian
  - 保持图片在原文中的正确顺序（关键！）
  - 提取并保存内嵌图片
  - 修复HTML标签为Markdown
  - 生成正确的图片引用路径
  - 清理乱码和混乱符号
  - 分批导出，每10篇确认后继续

  触发关键词：转md、导出印象笔记、enex转md、印象笔记导出

  关键要求：
  1. 必须使用MD5 hash匹配来确保图片顺序正确
  2. 不要使用Yarle CLI（该工具不可用）
  3. 输出到 /Users/JY_openclaw/Documents/test_Karpathy/raw 和 Assets
  4. 每10篇为一个任务流程，完成后需用户确认再继续
---

# ENEX to Obsidian 转换技能

## 重要警告（必须遵守）

### 常见错误要避免：
1. **不要使用Yarle CLI** - 没有这个包，应该用Python脚本解析
2. **不要按类型分组后再分配** - 会导致顺序错乱
3. **不要按XML中resource的原始顺序匹配** - en-media顺序可能不同
4. **扩展名从MIME获取** - 不是从en-media的type属性

### 核心原则：必须使用MD5 hash匹配！

图片顺序错乱的根本原因是en-media标签中引用的资源顺序与XML中resource元素的顺序不一致。解决方案是：
- 计算每个resource的MD5 hash
- 与en-media标签中的hash值进行匹配
- 确保每个引用对应正确的图片

## 输出格式

按照用户要求：
- **Markdown文件** → `/Users/JY_openclaw/Documents/test_Karpathy/raw/`
- **图片资源** → `/Users/JY_openclaw/Documents/test_Karpathy/Assets/`

每10篇文章为一个任务流程，完成后需要用户确认再继续下一批。

## 工作流程

### 步骤1：安装工具（如果需要）

```bash
# 安装 evernote-backup（如果需要从印象笔记获取ENEX）
pip install evernote-backup
```

### 步骤2：获取ENEX文件

**方式A：如果已有ENEX文件**
直接使用已有的 .enex 文件

**方式B：从印象笔记导出**
```bash
# 登录（使用中国区服务器）
evernote-backup init-db --backend china --user "你的邮箱" --password "你的密码" --force

# 同步笔记
evernote-backup sync

# 导出指定笔记本
evernote-backup export 输出目录 -n "笔记本名称"
```

### 步骤3：转换（核心脚本）

使用以下Python脚本进行转换：

```python
#!/usr/bin/env python3
"""
ENEX转Markdown - 使用hash匹配确保图片顺序正确
输出目录：/Users/JY_openclaw/Documents/test_Karpathy/raw 和 Assets
"""

import xml.etree.ElementTree as ET
import re
import os
from html import unescape
import base64
import hashlib

# 配置
ENEX_PATH = "输入的.enex文件路径"
OUTPUT_DIR = "/Users/JY_openclaw/Documents/test_Karpathy"
RAW_DIR = os.path.join(OUTPUT_DIR, "raw")
ASSETS_DIR = os.path.join(OUTPUT_DIR, "Assets")

os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)

# 计算data的MD5 hash
def compute_data_hash(data_text):
    try:
        binary_data = base64.b64decode(data_text)
        return hashlib.md5(binary_data).hexdigest()
    except:
        return None

# 读取ENEX
with open(ENEX_PATH, 'r', encoding='utf-8') as f:
    raw_content = f.read()

tree = ET.parse(ENEX_PATH)
root = tree.getroot()

# 解析notes
notes = re.split(r'(?=<note>)', raw_content)
notes = [n for n in notes if n.startswith('<note>')]

# 获取当前最大图片索引，避免覆盖
if os.path.exists(ASSETS_DIR):
    existing = [f for f in os.listdir(ASSETS_DIR) if f.startswith('image_') and f != '.DS_Store']
    if existing:
        nums = [int(re.search(r'image_(\d+)', f).group(1)) for f in existing if re.search(r'image_(\d+)', f)]
        global_img_idx = max(nums) + 1 if nums else 0
    else:
        global_img_idx = 0
else:
    global_img_idx = 0

# 筛选目标笔记（根据用户需求选择）
# 示例：选择以"00"开头的笔记
target_notes = []
for note in notes:
    title_match = re.search(r'<title>(.*?)</title>', note)
    if title_match:
        title = title_match.group(1)
        # 可根据需要修改筛选条件
        target_notes.append((note, title))

print(f"共 {len(target_notes)} 篇笔记")

# 获取已有md文件数量，避免覆盖
existing_md = [f for f in os.listdir(RAW_DIR) if f.endswith('.md')]
if existing_md:
    nums = [int(re.search(r'(\d+)_', f).group(1)) for f in existing_md if re.search(r'(\d+)_', f)]
    start_note_idx = max(nums) + 1 if nums else 0
else:
    start_note_idx = 0

for note_idx, (note, title) in enumerate(target_notes):
    # 使用正确的序号（继续编号）
    actual_idx = start_note_idx + note_idx
    safe_title = re.sub(r'[<>:"/\\|?*]', '_', title)[:50]
    filename = f"{actual_idx:04d}_{safe_title}.md"

    # 提取content
    content_match = re.search(r'<content>(.*?)</content>', note, re.DOTALL)
    if not content_match:
        print(f"  [{note_idx+1}] 无content: {title[:40]}")
        continue

    html = content_match.group(1)
    html = unescape(html)
    html = html.replace('<?xml version="1.0" encoding="UTF-8" standalone="no"?>', '')
    html = html.replace('<!DOCTYPE en-note', '<!--')
    html = html.replace('>', '-->')
    html = html.replace('<en-note>', '')
    html = html.replace('</en-note>', '')
    html = html.replace(']]>', '')

    # 找到ET中的笔记元素
    note_elem = None
    for n in root.findall('.//note'):
        t = n.find('title')
        if t is not None and t.text == title:
            note_elem = n
            break

    if note_elem is None:
        continue

    note_resources = note_elem.findall('.//resource')
    print(f"  [{note_idx+1}] {title[:40]}... - {len(note_resources)}个resources")

    # 预计算所有resource的MD5 hash
    resource_hash_map = {}
    for idx, res in enumerate(note_resources):
        data_elem = res.find('data')
        mime_elem = res.find('mime')
        if data_elem is not None and data_elem.text and mime_elem is not None:
            data_hash = compute_data_hash(data_elem.text)
            if data_hash:
                mime = mime_elem.text
                ext = '.png'
                if 'gif' in mime.lower():
                    ext = '.gif'
                elif 'jpeg' in mime.lower() or 'jpg' in mime.lower():
                    ext = '.jpg'
                resource_hash_map[data_hash] = {'ext': ext, 'data': data_elem.text}

    # 提取en-media的hash和type
    media_info = []
    for m in re.finditer(r'<en-media\s([^>]*)>', html, re.IGNORECASE):
        attrs = m.group(1)
        hash_match = re.search(r'hash="([^"]+)"', attrs)
        type_match = re.search(r'type="([^"]+)"', attrs)
        hash_val = hash_match.group(1) if hash_match else ''
        type_val = type_match.group(1) if type_match else 'image/png'
        media_info.append({'hash': hash_val, 'type': type_val})

    # 替换en-media为markdown图片
    new_parts = []
    last_pos = 0
    note_img_count = 0

    for i, m in enumerate(re.finditer(r'<en-media\s([^>]*)>', html, re.IGNORECASE)):
        media = media_info[i] if i < len(media_info) else {}
        media_hash = media.get('hash', '')

        if media_hash and media_hash in resource_hash_map:
            res_data = resource_hash_map[media_hash]
            ext = res_data['ext']

            # 保存图片
            try:
                img_data = base64.b64decode(res_data['data'])
                img_path = os.path.join(ASSETS_DIR, f"image_{global_img_idx:04d}{ext}")
                with open(img_path, 'wb') as f:
                    f.write(img_data)
                # 备用扩展名
                for alt_ext in ['.png', '.jpg', '.gif']:
                    if alt_ext != ext:
                        alt_path = os.path.join(ASSETS_DIR, f"image_{global_img_idx:04d}{alt_ext}")
                        with open(alt_path, 'wb') as f:
                            f.write(img_data)
            except Exception as e:
                print(f"    图片 {global_img_idx} 提取失败: {e}")

            new_parts.append(html[last_pos:m.start()])
            new_parts.append(f"![image](Assets/image_{global_img_idx:04d}{ext})")
            global_img_idx += 1
            note_img_count += 1
        else:
            new_parts.append(html[last_pos:m.start()])
            new_parts.append(f"![image](Assets/missing)")
            note_img_count += 1

        last_pos = m.end()

    new_parts.append(html[last_pos:])
    html = ''.join(new_parts)

    # 转换HTML为Markdown
    html = re.sub(r'<h1[^>]*>(.*?)</h1>', r'# \1\n\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<h2[^>]*>(.*?)</h2>', r'## \1\n\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<h3[^>]*>(.*?)</h3>', r'### \1\n\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<h4[^>]*>(.*?)</h4>', r'#### \1\n\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<strong>(.*?)</strong>', r'**\1**', html, flags=re.DOTALL)
    html = re.sub(r'<b>(.*?)</b>', r'**\1**', html, flags=re.DOTALL)
    html = re.sub(r'<em>(.*?)</em>', r'*\1*', html, flags=re.DOTALL)
    html = re.sub(r'<i>(.*?)</i>', r'*\1*', html, flags=re.DOTALL)
    html = re.sub(r'</p>', '\n\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<li[^>]*>(.*?)</li>', r'- \1\n', html, flags=re.DOTALL)
    html = re.sub(r'<ul[^>]*>', '\n', html, flags=re.IGNORECASE)
    html = re.sub(r'</ul>', '\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<ol[^>]*>', '\n', html, flags=re.IGNORECASE)
    html = re.sub(r'</ol>', '\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<a[^>]*href="([^"]*)"[^>]*>(.*?)</a>', r'[\2](\1)', html, flags=re.DOTALL)
    html = re.sub(r'<[^>]+>', '', html)

    # 清理HTML实体
    html = re.sub(r'&nbsp;', ' ', html)
    html = re.sub(r'&amp;', '&', html)
    html = re.sub(r'&lt;', '<', html)
    html = re.sub(r'&gt;', '>', html)
    html = re.sub(r'&[a-z]+;', '', html)
    html = re.sub(r'[ \t]+', ' ', html)
    html = re.sub(r'\n{3,}', '\n\n', html)

    # 写入文件
    output_path = os.path.join(RAW_DIR, filename)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(f"# {title}\n\n")
        f.write(html)

    print(f"    完成: {note_img_count}张图片")

print(f"\n完成! 共 {global_img_idx} 张图片")
print(f"Markdown文件: {RAW_DIR}")
print(f"图片目录: {ASSETS_DIR}")
```

### 步骤4：清理Markdown（去除乱码和混乱符号）

```python
import re, os

def clean_markdown(text):
    """清理Markdown中的乱码和混乱符号"""
    # 移除行首行尾空白
    text = re.sub(r'^\s+$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'\s+$', '', text, flags=re.MULTILINE)

    # 清理多余空行
    text = re.sub(r'\n{3,}', '\n\n', text)

    # 清理HTML实体
    text = re.sub(r'&nbsp;', ' ', text)
    text = re.sub(r'&[a-z]+;', '', text)

    # 清理无意义符号
    text = re.sub(r'_{3,}', '', text)
    text = re.sub(r'-{3,}', '', text)
    text = re.sub(r'\*{3,}', '', text)

    return text.strip()

# 清理所有md文件
md_dir = "/Users/JY_openclaw/Documents/test_Karpathy/raw"
for md in os.listdir(md_dir):
    if not md.endswith('.md'):
        continue
    path = os.path.join(md_dir, md)
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    with open(path, 'w', encoding='utf-8') as f:
        f.write(clean_markdown(content))

print("清理完成")
```

### 步骤5：验证图片引用完整性

```python
import os, re

assets_dir = "/Users/JY_openclaw/Documents/test_Karpathy/Assets"
md_dir = "/Users/JY_openclaw/Documents/test_Karpathy/raw"

available = set(f for f in os.listdir(assets_dir) if f != '.DS_Store')
missing = []
refs = 0

for md in os.listdir(md_dir):
    if not md.endswith('.md'):
        continue
    with open(os.path.join(md_dir, md)) as f:
        for m in re.finditer(r'!\[image\]\(([^)]+)\)', f.read()):
            refs += 1
            basename = os.path.basename(m.group(1))
            name_without_ext = basename.rsplit('.', 1)[0]
            has_match = any(name_without_ext in a for a in available)
            if not has_match:
                missing.append(basename)

print(f"References: {refs}, Missing: {len(missing)}")
if missing:
    print("Missing:", missing[:5])
else:
    print("✓ 所有图片引用完整")
```

## 每10篇导出流程

用户要求每10篇为一个任务流，完成后需要确认再继续。

使用方式：
1. 先调用技能，指定要导出的ENEX文件和筛选条件
2. 脚本会自动选择前10篇进行转换
3. 完成后展示结果，等待用户确认
4. 用户确认后，继续导出下一批10篇

## 文件结构

```
/Users/JY_openclaw/Documents/test_Karpathy/
├── raw/                    # Markdown文件
│   ├── 0000_笔记标题1.md
│   ├── 0001_笔记标题2.md
│   └── ...
└── Assets/                 # 图片资源
    ├── image_0000.png
    ├── image_0000.jpg      # 备用扩展名
    ├── image_0001.gif
    └── ...
```

## 经验总结

### 问题：图片顺序错乱
- **原因**：按XML中resource的顺序或按类型分组都无法保证正确
- **解决方案**：计算每个resource的MD5 hash，与en-media标签中的hash匹配

### 验证方法
对比原文en-media的type顺序与转换后的文件扩展名顺序，应该完全一致：

```
原文: gif -> gif -> gif -> png -> png -> gif -> png...
转换: gif -> gif -> gif -> png -> png -> gif -> png... ✓
```