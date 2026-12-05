# itemizer 能力范围：通用部分 / 专用部分 / 推广时要改什么

> 依据：把现有 `itemizer.build_items` 直接跑在**全部 12 个章节**上，对比 Phase 2 统计的条目数。
> 结论先说：**8 个章节的条目边界能完全对上**（不用改一行代码，只换配置）；
> Students 和 References 需要新策略；Publications 的字段解析完全不在 itemizer 里。

---

## 1. 实测：通用规则在其他章节的表现

| 章节 | 规则 kind | itemizer 条数 | 预期 | 结论 |
|---|---|---|---|---|
| Basic Information | keyvalue | 8 | 8 个字段 | ✓ |
| Work Experience | bullet | 13 | 13 个 ⋆ | ✓ |
| Educational Background | bullet | 2 | 2 | ✓ |
| Research Interests | bullet | 5 | 5 | ✓ |
| Professional Activities | bullet | 173 | 173 | ✓ |
| Funding & Project | bullet | 38 | 38 | ✓ |
| Teaching | bullet | 2 | 2 | ✓ |
| Honors and Awards | bullet | 65 | 65 | ✓ |
| **Students** | bullet | **3** | 3 个标签 + 35 个 `–` 条目 | ✗ 35 条被吞进 3 个条目 |
| Patents | numbered | 6 | 6 | ✓ |
| Publications | numbered + 连续性 | 320 | 320 | ✓ |
| **References** | bullet | **0**（1 条进 unparsed） | 1 段自由文本 | ✗ 无列表结构 |

Students 的具体问题（每条的行数）：

```
#1  15 行  ⋆ PhD Students:            ← 吞掉了下面 14 个 "– 姓名（单位）"
#2   4 行  ⋆ Undergraduate Students:
#3  24 行  ⋆ Alumni:                  ← 吞掉了下面 23 个 "– 姓名"
```

也就是说：**`⋆` 只是"分组标签"，真正的条目是 `–` 开头的行**。这一条规则 itemizer 现在表达不了。

---

## 2. 已验证的通用能力（可以抽出来复用）

| # | 能力 | 对应函数 | 为什么算通用 | 对其他 CV 的价值 |
|---|---|---|---|---|
| 1 | **行流展开** | `_iter_lines()` | 把"块碎片 + 行号"摊平成有序行流，跨块、跨页天然支持 | 任何 PDF 都一样，不需要重写 |
| 2 | **起始判定抽象** | `_match_start()` + `rule` | 只认三种**形态**（编号 / 符号 / 键值），不认具体章节 | 换 CV 只改配置里的正则 |
| 3 | **编号连续性校验** | `require_sequence` | "编号必须等于上一条+1，否则算续行"是通用防错机制 | 任何有序列表（论文、专利、项目）都适用 |
| 4 | **条目收尾与溯源** | `_close_item()` | 统一产出 `refs{start,end,pages}` + `text_raw` | 每条记录都能回到页码/块/行，是审核的基础 |
| 5 | **子标题排除** | `_subsection_heading_refs()` | 依赖 Phase 2 的 `fragment_ranges` 契约（闭区间） | 任何有两级标题的 CV 都能用 |
| 6 | **兜底不丢** | `unparsed[]` | 匹配不上的行进 `unparsed`，带位置和原因 | 换 CV 时最容易出问题的地方，有兜底才敢用 |
| 7 | **跨行拼接**（`textjoin`） | `join_lines()` + 词表 | 断词/复合词判定与章节无关 | 任何英文 CV 都要处理行尾连字符 |

这 7 项构成了"**行流 → 候选条目 + 溯源**"的完整链路，且不包含任何"论文/作者/标题"的知识。

---

## 3. 依赖本 CV 或 Publications 的部分（不能假装通用）

| # | 内容 | 现在在哪 | 为什么不能直接通用 |
|---|---|---|---|
| 1 | `⋆` 这个符号 | `itemizer.DEFAULT_PATTERNS["bullet"]` | 是这份 CV 的列表符号，别的 CV 可能是 `•`、`-`、`▪` |
| 2 | `^\d{1,3}\.\s` 编号形态 | 同上 | 有的 CV 用 `[1]`、`(1)`、`1)` |
| 3 | `require_sequence=True` | `config.SECTION_ITEM_RULES["publications"]` | 只有"连续编号"的章节才需要；位置在配置层，属于合理 |
| 4 | **假编号识别**（75 之后的 228） | 同上 | 这是"编号连续性"的副产品，机制通用，但阈值/规则要按 CV 调 |
| 5 | **连字符判定表**（13 条） | `config.HYPHEN_DECISIONS` | 是按这份文档逐条确认的，换文档必须重做 |
| 6 | **词表**（判断断词/复合词） | 由 01_raw 全文构建 | 每份文档自带，不需要人工维护，但结论只对本文件有效 |
| 7 | **作者/标题/期刊/DOI 解析** | `parsers/publication_parser.py` | 完全是 Publications 的格式知识，**不在 itemizer 里**（现状是对的） |
| 8 | 6 个子类的 `venue_type` 映射 | `publication_parser._SUBSECTION_VENUE_TYPE` | 依赖本 CV 的子标题文字 |

---

## 4. 推广到其他章节时会遇到的问题（按实测）

| 章节 | 现状 | 需要的新能力 | 优先级 |
|---|---|---|---|
| **Students** | 3 条吞掉 35 个 `–` 条目 | rule 支持"**标签 + 列表**"：`⋆ Xxx Students:` 是分组，`–` 才是条目 | 高（数据丢失风险） |
| **References** | 0 条 + 1 条 unparsed | rule 支持"**整段文本**"（不切条目，作为一段） | 低 |
| **Basic Information** | 8 条正确 | 值的跨行合并（Homepage 两行）目前靠"不匹配就续行"，够用 | 低 |
| **Teaching / Research Interests** | 1 条 1 行 | 无 | — |
| **Work / Education** | 13 / 2 条正确 | 条目**内部**要拆"职位/机构/时间"，属于 parser，不是 itemizer | — |
| **Patents** | 6 条正确 | 条目内拆专利号/日期，属于 parser | — |

**建议的扩展方向（只改配置与两处小逻辑，不改架构）**：

1. `rule` 增加 `start_patterns: [正则, ...]`（多模式，用于 `⋆` + `–` 混排的章节）；
2. `rule` 增加 `label_pattern`：命中的行**不产生条目**，而是给后续条目打 `group` 标签（Students 场景）；
3. `rule` 增加 `mode="paragraph"`：整段内容算一条（References 场景）。

这三项都能在不破坏现有接口的前提下加，属于 Phase 5 的事。

---

## 5. 建议的推广边界

**留在 itemizer（通用）**：
行流、起始判定、连续性校验、收尾溯源、子标题排除、unparsed 兜底、跨行拼接。

**放进 config（每份 CV 一份）**：
列表符号、编号正则、是否要求连续、连字符判定表、章节 → 规则的映射。

**留给 parsers（每章一个）**：
作者、标题、期刊、年份、DOI、职位、机构、起止时间、奖项级别……

一句话：**itemizer 只回答"从哪到哪是一条"，永远不回答"这条是什么"**。这条边界现在守住了，推广时要继续守住。
