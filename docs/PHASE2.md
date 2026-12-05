# Phase 2 交付说明：章节识别与内容归属

> 状态：**完成，等你审核**。产物 `output/02_sections.json`（239 KB）+ `output/02_sections.txt`（人工核对版）。
> 方案见 [PHASE2_PLAN.md](PHASE2_PLAN.md)，Phase 1 见 [PHASE1.md](PHASE1.md)。

---

## 1. 本阶段完成了什么

把 30 页、1379 行的 PDF 文本切成 **12 个章节 + 6 个二级标题**，每一行都有明确归宿：

```
1379 行 = 12 行标题 + 1335 行章节内容 + 32 行未归属（2 行封面 + 30 个页脚）
```

无遗漏、无重复、无凭空多出的引用（有测试守着）。

---

## 2. 做了什么修改

| 文件 | 操作 | 说明 |
|---|---|---|
| `cvparser/sections.py` | 新增 | 全部 Phase 2 逻辑（377 行） |
| `cvparser/layout.py` | 新增 | 抽出来的"按间隙拼 span"工具（53 行） |
| `cvparser/config.py` | 修改（只增） | 加了 Phase 2 的阈值、白名单、别名表、输出路径 |
| `cvparser/cli.py` | 修改（只增） | 加了 `sections` 子命令；`extract` 逻辑一行未动 |
| `tests/test_sections.py` | 新增 | 35 个用例 |
| `cvparser/pdf_reader.py` | **只改注释** | 修正坐标方向描述 |
| `docs/PHASE1.md` | **只改文档** | 同上，附勘误说明 |

**Phase 1 的提取逻辑没有被改动。** 改完注释后重新跑了一遍，`01_raw.json` 去掉时间戳后 hash 与改之前**逐字节一致**（`7178196e650cb7b8…`）。

### 一个顺带的重构（需要向你说明）

Phase 1 的 `cli._flat_text` 里有一段"按 0.8pt 间隙补空格"的逻辑；Phase 2 也需要同样的拼接，否则会出现 `⋆Distinguished` 这种没有空格的串。

我把这段抽成了 `cvparser/layout.py`（`join_spans` / `line_text`），两边共用。这样**只有一份实现**，不会出现"Phase 1 的 txt 有空格、Phase 2 的文本没有"的不一致。

---

## 3. 核心逻辑解释

### 3.1 标题识别：为什么是"字号 + 加粗"

```python
for span in line["spans"]:
    if span["size"] >= 15.0 and span["flags"] & 16:   # 16 = 加粗位
        return span
```

- **不用颜色做主判据**：`#701112` 是这份 PDF 的样式选择，换一版 CV 可能变。字号+加粗是排版语义，更稳。
- **颜色拿来做校验**：命中的标题如果颜色不是 `#701112`，记一条 `style_warnings`，但仍然认它是标题。
- **加粗这一条不能省**：封面 `Curriculum Vitae` 是 24.79pt 同色，但 `flags=4`（常规体）。只看字号会把它误判成章节——这条有专门的测试 `test_cover_title_not_a_heading`。

分类之后有三种状态：

| 情况 | `recognition_status` | 处理 |
|---|---|---|
| 命中白名单 | `whitelist` | 正常开章节，`section_type` 按表映射 |
| 命中别名 | `alias` | 同上，但记一笔"这是别名命中的" |
| 白名单外、字号 15–20 | `unknown_heading` | **仍开新章节**，`section_type="unknown"`，进诊断 |
| 字号 ≥ 20 且不在白名单 | `document_title` | 不开章节，进 `unassigned` |

第三行是"不丢数据"的兜底：将来 CV 加个 `Invited Talks`，程序不会漏掉，只会标记"需要人工确认类型"。

### 3.2 章节范围：按行流式推进

```
for 页 → 块 → 行:
    页脚        → unassigned(footer)
    大字号粗体  → 关闭上一章，开新章（标题行进 heading）
    还没有章节  → unassigned(before_first_section)
    其余        → 追加到当前章节的块碎片
```

**为什么必须按行而不是按块**：实测 `p1 blk2` 一个块里有 10 行——前 9 行是 Basic Information 的字段，第 10 行才是 `Work Experience` 标题。按块归属会把标题划到上一章。

实际结果（`02_sections.txt` 节选）：

```
===== S01 Basic Information [p1] 9 行 / 1 碎片 (whitelist) =====
  [p1 blk2 L0-8]
    Name: Long Cheng
    Citizen: P.R. China
    ...
===== S02 Work Experience [p1-2] 41 行 / 26 碎片 (whitelist) =====
  [p1 blk3 L0-0]
    ⋆ Distinguished Professor, 2025. 10 to present
```

同一个 `blk2`，被正确切成"L0-8 归 S01"和"L9 是 S02 的标题"。

**跨页不做特殊处理**：章节一直延续到下一个标题出现，`end_page` 自然变大。`Professional Activities` 因此横跨 p2–p7，`Publications` 横跨 p13–p30。

### 3.3 子标题：四条规则同时满足

```python
长度 < 60  且  以 ":" 结尾  且  首字符大写  且  整行加粗
```

实测命中 Publications 的 6 个，顺序正确。**反例很关键**：Students 里有三行也以冒号结尾——

```
⋆PhD Students:
⋆Undergraduate Students:
⋆Alumni:
```

它们被"首字符必须大写"和"整行加粗"两条同时排除。测试 `test_students_labels_are_not_subsections` 专门守着这一点。

> 注意：子标题行**仍然算章节内容**（保留在 `content` 里）。如果把它从内容里拿掉，覆盖率就对不上了。

### 3.4 为什么不复制 span

`content` 存的是 `(page, block, line_start, line_end)` + 拼好的文本，而不是把 `size/font/color/bbox` 再抄一份。

- 代价：Phase 3 要用样式时，得回查 `01_raw.json`（0.5 秒）
- 收益：239 KB 而不是 2.9 MB；不会出现"两份数据不一致、说不清谁对"

引用是**可追溯**的：`(page, block, line_start, line_end)` 精确到行，`heading` 也带完整位置。

---

## 4. 怎么运行

```bash
# 先跑 Phase 1（已有产物可跳过）
.venv/Scripts/python.exe -m cvparser.cli extract --txt

# Phase 2
.venv/Scripts/python.exe -m cvparser.cli sections --txt
```

输出：

```
[1/2] 读取 output/01_raw.json
      共 30 页，1379 行
[2/2] 识别结果：
      识别章节 12 个，子标题 6 个
      ID   标题                          页              行    碎片  状态
      S01  Basic Information           p1             9     1  whitelist
      ...
      未归属 32 行（before_first_section 2、footer 30）
      写出：output/02_sections.json（238.9 KB）
```

没跑过 Phase 1 时会给明确提示，而不是抛 `FileNotFoundError`：

```
[错误] 找不到 output/01_raw.json，请先运行：python -m cvparser.cli extract
```

测试：

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -t . -v
```

---

## 5. 实际测试结果

### 5.1 全量测试：75 个通过

```
Ran 75 tests in 8.281s
OK
```

（Phase 1 的 40 个 + Phase 2 的 35 个）

Phase 2 的 35 个分五组：

| 组 | 用例 | 测什么 |
|---|---|---|
| `TestNormalizeTitle` | 3 | 大小写/空格/`&` 归一 |
| `TestHeadingRules` | 6 | 白名单、封面排除、未知标题、`document_title`、别名 |
| `TestSubsectionRule` | 4 | 加粗+冒号命中；`⋆…:`、半行加粗、超长行被拒 |
| `TestBuildSectionsSynthetic` | 9 | 共块切分、页脚穿插、空行、首章前内容、子标题位置 |
| `TestRealDocument` | 13 | 下面的真实数据断言 |

### 5.2 识别结果（12 个章节，与预演完全一致）

| ID | 标题 | section_type | 页 | 行 | 碎片 |
|---|---|---|---|---|---|
| S01 | Basic Information | `basic_info` | 1 | 9 | 1 |
| S02 | Work Experience | `work` | 1–2 | 41 | 26 |
| S03 | Educational Background | `education` | 2 | 7 | 4 |
| S04 | Research Interests | `research_interests` | 2 | 5 | 5 |
| S05 | Professional Activities | `professional_activities` | 2–7 | 199 | 191 |
| S06 | Funding & Project | `projects` | 7–9 | 86 | 72 |
| S07 | Teaching | `teaching` | 9 | 3 | 3 |
| S08 | Honors and Awards | `awards` | 9–11 | 93 | 93 |
| S09 | Students | `students` | 11–12 | 43 | 42 |
| S10 | Patents | `patents` | 12 | 13 | 6 |
| S11 | Publications | `publications` | 13–30 | 835 | 326 |
| S12 | References | `references` | 30 | 1 | 1 |

### 5.3 覆盖率（最关键的验证）

```
全部行: 1379 | 已覆盖: 1379 | 去重后: 1379
遗漏: 0 | 多余: 0 | 重复: 0
```

这条测试的意思是：**随便挑一行，它必然属于且只属于一个地方**（某个章节的正文、某个标题、或未归属）。

### 5.4 内容交叉验证

| 检查 | 结果 |
|---|---|
| `⋆` 条目总数 | 301，与 Phase 1 的 `test_bullet_symbol_survived` 一致 |
| `⋆` 分布 | 13 / 2 / 5 / 173 / 38 / 2 / 65 / 3（Work/Edu/Research/Activities/Funding/Teaching/Honors/Students） |
| 编号条目 | Publications 321 + Patents 6 = 327 |
| 子标题行数之和 | 7+4+14+447+348+15 = **835**，正好等于 Publications 的总行数（说明子标题区间不重叠、不漏段） |
| 诊断信息 | 全部为空（无未识别标题、无缺章、无样式异常、无重复标题） |

> **勘误（Phase 3 发现）**：Publications 实际是 **320 条**，不是 321 条。
> 那 321 是"以数字开头的行"的计数，其中 `p27 blk15` 的 `228.` 是上一条页码
> `pp. 223–228` 被行内断开的续行，不是第 228 条论文。
> Phase 2 本身没有统计条目数（它只数行），所以 02_sections.json 里的数据是对的，
> 只是这里的交叉验证口径写错了。修正后的分项：2/1/6/188/**116**/7 = 320，
> 详见 [PHASE3.md](PHASE3.md) §5.1。

### 5.5 与 PDF 原文对照（你点名的页）

**p1–p4：同页/邻页挤了 5 个章节**

| 章节 | 标题位置 | 核对结果 |
|---|---|---|
| Basic Information | p1 标题 → p1 blk2 L0-8 | 9 行字段（Name/Citizen/Address/Email/Tel/Fax/ORCID/Homepage/主页链接），与页面一致 |
| Work Experience | p1 blk2 **L9**（和上一条同一块！） | 正确切开，标题归 S02，未混进 S01 |
| Educational Background | p2 | 2 条学位记录 |
| Research Interests | p2 | 5 条 |
| Professional Activities | p2 起 | 173 条，一路延续到 p7 |

**p13–p14：Publications 起点与稀疏页**

渲染 p13 与 `02_sections.json` 逐段对照：

| 子标题 | 页面上的条目数 | 识别结果（行数） | 一致 |
|---|---|---|---|
| `Edited Book:` | 2 条 | 7 行 = 1 标题 + 2×3 行 | ✓ |
| `Book Chapter:` | 1 条 | 4 行 = 1 标题 + 1×3 行 | ✓ |
| `Editorial:` | 6 条 | 14 行 | ✓ |
| `Referred Journal Papers:` | p13 起 1–8 号 | 447 行，跨到 p23 | ✓ |
| `Referred International Conference Papers:` | p23 起 | 348 行 | ✓ |
| `Referred Papers in Chinese Journals:` | p30 | 15 行 | ✓ |

p14 的内容被识别为 3 条独立碎片（编号 9、10、11），与上一阶段渲染图一致——**没有把跨页的同一条论文拆成两条**，也没有把三条粘成一条。

### 5.6 确定性

同一份输入连续构建两次，去掉 `created_at` 后 JSON **完全一致**（`test_deterministic`）。

---

## 6. 目前存在的问题

1. **`sections.py` 377 行偏长**。目前逻辑都还内聚（规则 + 切分 + 组装），拆开反而要来回跳文件。等 Phase 3 的 `itemizer.py` 进来后，如果 `sections.py` 继续膨胀，再考虑把"规则判定"和"流式切分"分成两个文件。
2. **白名单是硬编码的 12 个标题**。这是有意的（换版 CV 时能立刻发现"标题变了"），但也意味着**改标题必须改代码**。如果以后 CV 频繁改版，可以改成读一个 `sections.json` 配置表——现在还不值得。
3. **`unknown_heading` 没有自动兜底命名**。新增章节会显示 `section_type="unknown"`，需要人工确认。这是"宁可标记、不要猜"的取舍。
4. **`text` 里保留了原始换行**（`\n` 分隔），没有合并成一段。Phase 3 解析论文时要注意：一条记录可能带 2–3 个 `\n`。
5. **`document_title` 分支目前是死代码**（本 CV 封面不加粗）。留着是为了换版 CV 时不至于把封面当章节。

---

## 7. 下一阶段（Phase 3）要做什么

Phase 3 的入口就是 `02_sections.json` 的 `content` 碎片。核心问题清单已经能看到：

1. **条目起点规则按章节不同**：`⋆`（8 个章节）、`1.`（Publications/Patents）、`–`（Students 的导师列表）、`Key: value`（Basic Information）。
2. **续行判定**：没有起始符号的行 = 上一条的续行；跨页时要能连上（`p13 blk?` → `p14 blk0`）。
3. **连字符断行**（139 处）：`Opti-` + `mization` → 拼回 `Optimization`，但要放过 `state-of-the-art`。
4. **Publications 的字段**：作者（加粗的是他本人）、标题（引号内）、期刊/会议（斜体）、卷期页、年份、DOI。这些都要回查 `01_raw.json` 的 span 样式。
5. **Patents 以日期结尾**，格式和其他章节完全不同，需要独立解析器。

---

## 8. 等你确认三件事

1. `02_sections.json` 的字段够不够用（尤其 `content` 的碎片粒度、`subsection` 的位置信息）？
2. `02_sections.txt` 的格式要不要调（现在是"章节 → 子标题 → 碎片位置 → 文本"）？
3. Phase 3 是否按"每章一个解析器（`parsers/*.py`）+ 一个通用 `itemizer.py`"来做？还是先只做 Publications（最大头）验证思路？

确认后进 Phase 3。
