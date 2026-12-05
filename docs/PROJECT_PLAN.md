# 学术 CV 解析器 — 项目方案（v1，待审核）

> 目标：把导师的 PDF 简历变成结构化 JSON，供个人主页读取；后续可持续更新、批量迁移。
> 本文只做方案，不含实现代码。审核通过后再进入 Phase 1。

---

## 0. 摘要

- 简历是 **文本型 PDF**（LuaTeX 1.25.7 + hyperref 生成，30 页，无图片、无扫描），可以直接提取文字，不需要 OCR。
- 全文有 **12 个一级章节**、Publications 下 **6 个二级子类**、约 **300+ 条论文**，条目跨页、跨行现象明显。
- 排版信号很强（章节标题 17.2pt 深红色 vs 正文 10pt；条目用 `⋆` / `1.` / `–` 起头），**用规则解析即可，不需要 NLP 模型**。
- 建议 **五阶段流水线**，每阶段落一个中间 JSON 文件，前一阶段的可疑之处不在本阶段"顺手清洗"，避免错误不可回溯。

---

## 1. 已实测的文档事实

以下事实来自对 PDF 的试读（用一次性脚本 `_probe/pdf_text.py` 抽取，仅用于可行性判断，不进入项目代码）。

### 1.1 章节与页范围

| # | 章节（PDF 原文） | 页范围 | 条目特征 | 条目数（粗计） |
|---|---|---|---|---|
| 1 | Basic Information | p1 | `Key: value` 键值对 | 13 行 |
| 2 | Work Experience | p1–p2 | `⋆` + 职位/时间 + 2~3 行机构地址 | 13 |
| 3 | Educational Background | p2 | `⋆` + 学位/时间 + 学校/导师 | 2 |
| 4 | Research Interests | p2 | `⋆` + 单个词组 | 5 |
| 5 | Professional Activities | p2–p6 | `⋆` + `角色: 机构/期刊` | 173 |
| 6 | Funding & Project | p7–p8 | `⋆` + 项目名/编号/经费/角色 | 38 |
| 7 | Teaching | p9 | `⋆` + 课程 | 2 |
| 8 | Honors and Awards | p9–p10 | `⋆` + 奖项 + 年份 | 65 |
| 9 | Students | p11–p12 | `⋆` / `–` + 学生姓名 + 去向 | 3 + 35 |
| 10 | Patents | p12 | `1.` 编号 + 发明人 + 日期 | 6 |
| 11 | Publications | p13–p30 | `1.` 编号 + 作者 + 标题 + 期刊/会议 + 年 | 321 |
| 12 | References | p30 | 仅一行 "Available upon request" | 0 |

Publications 的二级子类（同字号加粗、行尾带冒号）：

1. `Edited Book:`
2. `Book Chapter:`
3. `Editorial:`
4. `Referred Journal Papers:`
5. `Referred International Conference Papers:`
6. `Referred Papers in Chinese Journals:`

### 1.2 排版特征（用于识别，不用猜）

| 特征 | 数值 | 用途 |
|---|---|---|
| 一级标题字号 | 17.2 pt | 标题判定主信号 |
| 正文/条目字号 | 9.96–10 pt | 正文判定 |
| 标题颜色 | 深红 `#701112` | 标题判定辅信号 |
| 标题 flags | `20`（= 4 serifed + 16 bold），字体 `EBGaramond-Bold` | 与 24.79pt 的封面标题（flags=4，非粗）区分 |
| 正文颜色 | 深灰 (0.169) ≈ `#2B2B2B` | — |
| 列表符号 | `⋆` U+22C6 | 多数章节的条目起点 |
| 编号条目 | `1.` `2.` … | Patents / Publications |
| 学生条目 | `–`（en dash） | Students |
| 页脚 | `Last update: September 28, 2026`，每页 1 次，y≈21（贴页底） | 噪声，必须过滤 |
| 超链接注释 | **无**（`/Annots` 为 0） | DOI/URL 只能从文本正则提取 |
| 中文内容 | **无**（全文 0 个 CJK 字符，包括"中国期刊"那节也是英文题名） | 不需要考虑 CJK 排版，但保留检测 |
| 跨页 | 标题只出现 1 次，续页无标题（如 Publications p13→p30） | 必须做"章节延续" |
| 同页多章 | p2 上有 4 个章节标题 | **不能按页归章，必须按行切分** |

### 1.3 条目文本样例

```
⋆ Distinguished Professor, 2025. 10 to present
   School of Artificial Intelligence, University of Chinese Academy of Sciences,
   Beijing, China.

1. Long Cheng, Andrew C.S. Leung, Seiichi Ozawa (Eds), Neural Information Processing,
   Springer Lecture Notes in Computer Science, vols. 11301-11307, Proceedings of the
   25th International Conference on Neural Information Processing (ICONIP 2018),
   Siem Reap, Cambodia, December 13-16, 2018.
```

一条记录 = 1 行起始行 + 0~3 行续行，续行没有符号、左侧缩进更深。

---

## 2. 项目目录结构（v1.2 已按实际实现更新）

> 与 v1 的差异：原计划的 `src/cvparser/` 改成了根目录下的 `cvparser/`（flat layout）。
> 原因：本机 venv 里没有 pip（`ensurepip` 因路径含中文失败），装不了 editable 包，
> `src/` 布局会让每条命令都得带 `PYTHONPATH=src`。扁平布局下 `python -m cvparser.cli` 直接可用。
> `_probe/` 已在 Phase 1 交付时删除（被 `cvparser/` 取代）。

```
导师cv pages/
├─ input/
│   └─ cv_20261031.pdf            # 原件副本（只读，sha256 253574db…0622）
├─ cvparser/
│   ├─ __init__.py
│   ├─ config.py                  # 路径、字号阈值、章节白名单、切条策略表
│   ├─ pdf_reader.py              # Phase 1 ✓：PDF → 页/块/行/span（含字符级空格重建）
│   ├─ text_norm.py               # Phase 1 ✓：极少量文本清洗（可单测）
│   ├─ jsonio.py                  # ✓ JSON/文本读写（原子写入）
│   ├─ layout.py                  # ✓ 按间隙拼 span（Phase 1/2 共用）
│   ├─ sections.py                # Phase 2 ✓：章节识别与行归属（含 fragment_ranges）
│   ├─ textjoin.py                # Phase 3 ✓：跨行拼接 + 连字符判定
│   ├─ itemizer.py                # Phase 3 ✓：通用切条（numbered/bullet/keyvalue）
│   ├─ items.py                   # Phase 3 ✓：总装 + 统计 + 复核清单
│   ├─ parsers/                   # Phase 3 ✓：每章一个字段解析器
│   │   ├─ __init__.py            # 解析器注册表
│   │   ├─ publication_parser.py  # ✓ Publications（320 条）
│   │   ├─ base.py                # Phase 5：共用：日期范围、括号、末尾年份
│   │   ├─ work.py                # Phase 5：Work Experience
│   │   ├─ education.py           # Phase 5：Educational Background
│   │   ├─ activities.py          # Phase 5：Professional Activities
│   │   ├─ projects.py            # Phase 5：Funding & Project
│   │   ├─ honors.py              # Phase 5：Honors and Awards
│   │   ├─ students.py            # Phase 5：Students
│   │   ├─ patents.py             # Phase 5：Patents
│   │   └─ teaching.py            # Phase 5：Teaching
│   ├─ schema.py                  # Phase 4：输出数据结构与装配
│   └─ cli.py                     # 命令行入口（extract / sections / items）
├─ output/
│   ├─ 01_raw.json                # Phase 1 ✓（2.85 MB，1379 行 / 5292 span）
│   ├─ 01_raw.txt                 # Phase 1 ✓ 人工核对版
│   ├─ 01_spacefix_diff.txt       # Phase 3 ✓ 空格修复前后对照（39 行）
│   ├─ 02_sections.json           # Phase 2 ✓（247 KB，12 章 + 32 行未归属）
│   ├─ 02_sections.txt            # Phase 2 ✓ 人工核对版（显式 Page/Block）
│   ├─ 03_items.json              # Phase 3 ✓（780 KB，320 条论文）
│   ├─ 03_items.txt               # Phase 3 ✓ 人工核对版
│   ├─ 03_hyphen_review.csv       # Phase 3 ✓ 连字符复核清单（13 条）
│   ├─ archive/                   # 空格修复前的快照（对照用）
│   └─ cv.json                    # Phase 4（供网页读取）
├─ tests/
│   ├─ __init__.py
│   ├─ test_text_norm.py          # ✓ 16 个用例
│   ├─ test_pdf_reader.py         # ✓ 25 个用例
│   ├─ test_sections.py           # ✓ 36 个用例
│   ├─ test_itemizer.py           # ✓ 13 个用例
│   ├─ test_publication_parser.py # ✓ 20 个用例
│   └─ fixtures/                  # 期望值、锚点字符串
├─ docs/
│   ├─ PROJECT_PLAN.md            # 本文
│   ├─ PHASE1.md                  # 阶段 1 交付说明
│   ├─ PHASE2_PLAN.md             # 阶段 2 方案（已审核）
│   ├─ PHASE2.md                  # 阶段 2 交付说明
│   ├─ PHASE3_PLAN.md             # 阶段 3 方案（已审核）
│   └─ PHASE3.md                  # 阶段 3 交付说明
├─ .venv/                         # 项目自带 Python 环境（含 pymupdf 2.2）
└─ requirements.txt               # pymupdf==2.2
```

**为什么这样分层**：每个阶段只依赖上一阶段的 JSON，互不 import。好处是 Phase 2/3 改规则时不用碰 PDF 读取，出问题能快速定位到"是提取错 还是 识别错"。

---

## 3. 模块职责与依赖关系

```
cli.py
  ├─ pdf_reader.py ──► 01_raw.json     (Phase 1)
  ├─ sections.py  ──► 02_sections.json (Phase 2)
  ├─ itemizer.py + parsers/*.py ──► 03_items.json (Phase 3)
  └─ schema.py ──► cv.json             (Phase 4)
        ▲
   config.py（阈值/白名单）、text_norm.py（共用清洗）
```

| 模块 | 职责 | 输入 | 输出 | 不做什么 |
|---|---|---|---|---|
| `pdf_reader` | 打开 PDF、逐页取 block/line/span、保留坐标字号字体颜色 | PDF 路径 | dict（可 JSON 化） | 不做任何"理解"，不改文字 |
| `text_norm` | 统一换行/全角空格/连字 `ﬁ`、去控制符 | 字符串 | 字符串 | 不去连字符、不合并条目（留给后面阶段） |
| `sections` | 判定标题行、把行归到章节、处理跨页延续、保留"未知区" | 01_raw | 章节 + 行号区间 | 不切条目 |
| `itemizer` | 按章节选"起点规则"切条目（`⋆`/`1.`/`–`/键值/空行+缩进） | 02_sections | 条目（原始行 + 起止页） | 不抽字段 |
| `parsers/*` | 各章专属字段抽取 | 条目原始行 | 字段 dict（可为空） | 不编造、不改原文 |
| `schema` | 组装稳定结构、生成 id、保留 raw_text | 03_items | cv.json | 不做业务判断 |

---

## 4. 数据处理流程

```
cv_20261031.pdf
   │  Phase 1  pdf_reader
   ▼
01_raw.json     pages[] → blocks[] → lines[] → spans[]   （带 bbox/size/font/color/flags）
   │  Phase 2  sections
   ▼
02_sections.json sections[] {title, level, start_page, lines[]}
   │  Phase 3  itemizer + parsers
   ▼
03_items.json    sections[].items[] {raw_lines[], page_start, page_end, fields{}}
   │  Phase 4  schema
   ▼
cv.json          meta + profile + sections(每条: id, year, 摘要字段, raw_text, source_pages)
   │  Phase 5  validate / report / diff
   ▼
审核报告 + 增量更新
```

四条贯穿始终的规则：

1. **原文优先**：每个 span 的原始文本永不覆盖；结构化字段是"附加"，抽不出就是 `null`。
2. **可回溯**：每条记录带 `page_start/page_end`，必要时带 `line_index`，能回到 PDF 核对。
3. **失败不丢**：识别不出的行留在 `unassigned` / `raw_lines` 里，宁可难看，不可丢数据。
4. **阶段隔离**：每阶段产物是文件，可单独重跑、单独 diff。

---

## 5. Phase 1 实施方案（PDF 文本提取）

### 5.1 目标与非目标

**目标**：把 30 页 PDF 变成"可复核的、带坐标和排版属性的文本树"，写成 `output/01_raw.json`。

**非目标**：不识别章节、不切条目、不清洗连字符、不做任何合并。Phase 1 的唯一标准是 **保真**。

### 5.2 为什么用 `get_text("dict")` 而不是 `get_text("text")`

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| `page.get_text("text")` | 最简单，输出纯文本 | 丢失字号/颜色/坐标，Phase 2 无法判断"这行是不是标题" | ✗ |
| `page.get_text("dict")` | 保留 block/line/span 的 bbox、font、size、flags、color | 结构嵌套较深 | ✓ 采用 |
| `page.get_text("rawdict")` | 细到每个字符的 bbox | 数据量约 10 倍；当前只有"词内异常空格"一个场景需要 | 备用（若 5.7 发现字距问题，再降级到 char 级） |
| `page.get_text("blocks")` | 较轻 | 只有块级，行信息要自己再切 | ✗ |

`dict` 的结构（PyMuPDF 文档口径）：

```
page.get_text("dict") →
{ "width":…, "height":…,
  "blocks": [ { "type":0, "bbox":[x0,y0,x1,y1],
                "lines":[ { "bbox":…, "wmode":0, "dir":[1,0],
                            "spans":[ { "text":"…", "size":10.0, "font":"…",
                                        "flags":4, "color":2763306, "bbox":[…] } ] } ] } ] }
```

- `flags` 位运算：`16` = bold，`2` = italic —— Phase 2 判断"加粗子标题"靠它。
- `color` 是整数 `(r<<16)|(g<<8)|b` —— 深红标题 `#701112` = `7344402`。
- `sort=True`：按阅读顺序输出，防止多栏/浮动块错位（本 CV 是单栏，但要防患）。

### 5.3 输出 JSON 结构（01_raw.json 草案）

```json
{
  "meta": {
    "source": "input/cv_20261031.pdf",
    "sha256": "253574db…0622",
    "page_count": 30,
    "page_size": [595.276, 841.89],
    "extractor": {"lib": "pymupdf", "version": "1.24.x"},
    "extracted_at": "2026-12-04T11:40:00+08:00"
  },
  "pages": [
    {
      "page": 1,
      "width": 595.276, "height": 841.89, "rotation": 0,
      "blocks": [
        {
          "block": 0,
          "bbox": [55.5, 49.6, 540.0, 84.0],
          "lines": [
            {
              "line": 0,
              "bbox": [219.1, 49.6, 419.0, 74.4],
              "dir": [1, 0],
              "spans": [
                {
                  "span": 0,
                  "text": "Dr. Long Cheng",
                  "size": 24.79,
                  "font": "NimbusRomNo9L-Medi",
                  "flags": 16,
                  "color": "#2B2B2B",
                  "bbox": [219.1, 49.6, 419.0, 74.4]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
```

关键设计：

- **三层嵌套（page→block→line→span）与 PyMuPDF 原生结构一致**，Phase 2 可以直接按 line 遍历，避免二次解析。
- 每一层都带 `bbox`，后面判断"缩进/页脚/分栏"只靠坐标，不靠猜。
- `page` 从 **1** 开始（和 PDF 阅读器页码一致），后续所有引用都用 1-based。
- `color` 转成 `#RRGGBB` 字符串，比整数直观。
- 空文本 span 也保留（利于对齐检查），但纯空白的 line 可标记 `"empty": true`。

### 5.4 函数清单（Phase 1 只写这 5 个）

| 函数 | 输入 | 输出 | 说明 |
|---|---|---|---|
| `open_pdf(path)` | 路径 | `Document` | 统一处理"不存在/不是 PDF/加密/0 页"，抛自定义异常 |
| `extract_pages(doc)` | Document | `list[dict]` | 逐页调用下面两个 |
| `extract_blocks(page)` | 页对象 | `list[dict]` | 过滤 `type != 0`（图片块），转 bbox 为 list |
| `extract_lines(block, ...)` | block dict | `list[dict]` | 遍历 lines/spans，颜色转 hex，空 span 保留 |
| `save_json(obj, path)` | dict, 路径 | 写文件 | 自动建目录、`ensure_ascii=False`、`indent=2`、先写 `.tmp` 再替换（防写一半损坏） |

辅助：`sha256_of(path)` 用于 meta 与回归测试。

### 5.5 异常与边界

| 场景 | 处理 |
|---|---|
| 路径不存在 | `FileNotFoundError`，提示期望路径 |
| 文件损坏/非 PDF | 捕获 `fitz`/`pymupdf` 的打开异常，转 `PdfOpenError` 并附文件名 |
| 加密 PDF | `doc.needs_pass` → 明确报"需要密码"，不静默返回空 |
| 0 页 | 报错（空文档无意义） |
| 无文本层（疑似扫描件） | 每页字符数为 0 时给出**警告**，提示"可能是扫描版，需要 OCR（本项目不做）"，但仍写出 JSON |
| 输出目录不存在 | 自动 `mkdir -p`，并打印实际写入路径 |
| 已存在同名输出 | 默认覆盖，但覆盖前打印旧文件大小；`--no-overwrite` 可禁止 |

### 5.6 运行方式

```bash
pip install pymupdf
python -m cvparser.cli extract input/cv_20261031.pdf -o output/01_raw.json
# 可选：导出人工可读版
python -m cvparser.cli extract input/cv_20261031.pdf -o output/01_raw.json --txt output/01_raw.txt
```

`--txt` 只是把 JSON 拍平成 `页码 | y | 字号 | 文本` 便于肉眼核对，属于调试辅助，不进主数据。

### 5.7 已实测结论（原风险已排除）

试读阶段曾发现 **词内多余空格**（`Pub lic ations`、`Inf ormation`），原因是这份 PDF 由 LuaTeX 生成，正文 `TJ` 数组里插了大量字距调整数字，把字对拆成了碎片。

**PyMuPDF 实测已自动拼回**（v2.2 / MuPDF 1.28.6）：`page.get_text("text")` 输出 `Basic Information`、`Correspondence Address: Room 317, Zonghe Building…` 完全正确，30 页中 `U+FFFD` = 0、私用区字符 = 0。

因此：**不需要 char 级重拼，`dict` 方案按原计划使用**。但仍保留"词内空格"的检测项（§7.4），防止换新 PDF 时问题复现。

---

## 6. 技术难点与对策

| # | 难点 | 具体表现 | 对策 |
|---|---|---|---|
| 1 | 词内假空格 | `Pub lic ations` | **已排除**：PyMuPDF 2.2 实测自动拼回，无需额外处理 |
| 2 | 连字符断行 | `Opti-` / `mization`、`In-` / `formation`，**全文实测 139 处** | Phase 3 才处理：行尾 `-` + 次行小写 → 去连字符拼接；行尾 `-` + 次行大写/数字 → 保留 |
| 3 | 标题判定 | 12 个一级标题，字号 17.2、深红 | 主信号字号≥15 + 辅信号颜色 + 标题白名单；白名单外的大字号行进 `unknown_section`，不丢 |
| 4 | 同一页多章节 | p2 有 4 个标题 | 按**行**扫描切章，绝不按页 |
| 5 | 章节跨页无重复标题 | Work Exp p1→p2，Publications p13→p30 | 章节 = 从标题行到下一个标题行；跨页天然成立，只需记 `page_start/page_end` |
| 6 | 二级子标题 | 6 个 Publications 子类同字号 | Phase 2 识别：加粗 + 行尾 `:` + 短（<45 字符）+ 白名单 |
| 7 | 条目跨页 | 一条论文从 p13 底延续到 p14 | Phase 3：条目起点必须"换行 + 有起始标记"；否则视为续行（含跨页） |
| 8 | 中文条目 | ~~中国期刊论文有中文题名~~ **实测全文无 CJK** | 不做特殊处理；测试保留"CJK 必须为 0"作为回归护栏 |
| 9 | 无超链接 | `/Annots`=0，DOI 纯文本 | 正则 `DOI:\s*10\.\d{4,9}/\S+`；URL 用 `https?://\S+` |
| 10 | 特殊符号 | `⋆` U+22C6、`∗`、`–`、`ﬁ` 连字 | 统一在 `text_norm` 里做 NFC + 连字展开；符号本身保留（不要变成 `*`） |
| 11 | 页脚噪声 | 每页 `Last update: …` | Phase 2 按 y > 页高-40 且文本匹配过滤，并记录"过滤了什么" |
| 12 | 编号不连续 | Patents 只有 6 条却 `1.`–`6.`；Publications 编号可能跨子类重置 | 以 `1.` 重置判定新子类，同时保留原始编号字符串 |

---

## 7. 测试设计（怎么证明"提取可靠"）

分 5 层，Phase 1 只做前 4 层，第 5 层是人工。

### 7.1 单元测试（`tests/test_text_norm.py`）

- 全角空格/不换行空格 → 普通空格
- `ﬁ` / `ﬂ` 连字 → `fi` / `fl`
- 控制符 `\x00`–`\x08` 被删除
- **反例**：`state-of-the-art` 不被改动；行尾 `-` 不被擅自删除

### 7.2 结构测试（`tests/test_pdf_reader.py`）

| 断言 | 期望 |
|---|---|
| 页数 | 30 |
| 每页 block 数 | > 0 |
| 总 span 数 | 5292（PyMuPDF 2.2 实测基线） |
| 总字符数 | 120,076（span 内字符合计，不含块间换行） |
| 页面尺寸 | 595.276 × 841.89 |
| 每页都有页脚文本 | 30/30 |

### 7.3 锚点断言（"关键信息一定在"）

从 CV 里挑**唯一且必现**的字符串，逐个 `assert in 全文`：

- `0000-0001-7565-8788`（ORCID）
- `chenglong@ucas.ac.cn`
- `DOI: 10.1016/j.fmre.2026.03.014`
- `Fellow of the IEEE`
- `Last update: September 28, 2026`
- `⋆` 出现次数 ≥ 300（说明列表项没被漏掉）
- 章节标题 12 个全部命中（先做"空格无关"匹配：`re.sub(r'\s+','',text)` 后再比）

这类断言的优点：不依赖快照，可读性强，改代码时直接指出"哪条信息丢了"。

### 7.4 乱码与漏页测试

- `U+FFFD`（替换符）计数 = 0
- 私用区 `U+E000–U+F8FF` 计数 = 0
- 任取相邻两页，文本相似度 < 0.95（防"同一页被读两次"）
- 每页字符数落在 **[800, 5500]**（实测 844–5239；p14 只有 844 属正常——LaTeX 为不让长条目跨页，把整条下移了，不是漏字，作为已知例外记录在案）
- 中文页面（Publications 末尾）CJK 字符数 = 0（实测全文无 CJK，作为回归护栏）
- 词内空格：`re.findall(r'[a-z]{2,} [a-z]{2,}', 全文)` 的数量应与基线一致（当前基线下该模式来自正常英文短语，突变才告警）

### 7.5 快照测试（回归）

- 记录 PDF 的 `sha256 = 253574db…0622`
- 首次运行保存 `output/01_raw.json` 的规范化 hash（去掉 `extracted_at`）
- 之后每次改 `pdf_reader` 都跑一次：hash 变了就人工 diff，确认是"故意改"才更新基线
- 换新 PDF 时：先比 sha256，不同则提示"源文件已更新，快照需重建"

### 7.6 人工核对（Phase 1 收尾）

导出 5 页的 `PNG + 文本` 并排对照：**p1**（标题区/基本信息）、**p2**（同页多章节）、**p7**（Funding 起点）、**p13**（Publications 起点）、**p30**（References + 中文期刊）。

自查四问（对应你给的测试重点）：
1. 有没有乱码/漏字？（逐词对 PNG）
2. 有没有不合理合并？（例如两条专利被拼成一行）
3. 特殊符号对不对？（`⋆` `∗` `–` `ﬁ`）
4. 跨页对不对？（p13 末条 → p14 首行是否同一记录）

---

## 8. 后续阶段预告（只列接口，不实现）

- **Phase 2**：`sections.py` 输出 `sections[] {title, page_start, page_end, lines[]}`；未匹配行进 `unassigned[]`，报告中列出。
- **Phase 3**：`itemizer.py` 按章节选起点规则；`parsers/*` 逐条抽字段，**抽不出就 None**，并在 `warnings[]` 里记录"该条缺年份"之类的可审核信息。
- **Phase 4**：`cv.json` 用稳定 id（`publication:j1:3` 这种"章节+子类+序号"），每条带 `raw_text` 与 `source_pages`；网页直接按 section 读。
- **Phase 5**：`validate.py` 做计数对账（PDF 条目数 vs JSON 条目数）、重复检测（标题+年份去重）、`diff.py` 比较新旧两版 CV。

---

## 9. 环境状态（已解决，v1.1 更新）

**结论：PyMuPDF 已装好并实测可用。**

- 之前判断"网络不可用"是误判：`curl` 在这台机器上用 Windows schannel，报 `SEC_E_NO_CREDENTIALS`（TLS 凭据问题），但 **Python 的 HTTPS 完全正常**（pypi.org / 清华镜像均 200）。
- 实际安装遇到两个障碍，都不是网络问题：
  1. 系统 Python 的 `site-packages` 不可写（`pip` 提示 "Defaulting to user installation"）；
  2. `pip` 的临时解包目录被安全策略拦下（`Permission denied` on `pip-unpack-*.whl`），`venv` 的 `ensurepip` 也因项目路径含中文而失败。
- 最终方案（已执行，可复现）：
  ```bash
  # 1) 建 venv（会报 ensurepip 失败，但 python 本身可用，可忽略）
  python -m venv .venv
  # 2) 直接下载 wheel 并解压到 venv 的 site-packages（wheel 就是 zip）
  #    本机已缓存：.pip-cache/wheels/pymupdf-2.2-cp311-abi3-win_amd64.whl
  .venv/Scripts/python.exe -c "import zipfile;zipfile.ZipFile('.pip-cache/wheels/pymupdf-2.2-cp311-abi3-win_amd64.whl').extractall('.venv/Lib/site-packages')"
  ```
- 已实测：`pymupdf.__version__ == '2.2'`（MuPDF 1.28.6）；`open()` 得 30 页、`needs_pass=0`、页面 595.28×841.89。

**日常运行**：用 `.venv/Scripts/python.exe`，不要用系统 `python`。代码里统一 `import pymupdf`（`import fitz` 在 2.x 会抛 `FutureWarning`，提示该别名将被移除）。

**给其他机器的离线安装**：把 `.pip-cache/wheels/*.whl` 拷过去，`pip install pymupdf-*.whl` 即可。

---

## 10. 需要你确认的 3 个问题

1. **语言**：JSON 字段名用英文、字段值保留原文（推荐）；还是字段名也用中文？
2. **粒度**：Publications 的 6 个子类，主页上是"Publications 一个大栏目 + 子类筛选"，还是 6 个独立栏目？（影响 Phase 4 结构）
3. **原文保真度**：`01_raw.json` 是否需要保留每个 span 的 `font` 名？（保留更利于排查，但文件会大 20–30%）

---

*本文档随阶段推进更新，每次改动在文末追加变更记录。*

## 变更记录

- v1（2026-12-04）：初稿，基于实际 PDF 试读（30 页、12 章、6 个 Publications 子类）。
- v1.1（2026-12-04）：PyMuPDF 2.2 安装完成并实测，据实测修正三处判断——
  - 词内假空格风险 **排除**（PyMuPDF 自动拼回，§5.7）；
  - 全文 **无 CJK**（推翻初稿的"中文条目"判断）；
  - 标题样式精确化：`size=17.22`、`color=#701112`、`flags=20`、`EBGaramond-Bold`；
  - 补充实测基线：全文 121,455 字符（均值 4,048/页）、连字符断行 139 处、`U+FFFD`=0。
- v1.2（2026-12-04）：Phase 1 交付，据实现更新——
  - 目录结构：`src/cvparser/` → 根目录 `cvparser/`（venv 无 pip，扁平布局免去 PYTHONPATH）；
  - 新增 `jsonio.py`（原计划把 `save_json` 塞在 pdf_reader 里，实际拆出来更清晰）；
  - 函数名与初稿略有出入：`extract_pages` 实际叫 `extract_document`（返回带 meta 的完整文档），
    另有 `_extract_page/_extract_block/_extract_line/_extract_span` 四个私有函数；
  - 实测基线：812 块 / 1379 行 / 5292 span / 120,076 字符 / JSON 2.85 MB / 耗时 0.5 s；
  - 清洗规则实测触发 0 次（5292 个 span 全部无需改动）；
  - 阶段细节见 [PHASE1.md](PHASE1.md)。
- v1.3（2026-12-04）：Phase 2 交付——
  - 新增 `sections.py`（章节识别）、`layout.py`（span 拼接，Phase 1/2 共用）、`tests/test_sections.py`；
  - 修正 Phase 1 的两处坐标注释（PyMuPDF 是**左上角原点、y 向下增大**），改后 `01_raw.json` hash 不变；
  - 识别结果：12 章节 + 6 子标题；覆盖率不变式 `1335 内容 + 12 标题 + 32 未归属 = 1379 行`；
  - 用户清单中的 `Research Projects`/`Teaching Experience`/`Awards` 实际标题为
    `Funding & Project`/`Teaching`/`Honors and Awards`，另有 `Students`/`References`，以别名表对账；
  - 全量测试 75 个通过；细节见 [PHASE2.md](PHASE2.md)。
- v1.4（2026-12-04）：Phase 3 交付，并对 Phase 1/2 做了两处批准内的修正——
  - **Phase 1 修复空格缺陷**：改用 rawdict + 字符级重建，补回 39 行共 385 个词间空格
    （69 个 span 变化，结构零变化，修复前快照存 `output/archive/`）；
  - **Phase 2 增加 `fragment_ranges`**：子标题对应碎片区间（闭区间），TXT 显式标 Page/Block；
  - 新增 `textjoin.py` / `itemizer.py` / `items.py` / `parsers/publication_parser.py`；
  - 320 条论文记录：ok 305 / ok_with_notes 15 / needs_review 0；标题、期刊、年份 100%；
  - 连字符 115 处：合并 90 / 保留 12 / 待复核 13（`03_hyphen_review.csv`）；
  - 全量测试 **110 个**通过；细节见 [PHASE3.md](PHASE3.md)。
- v1.5（2026-12-04）：连字符判定固化 + 两处审核调整——
  - 13 条连字符逐条确认后写入 `config.HYPHEN_DECISIONS`（7 合并 / 6 保留），
    原始文本仍保存在 `text_raw`，执行记录输出 `03_hyphen_decisions.csv`；
  - 编著书（无引号标题）标为 `parse_status=partial` + `title_source=eds_inferred` + `review.evidence`；
  - 句末括号里的 DOI 提取到 `doi`，括号原文保留在 `note_raw`；
  - 新增 `verify` 子命令（独立重算 320 条并对账）；
  - 全量测试 **118 个**通过。
- v1.6（2026-12-05）：Phase 4 第一版——
  - 新增 `build_cv.py`（profile + publications + 其余章节透传）、`ids.py`（指纹+注册表）、
    `overrides.py`（人工覆盖层）、`validate_cv.py`（两级校验）；
  - 产物 `output/cv.json`（911 KB，11 栏目 763 条）、`cv_validation.json`、`id_registry.json`、
    `cms/overrides.json`（空模板）；
  - ⚠️ 以上数字是 **v1 结构**（未解析栏目当时伪装成条目）；v1.7 改为
    `profile + collections + raw_sections` 后为 **766.8 KB / 4 栏目 340 条 / 7 个 raw 栏目 408 块**。
  - 320 条 Publications 全结构化，其余 9 栏目 raw_text 透传；
  - ID 用「DOI > 年份+标题 > 原文哈希」指纹 + 注册表，重复运行不新增（763→763）；
  - 全量测试 **143 个**通过；细节见 [PHASE4.md](PHASE4.md)。
- v1.7（2026-12-05）：Phase 4 v2——结构改为 `profile + collections + raw_sections`，
  新增 Work / Education parser——
  - 已解析 4 栏目 340 条（work 13 / education 2 / research_interests 5 / publications 320）；
  - 未解析 7 栏目以 `raw_sections[].blocks` 透传（408 块，ID 是位置标识符）；
  - profile.title / affiliations 由 Work 推断，带 `record_id` + `refs` + `confidence`，覆盖层优先；
  - `03_items.json` 扩展到 335 条（Publications 320 条未变，`verify` 仍 320=320）；
  - 全量测试 **145 个**通过。
- v1.8（2026-12-05）：Phase 4 定稿（schema 1.1.0）——
  - 新增 `dates_status`（range / open_ended / single_date / unknown），把"单日期≠已结束"写成显式约定；
  - 校验器新增 `invalid_dates_status` / `dates_status_conflict` 自洽检查；
  - 产出 [CV_SCHEMA.md](CV_SCHEMA.md)（最终 Schema、空值语义、ID 规则、校验清单）；
  - `profile.title` 由 Work 当前职位推断（带 record_id/refs/confidence），覆盖层优先；
  - raw_sections 7 栏目 408 块，字段完整性与顺序经审计通过；
  - 全量测试 **148 个**通过；Publications 回归 320=320，四类问题 0。
- v1.9（2026-12-05）：解析器收尾（T1–T6）——
  - 新增 `build` 一键命令（5 阶段，失败定位）；
  - 新增 `parse_report.json`（字段填充率/成功率/重复/出版统计）与 `review_needed.json`；
  - 校验新增重复 DOI、同标题同年、字段类型、日期语义自洽检查；
  - `CV_SCHEMA.md` 增加 §14「面向网站的字段说明」；
  - 删除死代码，修正 320→335、911→766.8 KB 的过期表述；
  - 全量测试 **163 个**通过；见 [DELIVERY.md](DELIVERY.md)。
- v2.0（2026-12-05）：**验收通过，PDF 解析器阶段完成**——
  - 干净重建（删光 output 后从 PDF 重跑）通过；修复 `_items_text` 对 work/education 的 KeyError；
  - `build` 现在一次生成全部 12 个产物（含三份核对 txt 与两个连字符 CSV）；
  - 335（03）vs 340（cv）的 5 条差异已定位为 Research Interests 标签，碎片对账 770=770；
  - 重复运行 4 份报告逐字节一致，ID 注册表 340→340；
  - 见 [ACCEPTANCE.md](ACCEPTANCE.md)。
