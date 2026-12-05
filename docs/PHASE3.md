# Phase 3 交付说明：空格修复 + 条目切分 + Publications 解析

> 状态：**完成，等你审核**。产物 `output/03_items.json`（780 KB）+ `output/03_hyphen_review.csv`（13 条）+ `output/03_items.txt`（人工核对版）。
> 全量测试 **110 个通过**（Phase 1–3）。
> 方案见 [PHASE3_PLAN.md](PHASE3_PLAN.md)。

---

## 1. 按你批准的 5 项，逐项执行结果

| 批准项 | 执行情况 |
|---|---|
| ① 修 Phase 1 空格缺陷（39 行 / 385 空格） | ✅ 实测 **39 行、385 个空格、69 个 span**，结构零变化；修复前输出已归档 |
| ② subsection 加 `fragment_ranges` | ✅ 6 个子标题各有一条闭区间，含 page/block/line 与碎片下标 |
| ③ TXT 新格式（显式 Page/Block） | ✅ `02_sections.txt` 与 `03_items.txt` 都已改 |
| ④ 连字符：确定则合并、不确定保留 + 复核清单 | ✅ 115 处：合并 90、保留 12、不确定 13（进 CSV） |
| ⑤ 只做 Publications（320 条） | ✅ 320 条全部解析；其余 11 章只记录、不解析 |

> **勘误（Phase 4 v2 之后）**：这里的"其余 11 章只记录"已不适用——Phase 4 给 Work / Education
> 加了 parser，`03_items.json` 现在是 work 13 + education 2 + publications 320 = **335 条**；
> 其余 9 章仍只记录（在 cv.json 的 `raw_sections` 里）。
> Publications 的 320 条与字段未受影响（`verify` 仍 320=320）。

命令（三步，可重复执行）：

```bash
.venv/Scripts/python.exe -m cvparser.cli extract --txt     # Phase 1（含空格修复）
.venv/Scripts/python.exe -m cvparser.cli sections --txt    # Phase 2（含 fragment_ranges）
.venv/Scripts/python.exe -m cvparser.cli items --txt       # Phase 3（切条 + 解析）
```

---

## 2. 第一步：Phase 1 空格修复

### 2.1 做了什么

`pdf_reader.py` 从 `get_text("dict")` 换成 `get_text("rawdict")`，拿到**每个字符的坐标**，然后按规则重建文本：

```
相邻字符横向间隙 > 1.0pt，且两侧都不是数学字体 → 补一个空格
```

- 阈值依据：全文字符间隙双峰分布（词距 1.33–1.49pt、`⋆` 后 4.98pt），1.0 在空档正中；
- 排除 `CMMI/CMSY/CMR/CMEX` 数学字体：否则 `P I`（数学斜体间距 1.37pt）会被插成两个词；
- JSON Schema **完全不变**：还是 page→block→line→span，只是 `text` 值变对了。

### 2.2 逐项校验（你要的四项）

| 检查项 | 方法 | 结果 |
|---|---|---|
| 有没有丢字 | 修复前后每个 span 去掉空格后逐字符比较 | **0 处不一致** |
| 有没有换序 | 同上（字符序列必须完全相同） | **0 处** |
| 有没有多余空格 | 差异必须是"新文本 = 旧文本 + 空格" | 69 个 span 全部满足，共 +385 空格 |
| 有没有动到结构 | 逐 span 比对 size/font/flags/color/bbox | **0 处变化**；块/行/span 数量仍为 812/1379/5292 |

修复前后对照已保存：

- `output/archive/01_raw_before_spacefix.json`（修复前完整快照）
- `output/archive/02_sections_before_spacefix.json`
- `output/01_spacefix_diff.txt`（39 行逐条前后对照）

抽样（p12 专利条目）：

```
原: 2. UnitedStatesPatent(10722416B2),“Multi-posturelowerlimbrehabilitationrobot,”Zeng-GuangHou,...
新: 2. United States Patent (10722416B2), “Multi-posture lower limb rehabilitation robot,” Zeng-Guang Hou, ...
```

字段统计变化：字符数 120,076 → **120,461**（+385），其余全部不变。

### 2.3 加了防回归测试

`test_space_repair`：断言 `United States Patent (10722416B2)` 存在、`UnitedStatesPatent` 不存在；
`test_text_raw_keeps_original`：69 个被改动的 span 必须保留 `text_raw`（原始字符），且"去空格后与修复文本一致"。

---

## 3. 第二步：Phase 2 的两处增强

### 3.1 `fragment_ranges`（子标题 → 碎片区间）

每个 subsection 现在多一个字段，**闭区间**（两端都包含）：

```json
"fragment_ranges": [
  {"fragment_start": 12, "fragment_end": 200,
   "start": {"page": 13, "block": 13, "line": 0},
   "end":   {"page": 23, "block": 11, "line": 2}}
]
```

- 用 `fragment_start/end` 直接切 `section.content`，Phase 3 不用自己推算；
- 保留 `start/end` 的 page/block/line：**标题与正文同块时，line 是块内位置**（本 CV 的 6 个子标题都独占一块，line 都是 0）；
- 结构是**列表**：将来若出现不连续碎片，可放多段（当前数据各只有一段）；
- meta 里加了 `"range_semantics": "inclusive"` 明确闭区间。

6 个子标题的区间首尾相接、完整覆盖 326 个碎片（0-2 / 3-4 / 5-11 / 12-200 / 201-317 / 318-325），有测试守着。

### 3.2 TXT 格式

```
S11  Publications
  pages 13-30 / 835 lines / 326 fragments / status: whitelist
  heading: page 13 / block 0 / line 0
  subsection: S11.4 Referred Journal Papers (page 13 / block 13 / line 0; fragments 12-200)

  -- page 13 / block 14 / lines 0-1 --
  1. Zhenghua Ma, ...
```

章节 / 子标题 / 碎片 / 原文四级都在，Page 与 Block 显式标出。

---

## 4. 第三步：Phase 3 的实现

### 4.1 模块分工

```
02_sections.json ──► itemizer.py（只管切）──► items[] ──► publication_parser.py（只管解）──► 03_items.json
                                                                    ▲
                                                    01_raw.json（词表 + 加粗判断）
```

| 模块 | 行数 | 职责 | 不做什么 |
|---|---|---|---|
| `itemizer.py` | 196 | 把章节内容按起始规则切成条目 | 不认识作者/标题 |
| `textjoin.py` | 96 | 跨行拼接 + 连字符判定 | 不碰原始文本 |
| `parsers/publication_parser.py` | 284 | 从一条记录里抽字段 | 不负责切条 |
| `parsers/__init__.py` | 16 | 按 section_type 找解析器 | — |
| `items.py` | 176 | 总装：切条 → 解析 → 统计 | 不实现具体规则 |

**规则没有写死在通用模块里**：itemizer 只认三种通用形态（`numbered` / `bullet` / `keyvalue`），"哪个章节用哪种"放在 `config.SECTION_ITEM_RULES`；Publications 的编号连续性要求也只是配置里的一个布尔值。

### 4.2 核心函数

| 函数 | 作用 |
|---|---|
| `itemizer.build_items(section, rule)` | 按行流切条；返回 items / unparsed / warnings |
| `_match_start(...)` | 判定"这行是不是新条目"；numbered 且要求连续时，编号≠上一条+1 视为续行 |
| `_close_item(...)` | 收尾：算 refs（起止 page/block/line + pages）与 text_raw |
| `textjoin.join_lines(lines, vocab, review)` | 逐行拼接，处理断词/复合词/页码跨行 |
| `publication_parser.parse(item, vocab, self_name, span_lookup)` | 抽字段 + 定状态 |
| `_split_title` | 用引号定位标题；无引号的编著书用 `(Eds)` 定位；容忍 `’` 误用 |
| `_parse_venue` | 标题后到 `vol./no./pp./年份` 之前；会议条目剥掉地点与日期 |
| `_bold_self_in_item` | 跨 span、跨行拼接加粗文本，判断本人是否加粗 |
| `items.build_items(...)` | 总装 + 统计 + 生成复核清单 |

### 4.3 数据结构（`03_items.json` 单条）

```json
{
  "item_id": "S11-0010",
  "number": 1,
  "subsection_id": "S11.4",
  "subsection_title": "Referred Journal Papers",
  "refs": {"start": {"page": 13, "block": 14, "line": 0},
           "end":   {"page": 13, "block": 14, "line": 1},
           "pages": [13]},
  "lines": [{"page": 13, "block": 14, "line": 0}, {"page": 13, "block": 14, "line": 1}],
  "text_raw": "1. Zhenghua Ma, ... in com-\npliant robotic joints,” ..., accepted, 2026.",
  "text_normalized": "1. Zhenghua Ma, ... in compliant robotic joints,” ..., accepted, 2026.",
  "fields": {
    "authors": [{"name": "Zhenghua Ma", "is_self": false},
                {"name": "Long Cheng", "is_self": true, "bold": true}, ...],
    "title": "Torque-sensorless physical human-robot interaction in compliant robotic joints",
    "venue": "IEEE Robotics and Automation Letters",
    "venue_type": "journal",
    "volume": null, "issue": null, "pages": null, "article_no": null,
    "year": 2026, "doi": null, "note": "accepted"
  },
  "parse_status": "ok",
  "warnings": []
}
```

**原始文本与规范化文本分开存**：`text_raw` 保留换行和连字符，`text_normalized` 只用于展示/检索，规范化不覆盖原文。

---

## 5. 实际结果

### 5.1 切条

| 指标 | 结果 |
|---|---|
| 条目总数 | **320** |
| 子类分布 | S11.1 2 / S11.2 1 / S11.3 6 / S11.4 188 / S11.5 116 / S11.6 7 |
| 编号连续性 | 每个子类都是 1..N（116 条那个子类修正了假编号 228） |
| 切条警告 | 1 条（`expected 76, got 228`，即那个假编号，已按续行处理） |
| 未解析残留 | 0 |

### 5.2 完整性（遗漏 / 重复 / 错误拆分）

| 检查 | 结果 |
|---|---|
| 行覆盖 | Publications 835 行 = **829 条条目行 + 6 行子标题**，未覆盖 0、越界 0 |
| 重复归属 | 0 行被两条记录共用 |
| 跨页条目 | **0 条**（本 CV 的换页都落在两条论文之间，不存在跨页记录；itemizer 本身支持跨页，已用合成用例验证） |
| 疑似并条 | 含 2 个以上开引号的记录：**0** |
| 疑似断条 | 结尾不是句号/括号/引号的记录：**0** |
| 超长记录 | >600 字符：**0** |

### 5.3 字段解析（320 条统计）

| 字段 | 有值 | 占比 |
|---|---|---|
| title | 320 | 100% |
| venue | 320 | 100% |
| year | 320 | 100% |
| authors（合计 1498 位） | 320 | 100% |
| pages | 261 | 82% |
| volume | 209 | 65% |
| doi | 11 | 3.4% |

> DOI 少是 CV 本身就这样（大多数条目没写 DOI），不是抽取失败。

解析状态（**v1.3：连字符已固化**）：

| 维度 | 数值 | 说明 |
|---|---|---|
| `parse_status=ok` | **318** | 字段齐全、标题来自引号 |
| `parse_status=partial` | **2** | 编著书：标题由 `(Eds)` 推断 |
| `needs_review` | 0 | — |
| `review.required` | **2** | 只剩 2 条编著书（13 条连字符已按审核结论固化） |
| 完全成功（ok 且无需确认） | **318** | — |

> 13 条连字符的判定（7 合并 / 6 保留）写在 `config.HYPHEN_DECISIONS`，
> 原始文本仍保留在 `text_raw`；执行记录在 `output/03_hyphen_decisions.csv`。

### 5.4 黄金样本（6 条，逐字段人工核对过）

| 来源 | 类型 | 关键结果 |
|---|---|---|
| p13 blk14 | 期刊，跨行断词 | 标题拼回 `compliant`；venue `IEEE Robotics and Automation Letters`；note `accepted`；5 位作者 |
| p13 blk15 | in press + DOI | `doi=10.1109/TII.2026.3749278`；note `in press`；year 2026 |
| p24 blk2 | 会议 + 奖项 | venue 含 `Real-time`（连字符保留）；`Ålesund` 地点被剥掉；note `Best Paper Award`；7 位作者 |
| p13 blk2 | 编著书（无引号） | 标题 `Neural Information Processing`；venue `Springer Lecture Notes in Computer Science`；`volume=11301-11307` |
| p27 blk15 | 假编号 | 只出 1 条（#75，3 行）；`pages=223–228`；note `Best Paper Award`；下一条是 #76 |
| p22 blk13 | 引号打错（`’`） | 标题正常切出；venue `Mechanism and Machine Theory`；卷 46 期 11 页 1784–1795 |

### 5.5 连字符（115 处）

| 判定 | 数量 | 例 |
|---|---|---|
| 合并（判定为断词） | **90** | `intel-`+`ligence`→`intelligence`、`com-`+`pliant`→`compliant`、`Ma-`+`chine`→`Machine` |
| 保留（判定为复合词） | **12** | `sEMG-driven`、`short-term`、`human-robot`、`second-order`、`multi-robot` |
| 不确定 → 保留 + 复核 | **13** | `am-plification`、`series-parallel`、`meta-verse`、`light-based`、`wa-ter`… |

复核清单 `output/03_hyphen_review.csv`：每条给出 `item_id / page / block / kept_as / if_hyphenation / note`，你确认是断词就按右列改。

> 判定顺序是"先看带连字符的写法是否存在"——这样 `multi-robot`、`light-based` 这类**单词自带的连字符不会被删**（这是你特别要求的）。

---

## 6. 测试

```
Ran 110 tests in 8.837s
OK
```

| 文件 | 数量 | 覆盖 |
|---|---|---|
| `test_text_norm.py` | 16 | 清洗规则正例 + 反例 |
| `test_pdf_reader.py` | 25 | 基线、乱码、锚点、**空格修复**、text_raw 保真 |
| `test_sections.py` | 36 | 章节识别、覆盖率、**fragment_ranges** |
| `test_itemizer.py` | 13 | 切条（含假编号、跨块跨页合成用例）、编号连续、覆盖率 |
| `test_publication_parser.py` | 20 | 黄金样本 6 条、连字符、作者、加粗、可追溯性 |

---

## 7. 修改文件清单

| 文件 | 操作 | 说明 |
|---|---|---|
| `cvparser/pdf_reader.py` | **改** | rawdict + 字符级空格重建（Schema 不变） |
| `cvparser/sections.py` | **改** | 增加 `fragment_ranges`、`range_semantics` |
| `cvparser/config.py` | **增** | Phase 3 配置：路径、切条策略表、SELF_NAME |
| `cvparser/cli.py` | **增** | `items` 子命令、TXT 新格式、items 可读导出 |
| `cvparser/textjoin.py` | **新** | 跨行拼接 + 连字符判定 |
| `cvparser/itemizer.py` | **新** | 通用切条 |
| `cvparser/items.py` | **新** | 总装 + 统计 + 复核清单 |
| `cvparser/parsers/__init__.py` | **新** | 解析器注册表 |
| `cvparser/parsers/publication_parser.py` | **新** | Publications 字段解析 |
| `tests/test_itemizer.py` | **新** | 13 个用例 |
| `tests/test_publication_parser.py` | **新** | 20 个用例 |
| `tests/test_pdf_reader.py` | 改 | 更新字符基线（120461）、新增空格修复测试 |
| `tests/test_sections.py` | 改 | 新增 fragment_ranges 测试 |
| `output/archive/*` | 新增 | 修复前快照（对照用） |

---

## 8. 目前存在的问题

1. **DOI 只抽到 11 条**：CV 里确实少。其中 1 条写在句末括号里（`(DOI: 10.1109/MFI.2014.6997721)`），
   已单独提取到 `doi` 字段并修掉尾部误带的 `)`；`note` 为该括号去掉 DOI 后的剩余内容（此处为空，故 `null`），
   **`note_raw` 保留括号原文**，信息不丢。
2. **13 处连字符需人工确认**：其中约 6 处看着像断词（`am-plification`、`meta-verse`、`wa-ter`、`ma-chines`、`de-composition`、`diffeomor-phic`），其余是复合词。按你的要求保留原文并列出清单。
3. **会议 venue 偶尔带年份**：如 `Proceeding of The 2024 IEEE ...`，年份属于会议名的一部分，没有剥掉（剥掉反而错）。
4. **编著书的 venue 边界靠启发式**：`(Eds)` 之后取第一段做标题，个别出版社信息可能残留。
5. **`number` 是子类内编号**：不同子类都有 #75，跨子类唯一性靠 `item_id`（`S11-0272`）保证。
6. **只解析了 Publications**：其余 11 个章节没有条目化（`meta.skipped_sections` 里明确列出）。

---

## 9. 未来扩展的限制

- **换版 CV 的标题样式变化**：Phase 2 依赖"字号≥15 + 加粗"，若新 CV 改字号会触发 `unknown_headings`，不会静默丢内容，但需要人工确认类型。
- **没有引号的标题**（如编著书）依赖 `(Eds)` 模式，其他无引号格式需新规则。
- **作者分隔只按逗号**：若某位作者名里带逗号（如 `Smith, Jr.`），会被拆错。
- **词表策略依赖"同一个词在文中出现过两次以上"**：新 CV 若某个复合词只出现一次，会被判"不确定"进复核清单（保守，不会改错）。
- **没有做作者姓名消歧**（同名不同人）和机构抽取 —— 这些留给后续阶段。

---

## 10. 下一步（等你审核后）

1. 你确认 320 条的结果与 13 条连字符清单；
2. 再决定是否把 `itemizer` 推广到其他章节（每章一个 parser，切条策略已在 config 预留）；
3. Phase 4 再设计 `cv.json`（网页数据结构）。

**按你的要求，我在这里停下，不自动进入其他章节的解析开发。**
