# 代码审计与剩余任务（Phase 4 → 收尾）

> 目的：在继续开发前，先把"代码里真正有什么"核对清楚，避免重复开发或按过期的数字做决策。
> 结论：**你列的 Work / Education / Profile 三项已经实现并有测试**；真正的缺口是「一键构建、
> 校验增强、面向网站的字段说明、待确认清单独立化」，以及一处死代码和两处过期文档。

---

## 1. 实际代码清单（已实现，非设计稿）

| 模块 | 行数 | 职责 | 状态 |
|---|---|---|---|
| `pdf_reader.py` | 344 | PDF → 页/块/行/span（含字符级空格重建） | ✅ |
| `sections.py` | 424 | 章节识别、碎片区间 | ✅ |
| `itemizer.py` | 182 | 通用切条（numbered/bullet/keyvalue） | ✅ |
| `textjoin.py` | 114 | 跨行拼接、连字符判定 | ✅ |
| `parsers/publication_parser.py` | 355 | 论文字段 | ✅ |
| **`parsers/work_parser.py`** | **90** | **职位/机构/时间/描述** | ✅ |
| **`parsers/education_parser.py`** | **125** | **学位/专业/学校/时间** | ✅ |
| `parsers/base.py` | 168 | 日期、机构/地点拆分、置信度 | ✅ |
| **`build_cv.py`** | **673** | **profile 推断 + 4 个 collection + raw_sections** | ✅ |
| `ids.py` | 149 | 指纹 + 注册表 | ✅ |
| `overrides.py` | 138 | 人工覆盖层 | ✅ |
| `validate_cv.py` | 231 | 两级校验（含日期语义自洽） | ✅ |
| `verify.py` | 210 | Publications 独立对账 | ✅ |
| `cli.py` | 568 | 5 个子命令 | ✅ |

测试 **148 个全绿**。产物：

| 文件 | 大小 | 内容 |
|---|---|---|
| `output/cv.json` | **766.8 KB**（不是 911 KB） | schema 1.1.0，340 条 + 408 块 |
| `output/cv_validation.json` | 0 error / 2 warning | — |
| `output/id_registry.json` | 340 条 | 稳定 ID |
| `cms/overrides.json` | 空模板 | 人工层 |

> **数字更正**：911 KB / 763 条 / 11 栏目是 **v1** 时的状态。v2 把未解析栏目从"伪条目"
> 改成 `raw_sections[].blocks`，所以体积降到 766.8 KB、结构化条目变成 340。

---

## 2. 与你描述的差异

| 你的描述 | 实际情况 |
|---|---|
| "完善 Work Parser" | **已实现**：13/13 条，position/organization/location/start 全部 13/13，department 12/13，confidence 均值 0.9 |
| "完善 Education Parser" | **已实现**：2/2 条，degree/major/institution/start/end/advisors/honors 全部 2/2 |
| "完善 Profile Builder" | **已实现**：title=Distinguished Professor（来自 Work 当前职位）、affiliations 2 条、带 record_id/refs/confidence |
| "911 KB 的 cv.json" | 现为 **766.8 KB**（v2 结构调整后） |
| "Phase 3 处理了 320 条" | Publications 仍是 320；`03_items.json` 现在共 **335** 条（+work 13 +education 2） |
| "Raw Sections 7 栏目 408 块" | 正确 |
| Phase 5（Diff/CMS/发布） | **只有设计**（`docs/PHASE5_PLAN.md`），没有代码；本轮明确不做 |

Work 的 `description` 恒为空（0/13）：**不是缺陷** —— 这份 CV 的 Work 条目只有机构和地点，没有描述文字。字段保留，等别的 CV 用到再填。

---

## 3. 数据质量审计（刚跑的结果）

### 3.1 字段填充率

| 栏目 | 字段 | 填充 |
|---|---|---|
| work（13） | position / organization / location / start / dates_status | **13/13** |
| | department | 12/13（Assistant Professor 那条原文没有部门，正确留空） |
| | end | 8/13（2 条 open_ended、3 条 single_date，符合约定） |
| | description | 0/13（CV 无描述） |
| education（2） | degree / degree_level / major / institution / department / location / start / end / advisors / honors | **2/2 全部** |
| publications（320） | title / venue / year | **320/320** |
| | volume | 209（65%）、pages 261（82%）、doi 11（3.4%）、note 42 |
| | 作者 | 1498 位，320 条全部标出本人 |

### 3.2 重复与异常

| 检查 | 结果 |
|---|---|
| 重复 DOI | **0** |
| 同标题+同年 | **0** |
| 跨年同名标题 | **0** |
| work 重复（职位+机构+起始年） | **0** |
| 空字符串字段（应为 null 的地方） | **0** |
| 标题缺失/过短 | **0** |
| 无作者论文 | **0** |
| 年份范围 | 2006–2026 |
| ID 重复（含 raw block） | **0**（校验器保证） |

### 3.3 校验报告

`ok=true`，0 error；2 条 warning 都是事实：
`inferred_titles`（2 条编著书标题推断）、`raw_sections_present`（408 块未解析）。

---

## 4. 发现的问题

| # | 问题 | 影响 | 处理 |
|---|---|---|---|
| 1 | `build_cv._raw_collection()` 是死代码，raise NotImplementedError | 读者困惑、误用会崩 | 删除 |
| 2 | `docs/PHASE3.md` 写"其余 11 章只记录、不解析" | 与现状不符（work/education 已解析） | 加勘误 |
| 3 | `docs/PROJECT_PLAN.md` v1.6 的"911 KB / 763 条" | 属历史记录，但容易被当成当前值 | 在最新条目里标注当前值（已有 v1.7/v1.8，补一句"此前为 v1 状态"） |
| 4 | 构建要跑 4 条命令（extract→sections→items→cv） | 容易漏跑、忘记顺序 | 新增 `build` 一键命令 |
| 5 | 校验不查"重复 DOI / 重复标题 / 字段类型" | 换版后可能悄悄出现重复论文 | 加进 `validate_cv` |
| 6 | 没有"各栏目成功率"报告 | 你要求的质量检查项缺失 | 加 `report`（或并入 validation 输出） |
| 7 | 待人工确认清单混在 warnings 里 | 不便于逐条处理 | 单独输出 `output/review_needed.json` |
| 8 | `CV_SCHEMA.md` 的字段表缺"必填/用途/缺失处理" | 前端要自己猜 | 增加面向网站的字段表 |

---

## 5. 剩余任务清单（建议顺序）

| 任务 | 内容 | 验收标准 |
|---|---|---|
| **T1 清理** | 删死代码；修订 PHASE3/PROJECT_PLAN 的过期表述 | 测试仍 148 绿；文档数字与产物一致 |
| **T2 一键构建** | `python -m cvparser.cli build` 串起 extract→sections→items→cv→校验；失败即停并指出阶段 | 一条命令产出 `cv.json` + 校验报告；重复运行结果一致 |
| **T3 校验增强** | 重复 DOI、重复（年+标题）、字段类型检查（year 整数、authors 是数组、dates_status 白名单）；输出各栏目成功率 | 人为插入重复 DOI 能被报出；成功率进入报告 |
| **T4 待确认清单** | 从 validation/cv 抽取 `review.status in {inferred, partial}` 与低置信度记录，输出独立清单（含页码、原文、原因） | 清单 2 条编著书 + 0 条低置信度 |
| **T5 网站字段说明** | 在 `CV_SCHEMA.md` 增加一列式字段表：类型 / 用途 / 必填 / 来源 / 缺失处理 | 前端可只读该表实现组件 |
| **T6 回归与交付** | 全量测试 + 重新生成 + 审计报告（数量、成功率、重复、异常、待确认、来源追踪） | 一份可交付的验收报告 |

**不做**（你已明确）：CMS 界面、Diff Engine、发布/回滚、多教授 Profile 框架。

---

## 6. 待你确认

1. 上面 8 个问题的判断是否认可（尤其"Work/Education/Profile 已实现，无需重做"）？
2. 剩余任务按 **T1 → T6** 顺序做，可以吗？
3. `description` 字段本 CV 恒为空，是**保留字段**（等别的 CV 用）还是**从 schema 移除**？
4. 各栏目成功率报告放在 `cv_validation.json` 里，还是单独输出 `output/parse_report.json`？
