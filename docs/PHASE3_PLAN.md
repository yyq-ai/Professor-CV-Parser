# Phase 3 设计方案：通用切条 + Publications 解析（待审核）

> 只做设计，不含实现代码。审核通过后先改 Phase 1 的空格缺陷，再写 `itemizer.py` 与 `publication_parser.py`。

---

## 一、先回答你的问题：现有 JSON 够不够

### 1.1 碎片粒度：**已达标，只有 1 个必要例外**

我把 770 个 fragment 逐个和 Phase 1 的 block 对照：

| 情况 | 数量 |
|---|---|
| fragment 正好等于一个完整 block | **769** |
| fragment 是一个 block 的一部分 | **1** |

唯一的例外是 `p1 blk2`：这个 block 有 10 行（9 行 Basic Information 字段 + 第 10 行 `Work Experience` 标题）。要按块整取，就只能把标题错划给上一章。所以这里切成了 `L0–8`（归 S01）+ `L9`（标题，归 S02）。

结论：**Phase 2 没有"随意拆分句子或行"**。它只在章节边界必须切开时才切，其余一律整块保留。这个例外应该保留，并在文档里写明。

### 1.2 可追溯性：**100% 满足**

我把每个 fragment 的 `text` 重新按 `(page, block, line_start…line_end)` 回查 `01_raw.json` 拼了一遍：

```
770 / 770 完全一致（不一致 0）
```

也就是说每个 fragment 都能精确回到原始 PDF 的页码、block ID、行区间。

### 1.3 subsection：位置信息够了，但关联是"隐式"的

现有 6 个子标题都记录了 `start {page, block, line}`，而且它们**都独占一个 block**（每块 1 行），所以不存在"标题和正文同块"的模糊情况：

```
S11.1 Edited Book                              p13 blk1  L0   (该块 1 行)
S11.2 Book Chapter                             p13 blk4  L0   (该块 1 行)
S11.3 Editorial                                p13 blk6  L0   (该块 1 行)
S11.4 Referred Journal Papers                  p13 blk13 L0   (该块 1 行)
S11.5 Referred International Conference Papers p23 blk12 L0   (该块 1 行)
S11.6 Referred Papers in Chinese Journals      p30 blk5  L0   (该块 1 行)
```

但 `content` 里的 fragment **没有字段说明自己属于哪个子标题**，需要 Phase 3 自己按"起始位置排序"去推。这不算缺陷，但把关系显式化只需要 6 个字段，能省掉一堆推断代码，也方便你人工核对。

**最小修改建议（可选）**：给每个 subsection 加一个 `fragment_range: [起始下标, 结束下标]`，指向 `section.content` 的索引区间。

---

## 二、审计中发现的两个问题（必须先处理）

### 问题 A：**39 行的词间空格丢失**（真实数据缺陷，影响 Phase 3）

**现象**（`02_sections.json` 里的原文）：

```
2. UnitedStatesPatent(10722416B2),“Multi-posturelowerlimbrehabilitationrobot,”Zeng-GuangHou,WeiqunWang,...
7. ZixinHuang, JunjieLu, ChengsongYu, MengliSui, JieCao, HaoLiu, PengHuang, Long Cheng, ...
⋆RecipientofOutstandingPostGraduateLectureAward(“ModernControlTheory”), UniversityofChineseAcademy...
```

**原因**：这些行在 PDF 里**没有空格字形**，词距是靠字距调整（kerning）实现的。PyMuPDF 只能把整行合成一个 span，`"".join()` 出来就是粘在一起的。有空格字形的行（大部分）则正常。

**影响**：Publications 的作者列表、Patents 的专利名、部分获奖条目全部粘连 —— **Phase 3 无法切分作者**。这是必须先修的。

**修复方案（最小）**：在 Phase 1 的 `_extract_span` 里，用 `rawdict` 拿到的**字符级坐标**重建文本：

```
遍历一行内的每个字符：
    与上一个字符的横向间隙 > 1.0pt 且两侧都不是数学字体 → 补一个空格
```

**为什么阈值取 1.0pt**：全文字符间隙呈双峰分布，中间有明显空档：

| 间隙 | 次数 | 含义 |
|---|---|---|
| 0.79pt | 1 | 单个特殊字距 |
| 1.33–1.49pt | 385 | **词间空格** |
| 4.98pt | 301 | `⋆` 与正文之间的间隙 |

任何落在 0.85–1.30 的阈值结果都一样，1.0 取在空档正中。

**为什么排除数学字体**：`CMMI10` 里的 `P I` 是数学斜体间距（实测 1.37pt），按阈值会被误插成 `P In`。排除 `CMMI/CMSY/CMR/CMEX` 后，这个误判消失。

**实测影响面**（已验证）：

| 指标 | 数值 |
|---|---|
| 需要修复的行 | **39 行**（1379 行的 2.8%） |
| 新增空格 | **385 个** |
| 抽查结果 | 全部是真词粘连，无 URL/DOI 被破坏 |

修复后的样子：

```
2. United States Patent (10722416B2), “Multi-posture lower limb rehabilitation robot,” Zeng-Guang Hou, Weiqun Wang, ...
7. Zixin Huang, Junjie Lu, Chengsong Yu, Mengli Sui, Jie Cao, Hao Liu, Peng Huang, Long Cheng, ...
```

> **注意**：这改的是 Phase 1 的**文本值**，不改 JSON 结构、不改任何字段。改完要重跑 Phase 1 和 Phase 2，更新基线数字（字符数会 +385 左右）。**需要你批准**。

### 问题 B：**Publications 实际是 320 条，不是 321 条**（统计口径错误）

Phase 2 交付文档里我写"Publications 321 条"，那是我用正则数"以数字开头的行"得到的。实际检查发现有一处是**假编号**：

```
p27 blk15:
  L0: 75. Chenguang Yang, ... “Neural learning enhanced teleoperation control of robots with uncertainties,”
  L1: Proceedings of The 9th International Conference Human System Interaction, Portsmouth, UK, July 6–8, 2016, pp. 223–
  L2: 228. (Best Paper Award)
```

`228.` 不是第 228 条论文 —— 它是上一条**页码 `pp. 223–228` 被行内断开**的续行。所以：

| 子类 | 真实条数 |
|---|---|
| Edited Book | 2 |
| Book Chapter | 1 |
| Editorial | 6 |
| Referred Journal Papers | 188 |
| Referred International Conference Papers | **116**（不是 117） |
| Referred Papers in Chinese Journals | 7 |
| **合计** | **320** |

**这正好给 itemizer 提了个醒**：不能"见数字就算新条目"，必须校验编号连续性（75 之后应该是 76，来了 228 就判定为续行）。

---

## 三、Phase 3 架构：谁负责什么

```
02_sections.json
      │
      ▼
 itemizer.py          「切」：把章节里连续的文本行切成候选条目
      │                不知道什么是作者、标题，只管"从哪到哪是一条"
      ▼
 items[] （含 refs + 原始文本）
      │
      ▼
 publication_parser.py 「解」：只认 Publications，从条目文本里抽字段
      │                不负责切条，只负责理解
      ▼
 03_items.json
```

### 3.1 `itemizer.py`（通用，与章节无关）

**职责**：把章节的 `content`（块碎片）展开成**行流**，按"条目起始规则"切分，输出条目列表。**不做任何字段识别。**

| 输入 | 输出 |
|---|---|
| `section` dict（含 content 碎片、subsections） | `items[]`：每条含 `lines[]`、`refs`、`subsection_id`、`text_raw`、`text_joined` |

**为什么按行而不是按块**：`p27 blk15` 一个块里有"条目 75 的 2 行 + 1 行假编号"，必须能切在块的中间。

**条目起始规则**（按 `section_type` 选策略）：

| section_type | 起始标志 | 例 |
|---|---|---|
| `publications` | `^\d{1,3}\.\s` **且编号连续** | `1. Zhenghua Ma...` |
| `patents` | `^\d{1,3}\.\s` | `1. United States Patent...` |
| `basic_info` | `^[A-Z][A-Za-z ]+:` | `Name: Long Cheng` |
| 其余 8 个章节 | `^⋆` | `⋆ Distinguished Professor...` |

> 首版只启用 `publications`，其余规则写好接口但先不接（按你的要求"先验证再推广"）。

**连续性校验（关键）**：只有当编号 == 上一条编号 + 1 时才算新条目；否则判定为续行，并记一条 warning `number_out_of_sequence`。这样 `228.` 会被正确吞进第 75 条。

**跨块/跨页**：因为是对"行流"切分，跨块和跨页天然支持，不需要特判。

### 3.2 `publication_parser.py`（只管 Publications）

**职责**：接收一条 item，输出结构化字段。不做切分。

处理顺序（每一步都能单独测试）：

| 步骤 | 做什么 | 例 |
|---|---|---|
| 1. 去编号 | 去掉开头的 `N. ` | `1. Zhenghua Ma, ...` → `Zhenghua Ma, ...` |
| 2. 拼行 | 处理行尾连字符（见 §3.3） | `intel-\nligence` → `intelligence` |
| 3. 作者 | 取第一个 `“` 之前，按 `,` 切分 | `Zhenghua Ma, Long Cheng, Xinyu Wu` |
| 4. 标题 | 第一个 `“` 到配对 `”` 之间 | `Torque-sensorless ... robotic joints` |
| 5. 期刊/会议 | `”` 之后到 `, vol.` / `, no.` / 年份 之前 | `IEEE Robotics and Automation Letters` |
| 6. 卷/期/页/DOI | 正则 | `vol. 44` / `no. 6` / `pp. 750–768` / `DOI: 10.xxxx/yyy` |
| 7. 年份 | 文本里最后一个 `\b(19|20)\d{2}\b` | `2026` |
| 8. 备注 | 末尾括号 | `(Best Paper Award)` |
| 9. 本人标记 | 用 span 加粗信息判断哪些作者是 Long Cheng | 见下 |

**为什么第 9 步要看 span**：`Long Cheng` 在作者列表里是**加粗**的（PDF 用粗体标本人）。这正是 Phase 2 只存引用、不复制 span 的价值 —— 需要样式时按 `(page, block)` 回查 `01_raw.json`。

**字段抽不出就留 `null`**，并在 `warnings` 里记原因，绝不编造。

### 3.3 连字符拼接：一个已知的坑

Publications 里有 **115 处**行尾连字符（在空格缺陷修复**之前**统计，修复后需重算）。它们混着两类：

```
intel-ligence  → intelligence      （TeX 自动断词，去掉连字符）
com-pliant     → compliant         （断词）
Ma-chine       → Machine           （断词）
light-based    → light-based       （复合词，保留连字符）
sEMG-driven    → sEMG-driven       （复合词）
series-parallel                    （复合词）
```

**规则**（用全文词表判断，实测成功率）：

1. 拼接后的词（`compliant`、`machine`）在文中其他地方出现过 → **去连字符** —— 命中 **87** 处；
2. 带连字符的形式（`sEMG-driven`、`short-term`、`human-robot`、`second-order`）文中出现过 → **保留连字符** —— 命中 **10** 处；
3. 两者都查不到 → 默认**去连字符**，并写进复核清单 `03_hyphen_review.csv` —— 剩 **18** 处需你扫一眼。

> 这 18 处里有一部分是"空格缺陷"造成的假象（例如 `Designandlocomotioncontrolofadactylopteridaeinspired` 整串粘成一个"词"，根本没法判断）。**先修空格、再跑这条启发式**，预期待复核数会明显下降。

**为什么不做"全自动"**：`Real-time`、`series-parallel` 这类复合词，断词位置恰好也在连字符上，纯文本无法和 `com-pliant` 区分。用词表 + 人工清单是性价比最高的做法，也不会把错误藏起来。

### 3.4 数据结构：`03_items.json`

```json
{
  "meta": {
    "phase": 3,
    "source": "output/02_sections.json",
    "source_sha256": "253574db…0622",
    "rule_version": "3.0",
    "created_at": "2026-12-04T21:00:00+08:00",
    "stats": {
      "sections_processed": 1,
      "items": 320,
      "by_subsection": {"S11.1": 2, "S11.2": 1, "S11.3": 6,
                        "S11.4": 188, "S11.5": 116, "S11.6": 7},
      "items_with_warnings": 0
    }
  },
  "sections": [
    {
      "section_id": "S11",
      "title": "Publications",
      "section_type": "publications",
      "items": [
        {
          "item_id": "S11-0001",
          "subsection_id": "S11.4",
          "subsection_title": "Referred Journal Papers",
          "number": 1,
          "refs": {
            "start": {"page": 13, "block": 14, "line": 0},
            "end":   {"page": 13, "block": 14, "line": 1},
            "pages": [13]
          },
          "text_raw": "1. Zhenghua Ma, Long Cheng, Zhongyi Li, Xinyu Wu, Weihai Chen, “Torque-sensorless physical human-robot interaction in com-\npliant robotic joints,” IEEE Robotics and Automation Letters, accepted, 2026.",
          "text_joined": "1. Zhenghua Ma, Long Cheng, Zhongyi Li, Xinyu Wu, Weihai Chen, “Torque-sensorless physical human-robot interaction in compliant robotic joints,” IEEE Robotics and Automation Letters, accepted, 2026.",
          "fields": {
            "authors": [
              {"name": "Zhenghua Ma", "is_self": false},
              {"name": "Long Cheng", "is_self": true},
              {"name": "Zhongyi Li", "is_self": false},
              {"name": "Xinyu Wu", "is_self": false},
              {"name": "Weihai Chen", "is_self": false}
            ],
            "title": "Torque-sensorless physical human-robot interaction in compliant robotic joints",
            "venue": "IEEE Robotics and Automation Letters",
            "volume": null,
            "issue": null,
            "pages": null,
            "year": 2026,
            "doi": null,
            "note": "accepted",
            "venue_type": "journal"
          },
          "warnings": ["no_volume_no_pages"]
        }
      ],
      "unparsed": []
    }
  ]
}
```

### 字段说明

| 字段 | 作用 | 为什么需要 |
|---|---|---|
| `item_id` | `S11-0001` 稳定标识 | 网页/数据库主键；按章节+序号生成，重跑不变 |
| `subsection_id` / `subsection_title` | 归属哪个子类 | 网页要按"期刊论文/会议论文"筛选 |
| `number` | PDF 里的原始编号 | 核对完整性；也用于检测编号跳号 |
| `refs.start/end` | 精确到行的位置 | **可追溯**：能回到 PDF 对应位置 |
| `refs.pages` | 涉及的页码 | 跨页条目会有多个页码 |
| `text_raw` | 原样文本（保留换行） | 人工审核用；也是"不丢原文"的保证 |
| `text_joined` | 拼好的单行文本 | 网页展示、下游检索 |
| `fields.*` | 结构化字段 | 抽不出就是 `null`，不编造 |
| `authors[].is_self` | 是否本人 | 网页要突出显示导师名字 |
| `warnings[]` | 该条的问题 | 让人知道"这条为什么字段不全" |
| `unparsed[]` | 切不开的残留 | 兜底，不丢内容 |

---

## 四、真实条目示例（覆盖你要求的三种情况）

### 4.1 正常条目（跨行断词 + 无卷期 + DOI 缺失）

```
[p13 blk14 L0–1]
L0: 1. Zhenghua Ma, Long Cheng, Zhongyi Li, Xinyu Wu, Weihai Chen, “Torque-sensorless physical human-robot interaction in com-
L1: pliant robotic joints,” IEEE Robotics and Automation Letters, accepted, 2026.
```

预期解析：

| 字段 | 值 |
|---|---|
| 作者 | Zhenghua Ma / **Long Cheng** / Zhongyi Li / Xinyu Wu / Weihai Chen |
| 标题 | Torque-sensorless physical human-robot interaction in compliant robotic joints |
| 期刊 | IEEE Robotics and Automation Letters |
| 年份 | 2026 |
| 卷/期/页/DOI | 全 `null` |
| 备注 | `accepted`（还没正式出版） |
| warning | `no_volume_no_pages` |

### 4.2 跨行 + 带奖项注解

```
[p24 blk2 L0–2]
L0: 11. Zeyu Liu, Zhengwei Li, Jiachen Wei, Houcheng Li, Yongxiang Zou, Deyuan Meng, Long Cheng, “A light waveguide bending
L1: sensor with a high sensing range and high sensitivity,” in Proceeding of The 2024 IEEE International Conference on Real-
L2: time Computing and Robotics, Ålesund Norway, June 24-28, 2024 (Best Paper Award).
```

预期解析：作者 7 人（含本人）、标题 "A light waveguide bending sensor..."、会议名含 `Real-time`（**这里必须保留连字符**）、`note="Best Paper Award"`、`venue_type="conference"`。

### 4.3 异常条目（假编号，必须不漏切也不错切）

```
[p27 blk15 L0–2]
L0: 75. Chenguang Yang, Junshen Chen, Long Cheng, “Neural learning enhanced teleoperation control of robots with uncertainties,”
L1: Proceedings of The 9th International Conference Human System Interaction, Portsmouth, UK, July 6–8, 2016, pp. 223–
L2: 228. (Best Paper Award)
```

预期：**1 条**（编号 75），页码 `223–228`，备注 `Best Paper Award`；`228.` 不产生新条目，记 warning `number_out_of_sequence`（供人工确认）。下一条应该是 `p27 blk16` 的 `76.`。

### 4.4 其他类型

| 类型 | 例 | 解析差异 |
|---|---|---|
| 编著书 | `1. Long Cheng, Andrew C.S. Leung, Seiichi Ozawa (Eds), Neural Information Processing, Springer Lecture Notes in Computer Science, vols. 11301-11307, ...` | 无引号标题；作者带 `(Eds)`；`venue_type="edited_book"` |
| 会议 | `in Proceeding of The 2024 IEEE ... (Best Paper Award)` | 有 `in Proceeding` 前缀；`venue_type="conference"` |
| in press | `IEEE Transactions on Industrial Informatics, in press, DOI: 10.1109/TII.2026.3749278, 2026.` | 无卷期页；有 DOI；`note="in press"` |
| 中文期刊 | `“A survey of the intelligent control of the upper limb rehabilitation exoskeleton,” Robot, vol. 44, no. 6, pp. 750–768, 2022.` | 同期刊，只是子类不同 |

---

## 五、TXT 格式改造（人工审核用）

现状（`02_sections.txt`）：

```
===== S02 Work Experience [p1-2] 41 行 / 26 碎片 (whitelist) =====
  [p1 blk3 L0-0]
    ⋆ Distinguished Professor, 2025. 10 to present
```

建议改成（Page / Block 标记更醒目，子标题层级更清楚）：

```
════ S02  Work Experience  ══ pages 1-2 ══ lines 41 ══ fragments 26 ══ status: whitelist ═══
  heading: page 1 / block 2 / line 9

  ── p1 / block 3 / lines 0 ──────────────────────────────
  ⋆ Distinguished Professor, 2025. 10 to present
```

Publications 部分带子标题分隔：

```
════ S11  Publications  ══ pages 13-30 ══ lines 835 ══ fragments 326 ══ status: whitelist ═══
  heading: page 13 / block 0 / line 0
  subsection: S11.1 Edited Book               (page 13 / block 1  / line 0)
  subsection: S11.2 Book Chapter              (page 13 / block 4  / line 0)
  ...

  ─── S11.1  Edited Book ─────────────────────────────────
  ── p13 / block 2 / lines 0-2 ──
  1. Long Cheng, Andrew C.S. Leung, ...
```

JSON 是正式数据源，TXT 只做展示；两者由同一份 JSON 生成，不会不一致。

---

## 六、测试计划

### 6.1 数量与完整性

| 断言 | 期望 |
|---|---|
| 条目总数 | **320** |
| 各子类条数 | 2 / 1 / 6 / 188 / **116** / 7 |
| 每个子类编号连续 | 1..N 无跳号（含假编号被吞掉后的正确基线） |
| 覆盖率 | Publications 的 835 行 = 6 行子标题 + 条目行（不重不漏） |
| 无重复 | 任意两个 item 的 refs 区间不相交 |

### 6.2 切条正确性（重点）

- `p27 blk15` 必须只产生 **1 条**（编号 75），且 `228.` 不出现在 `number` 里
- 下一条必须是 `76.`（p27 blk16）
- 跨行条目：`p13 blk14` 的 2 行必须进同一条
- 跨块/跨页：构造合成用例（把一条论文拆到两个 block/两页）验证 itemizer
- 6 个子标题行**不能**产生 item

### 6.3 字段正确性

用 10 条人工核过的"黄金样本"做断言（正常期刊 / 会议 / in press / 编著书 / 中文期刊 / 带注解 / 假编号 / 多作者 / 单作者 / 无 DOI），逐字段比对 `authors / title / venue / year / doi / pages`。

### 6.4 连字符

- `intel-` + `ligence` → `intelligence`
- `Ma-` + `chine` → `Machine`
- `Real-` + `time` → `Real-time`（保留）
- 复核清单里必须出现这 3 条

### 6.5 确定性

两次运行结果逐字节一致（去掉时间戳）。

### 6.6 人工抽查

导出 20 条（覆盖 6 个子类）与 PDF 原文并排对照。

---

## 七、文件改动清单

| 文件 | 操作 | 说明 |
|---|---|---|
| `cvparser/pdf_reader.py` | **改**（需批准） | 加字符级空格重建（问题 A） |
| `cvparser/sections.py` | 小改（可选） | 给 subsection 加 `fragment_range` |
| `cvparser/itemizer.py` | 新增 | 通用切条 |
| `cvparser/parsers/__init__.py` | 新增 | — |
| `cvparser/parsers/publication_parser.py` | 新增 | Publications 字段解析 |
| `cvparser/textjoin.py` | 新增 | 连字符拼接 + 词表判断（被 parser 用） |
| `cvparser/cli.py` | 改（只增） | 加 `items` 子命令 |
| `tests/test_itemizer.py` | 新增 | 切条测试 |
| `tests/test_publication_parser.py` | 新增 | 字段测试 |
| `output/03_items.json` | 新增产物 | — |
| `output/03_hyphen_review.csv` | 新增产物 | 连字符复核清单 |

---

## 八、风险

| 风险 | 影响 | 应对 |
|---|---|---|
| 空格修复动了 Phase 1 文本 | 基线数字变化 | 已实测：39 行 / 385 空格；改完重跑全部测试并更新基线 |
| 假编号误判 | 少切一条或多切一条 | 编号连续性校验 + warning；测试锁死 320 |
| 连字符误拼 | 标题里出现 `Realtime` | 词表判断 + 复核清单 |
| 作者名里含逗号（如 `Andrew C.S. Leung`） | 切分错误 | 只在 `“` 之前按 `,` 切；逗号后紧跟大写首字母才切 |
| 引号缺失/不配对 | 标题抽空 | 抽不到就 `null` + warning，不猜 |
| 名缩写 `C.S.` 被当句号 | 无 | 只按逗号切分，不按句号 |

---

## 九、请你确认 5 件事

1. **批准修 Phase 1 的空格缺陷**（39 行 / 385 空格，字符级重建，schema 不变）？
2. 是否给 subsection 加 `fragment_range`（6 个字段，让"碎片→子标题"显式化）？
3. TXT 新格式（§5）可以吗？
4. 连字符策略：**默认去连字符 + 生成复核清单**，接受吗？还是你希望默认保留连字符？
5. 先只做 Publications（320 条），其余章节规则只留接口 —— 确认？

确认后我开始实现：先修空格 → 重跑 Phase 1/2 基线 → 写 itemizer → 写 parser → 测试 → 交付，然后停下等你审。
