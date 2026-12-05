# Phase 2 实施方案：章节识别与内容归属（待审核）

> 本文只做方案，不含实现代码。审核通过后再写 `cvparser/sections.py`。

---

## 1. 先审查 Phase 1（结论：可用，但有 1 处注释错误和 1 个必须考虑的结构事实）

### 1.1 输出结构确认

`output/01_raw.json`（2.85 MB）：

```
{ "meta": {source, source_sha256, page_count, page_size, extractor,
           normalizer_version, extracted_at, elapsed_seconds, stats, warnings},
  "pages": [ {page, width, height, rotation, blank,
              blocks: [ {block, bbox, lines: [ {line, bbox, dir, wmode, empty,
                                               spans: [{span, text, size, font,
                                                        flags, color, bbox}] } ] } ] } ] }
```

| 层级 | 字段 | Phase 2 是否会用到 |
|---|---|---|
| page | `page`（1 起）、`width`/`height` | 用 `page` 做页码引用 |
| block | `block`（页内序号）、`bbox` | 用 `block` 做块引用；`bbox` 暂不用 |
| line | `line`（块内序号）、`bbox`、`empty` | **关键**：行级切片 + 跳过空行 |
| span | `text`、`size`、`flags`、`color`、`font` | **关键**：判断标题（字号/加粗/颜色） |

字段命名统一为小写下划线、页码 1 起、坐标 2 位小数 —— Phase 2 直接沿用，不需要转换。

### 1.2 发现的问题

**问题 1（必须改注释，不影响数据）**：`pdf_reader.py` 的模块注释写「原点在页面左下角，y 越大约靠上」，**方向写反了**。

实测证据：标题 `Dr. Long Cheng` 的 `bbox[1]=49.43`（页面顶部），页脚 `Last update` 的 `bbox[1]=813.54`（页面底部），页面高 841.89。PyMuPDF 用的是**左上角原点、y 向下增大**。

数据本身完全正确（所有测试都基于真实坐标），只是注释会误导后续开发。建议改 `pdf_reader.py` 的模块 docstring 和 `docs/PHASE1.md` §2.2 共 2 处，**不改任何数据逻辑**。等你批准。

**问题 2（不是缺陷，但决定 Phase 2 的算法）**：**标题会和正文挤在同一个 block 里**。

实测：`p1 blk2` 这一个块有 10 行 —— 前 9 行是 Basic Information 的字段，第 10 行才是 `Work Experience` 标题。

这意味着：**block 边界 ≠ 章节边界**。Phase 2 必须在 **line 级**切片，输出"块碎片"（同一块里属于同一章节的连续行）。如果按块归属，`Work Experience` 标题会被错划进 Basic Information。

**问题 3（正常，仅说明）**：页脚是**独立的单行块**，每页 1 个，共 30 个，位置固定在 `y=813.54`。Phase 1 保留它是正确的（提取层不该做业务过滤），Phase 2 负责识别并归入"未归属"。

### 1.3 结论

Phase 1 输出**完全够用**，不需要重写或改字段。只需修 2 处注释（等批准）。

---

## 2. 章节清单：以实际内容为准（与你给的清单有出入）

你给的清单是"预期"，实际 PDF 里有 3 个名字不同，还多出 2 个章节。**以实际内容为准**：

| 你的清单 | 实际标题 | 页范围 | 说明 |
|---|---|---|---|
| Basic Information | `Basic Information` | p1 | 一致 |
| Work Experience | `Work Experience` | p1–2 | 一致 |
| Educational Background | `Educational Background` | p2 | 一致 |
| Research Interests | `Research Interests` | p2 | 一致 |
| Professional Activities | `Professional Activities` | p2–7 | 一致（注意跨到 p7） |
| Research Projects | **`Funding & Project`** | p7–9 | 名字不同 |
| Publications | `Publications` | p13–30 | 一致（跨 18 页） |
| Teaching Experience | **`Teaching`** | p9 | 名字不同 |
| Awards | **`Honors and Awards`** | p9–11 | 名字不同 |
| Patents | `Patents` | p12 | 一致 |
| — | **`Students`** | p11–12 | 清单里没有，实际存在 |
| — | **`References`** | p30 | 清单里没有，实际存在 |

**设计结论**：

- 输出里 **`title` 保留 PDF 原文**（`Funding & Project` 就是 `Funding & Project`，不改成 Research Projects）；
- 另给 **`section_type`** 作为规范键（`projects`、`teaching`、`awards`...），供网页和 Phase 3 使用；
- 你的清单名登记为 **别名**，用于"清单对账"：规则按别名能匹配上，就说明没漏。

这样既不改原文，又能对上你的预期。

---

## 3. 标题识别规则（三层）

### 3.1 第一层：主章节标题

实测：全文 `size >= 14` 的 span 一共 **14 个** —— 12 个章节标题（17.22pt）+ 2 行封面标题（24.79pt）。也就是说，正文里**没有任何一行**接近标题字号，阈值取 15 很安全（正文 9.96，余量 5pt）。

规则：

```
候选 = 该行任一 span 满足：size >= 15  且  flags & 16（加粗）
```

**为什么不用颜色做主判据**：颜色 `#701112` 是这份 PDF 的样式选择，换一版 CV 可能变色，规则就会失效。字号+加粗是排版语义，更稳。颜色只用来做**一致性校验**：命中的标题如果颜色不是 `#701112`，记一条 `style_warning`，但仍然认它是标题。

**为什么加粗这一条件不能省**：封面 `Curriculum Vitae` 是 24.79pt + `#701112`，但 `flags=4`（常规体）。只看字号会把它误判成章节。

判定后做**白名单对账**（别名归一：小写、去空格、`&`→`and`）：

| 情况 | `recognition_status` | 处理 |
|---|---|---|
| 命中白名单 | `whitelist` | 正常开新章节，`section_type` 按表映射 |
| 未命中白名单，但字号 ≥ 20 | `document_title` | **不开章节**，归入 `unassigned`（这是封面标题） |
| 未命中白名单，字号 15–20 | `unknown_heading` | **仍然开新章节**，`section_type="unknown"`，进 `diagnostics.unknown_headings` 等人看 |

最后一项是"不丢数据"原则：将来 CV 新增 `Invited Talks` 这类章节，程序不会漏掉，只会标记"需要人工确认类型"。

### 3.2 第二层：章节内子标题

Publications 下有 6 个二级标题，字号和正文一样（9.96），只能靠样式识别：

```
全行加粗  且  行尾是 ":"  且  首字符是大写字母  且  长度 < 60
```

实测命中 6 个，顺序正确：

```
Edited Book:
Book Chapter:
Editorial:
Referred Journal Papers:
Referred International Conference Papers:
Referred Papers in Chinese Journals:
```

**反例（关键）**：Students 里有 3 个也以冒号结尾的行：

```
⋆PhD Students:        ← 以 ⋆ 开头，不是大写字母
⋆Undergraduate Students:
⋆Alumni:              ← 这三行还不加粗
```

三条规则同时排除它们，说明规则是有效的，不是"碰巧对"。

### 3.3 第三层：噪声

页脚：正则 `^Last update:`，每页 1 个，共 30 个 → 记入 `unassigned`，`reason="footer"`。

（用文本匹配而不是 y 坐标：换一版 CV 日期会变但格式不变，`Last update` 比 `y=813.54` 稳定。）

### 3.4 明确不做的事

- 不用"标题必须独占一块"（p1 blk2 已证伪）
- 不用"标题前后必须有空行"（本 CV 没有这种规律）
- 不用大小写模糊匹配来认标题（避免 `PUBLICATIONS` 之类误判；白名单归一化只在"对账"阶段用）

---

## 4. 章节范围如何确定

**流式扫描，按行推进**（页 → 块 → 行），伪代码：

```
for 每个 page, block, line（按文档顺序）:
    text = 拼接该行所有 span

    if 匹配页脚:            → unassigned.append(reason="footer"); continue
    if 是主标题:            → 结束当前章节；开启新章节（heading 记在这一行）; continue
    if 当前无章节:          → unassigned.append(reason="before_first_section"); continue

    → 追加到当前章节的"块碎片"
```

**块碎片（block fragment）**：同一页、同一块内、属于同一章节的连续行合并成一条，记：

```json
{"page": 1, "block": 2, "line_start": 0, "line_end": 8, "text": "Name: Long Cheng\nCitizen: ..."}
```

这样正好解决 §1.2 的问题 2：`p1 blk2` 会拆成两条 —— Basic Information 的 0–8 行、以及 Work Experience 的标题行（标题行进 `heading`，不当正文）。

**三个边界情形**：

| 情形 | 处理 |
|---|---|
| 章节跨页 | 不做任何特殊处理 —— 下一个标题出现前一直延续，`end_page` 自然变大 |
| 页脚落在章节中间 | 跳过该行，不影响章节延续（页脚不算"结束信号"） |
| 标题后紧跟另一个标题（空章节） | 允许生成内容为空的章节，并记 `diagnostics.empty_sections` 提示 |
| 文档空白行 `empty=true` | 跳过，不产生碎片、不计字符 |

---

## 5. 数据结构（02_sections.json）

```json
{
  "meta": {
    "phase": 2,
    "source": "output/01_raw.json",
    "source_sha256": "253574db…0622",
    "rule_version": "2.0",
    "created_at": "2026-12-04T20:10:00+08:00",
    "stats": {
      "sections": 12,
      "subsections": 6,
      "lines_total": 1379,
      "lines_in_sections": 1335,
      "lines_heading": 12,
      "lines_unassigned": 32
    },
    "diagnostics": {
      "whitelist_missing": [],
      "unknown_headings": [],
      "style_warnings": [],
      "empty_sections": []
    }
  },
  "sections": [
    {
      "section_id": "S02",
      "title": "Work Experience",
      "section_type": "work",
      "level": 1,
      "recognition_status": "whitelist",
      "start_page": 1,
      "end_page": 2,
      "heading": {"page": 1, "block": 2, "line": 9, "text": "Work Experience"},
      "content": [
        {"page": 1, "block": 3, "line_start": 0, "line_end": 2,
         "text": "⋆ Distinguished Professor, 2025. 10 to present\nSchool of ..."},
        {"page": 1, "block": 4, "line_start": 0, "line_end": 1, "text": "..."}
      ],
      "block_count": 26,
      "line_count": 41,
      "char_count": 2103,
      "subsections": []
    },
    {
      "section_id": "S11",
      "title": "Publications",
      "section_type": "publications",
      "level": 1,
      "recognition_status": "whitelist",
      "start_page": 13, "end_page": 30,
      "heading": {"page": 13, "block": 0, "line": 0, "text": "Publications"},
      "content": [ … 326 条块碎片 … ],
      "block_count": 326, "line_count": 835, "char_count": 78221,
      "subsections": [
        {"subsection_id": "S11.1", "title": "Edited Book:",
         "start": {"page": 13, "block": 1, "line": 0},
         "end":   {"page": 13, "block": 3, "line": 2},
         "line_count": 3}
      ]
    }
  ],
  "unassigned": [
    {"page": 1, "block": 0, "line_start": 0, "line_end": 1,
     "text": "Dr. Long Cheng\nCurriculum Vitae", "reason": "before_first_section"},
    {"page": 1, "block": 23, "line_start": 0, "line_end": 0,
     "text": "Last update: September 28, 2026", "reason": "footer"}
  ]
}
```

### 字段作用与设计理由

| 字段 | 作用 | 为什么这么设计 |
|---|---|---|
| `section_id` | 章节稳定标识 `S01`… | 短、可读、可排序；`section_type` 才是跨版本稳定的语义键 |
| `title` | **PDF 原文标题** | 不改写原文；网页要显示 `Funding & Project` 就该显示原样 |
| `section_type` | 规范键（12 种 + `unknown`） | 换版本时标题可能微调，语义键不变，网页代码不用改 |
| `level` | 1=章节，2=子章节 | 现在只有两级，留着字段是为了将来加 `Invited Talks` 之类不破坏结构 |
| `recognition_status` | `whitelist` / `unknown_heading` | 让人一眼看出"这个章节是认识的还是猜的" |
| `start_page`/`end_page` | 页码范围 | 你的要求；也用于网页"第几页起" |
| `heading` | 标题行的精确位置 | 能回到 PDF 定位；也便于核对"标题是不是认错了" |
| `content[]` | 块碎片列表 | 见下方说明 |
| `block_count`/`line_count`/`char_count` | 体量与对账 | 测试用它验证"没丢没重" |
| `subsections[]` | 子标题及其行范围 | 只记录位置，不切条目（Phase 3 才切） |
| `unassigned[]` + `reason` | 未归属内容 | 你的硬要求：不许丢。`reason` 说明"为什么没归进去" |
| `meta.diagnostics` | 诊断信息 | 白名单缺失、未知标题、样式异常、空章节 —— 出问题时先看这里 |

### 一个关键取舍：`content` 存"引用+文本"，不存完整 span

两种做法：

| 方案 | 体积 | 优点 | 缺点 |
|---|---|---|---|
| A. 内嵌完整 span（连同 size/font/color/bbox） | ~2.8 MB（与 01 重复） | 单文件自足 | 数据重复，两份不一致时无法判断谁对 |
| B. 只存 `(page, block, line_start, line_end)` + 拼好的 `text` | ~600 KB | 不重复；行范围精确 | 要用样式时得回查 01_raw.json |

**推荐 B**。理由：Phase 3 真正需要的是"加粗的是作者名、斜体是期刊名"，这些必须看 span；与其复制一份，不如让 Phase 3 用 `(page, block)` 去 01_raw.json 取原始 span —— 相当于数据库的"外键"，一处修改处处生效。

`text` 字段仍然保留（拼接好的可读文本），这样即使不打开 01，也能人工审核和做简单正则。

---

## 6. 文件改动计划

| 文件 | 操作 | 内容 |
|---|---|---|
| `cvparser/sections.py` | **新增** | 全部 Phase 2 逻辑：规则常量、标题判定、流式切分、组装输出 |
| `cvparser/config.py` | **修改（只增不改）** | 增加 `HEADER_MIN_SIZE`、`HEADER_COLOR`、`FOOTER_PATTERN`、`EXPECTED_SECTIONS`、`SECTION_TYPE_ALIASES`、`SECTIONS_JSON` 路径 |
| `cvparser/cli.py` | **修改（只增不改）** | 增加 `sections` 子命令；`extract` 子命令一行不动 |
| `tests/test_sections.py` | **新增** | 见 §7 |
| `output/02_sections.json` | **新增产物** | — |
| `docs/PHASE2.md` | **新增（交付时）** | 阶段说明 |
| `docs/PHASE1.md`、`pdf_reader.py` | **修改 2 处注释** | 修正坐标方向描述（§1.2 问题 1，需你批准） |

`sections.py` 内部结构（都是纯函数，便于单测）：

| 函数 | 输入 | 输出 |
|---|---|---|
| `normalize_title(text)` | 标题原串 | 归一化串（小写、去空格、`&`→`and`），只用于对账 |
| `is_level1_heading(line)` | line dict | `bool` + 命中的 span |
| `heading_type(title)` | 标题文本 | `(section_type, recognition_status)` |
| `is_level2_heading(line)` | line dict | `bool` |
| `is_footer(text)` | 行文本 | `bool` |
| `line_text(line)` | line dict | 拼接并去首尾空白的字符串 |
| `build_sections(raw)` | 01_raw 的 dict | 02_sections 的 dict（纯函数，不碰文件） |
| `summarize(result)` | 结果 dict | 供 CLI 打印的摘要 |

`build_sections` 收 dict 而不是文件路径 —— 这样测试可以直接喂构造的数据（造一个含"标题 + 正文共块"的假页面），不必依赖真实 PDF。

---

## 7. 测试设计

### 7.1 核心不变式：每行恰好被处理一次（防丢、防重）

```python
covered = 所有 section.content 的行 ∪ 所有 heading 行 ∪ 所有 unassigned 的行
assert covered == 01_raw 里全部 1379 行（含空行的 ref 不算）
assert 无重复
```

这是整个 Phase 2 最重要的一条测试：只要它通过，就不可能出现"某段文字被吃掉"或"两条章节都包含了同一行"。

### 7.2 章节清单与页范围（12 条断言）

| 章节 | 页码 | 行数 | 块碎片 |
|---|---|---|---|
| Basic Information | 1 | 9 | 1 |
| Work Experience | 1–2 | 41 | 26 |
| Educational Background | 2 | 7 | 4 |
| Research Interests | 2 | 5 | 5 |
| Professional Activities | 2–7 | 199 | 191 |
| Funding & Project | 7–9 | 86 | 72 |
| Teaching | 9 | 3 | 3 |
| Honors and Awards | 9–11 | 93 | 93 |
| Students | 11–12 | 43 | 42 |
| Patents | 12 | 13 | 6 |
| Publications | 13–30 | 835 | 326 |
| References | 30 | 1 | 1 |

（以上是一次性预演脚本算出来的真实值，不是估计。）

### 7.3 内容交叉验证（不是只看"跑通"）

- `⋆` 在章节内的分布：Work 13 / Edu 2 / Research 5 / Activities 173 / Funding 38 / Teaching 2 / Honors 65 / Students 3 = **301**，与 Phase 1 的 `test_bullet_symbol_survived` 对齐
- 编号条目：Publications 321 + Patents 6 = **327**
- 子标题：Publications 恰好 6 个且顺序正确；Students 的 3 个 `⋆…:` **不得**出现在 subsections

### 7.4 误识别与边界

| 检查 | 期望 |
|---|---|
| 一级标题数量 | 恰好 12 |
| `Curriculum Vitae` 是否被当章节 | 否（`flags=4` 被排除） |
| `Edited Book:` 是否被当主章节 | 否（9.96pt < 15） |
| 页脚是否进正文 | 否，30 条全在 `unassigned` |
| 跨页是否被截断 | Work Experience 必须 `end_page=2`、Publications 必须 `end_page=30` |
| 空章节 | 无 |
| 白名单缺失 | 无 |

### 7.5 人工核对（对应你点名的页）

- **p1–p4**：5 个章节在同页/邻页开始，重点看 `p1 blk2` 是否被正确切成"9 行基本信息 + 1 行标题"
- **p13–p14**：Publications 起点、6 个子标题位置、p14 只有 3 条论文（已验证过的稀疏页）
- **p7、p9、p11、p12、p30**：其余章节起点，以及 References

核对方式：导出 `02_sections.txt`（章节名 + 页码 + 每行文本），与 PDF 逐段对照。

### 7.6 确定性

两次运行，去掉时间戳后逐字节比较（与 Phase 1 的 `test_determinism` 同思路）。

---

## 8. 风险与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| 换版 CV 后标题字号变化 | 标题识别失败 | 阈值 15 距正文 9.96 有 5pt 余量；`diagnostics.unknown_headings` 会提示 |
| 新增章节（如 Invited Talks） | 白名单对不上 | 规则仍开新章节，标 `unknown_heading`，不丢内容 |
| 颜色变化 | 若以颜色为必要条件则会失效 | 颜色只做校验，不做判据（§3.1） |
| 标题独占块的假设 | 本 CV 已证伪 | 算法按行扫描，不依赖块边界 |
| 子标题规则过宽 | 可能把正文里的 `Xxx:` 行误判 | 已用 Students 的 3 个反例验证；再加"全行加粗"条件 |
| 只记录引用不存 span | Phase 3 需回查 01 | 已在 §5 说明 Trade-off，Phase 3 用 `(page, block)` 取 |

---

## 9. 请你确认 4 件事

1. **章节名以实际为准**（`Funding & Project` / `Teaching` / `Honors and Awards`，外加 `Students` / `References`），并用 `section_type` 对账你原来的清单 —— 同意吗？
2. **`content` 用"块碎片引用 + 文本"（方案 B，~600 KB）**，不复制完整 span —— 同意吗？
3. **子标题只在 Phase 2 记录位置**，不切条目（留给 Phase 3）—— 同意吗？
4. 是否**顺手修 Phase 1 的 2 处坐标注释**（`pdf_reader.py` + `docs/PHASE1.md`）？

确认后我开始写代码。
