# 交付报告：解析器收尾（T1–T6）

> 目标：一条命令产出网站可用的 `cv.json`，附带独立的解析报告、校验结果与待确认清单。
> 状态：**完成**。测试 **163 个全绿**；Publications 未退化（320=320）。

---

## 1. 执行结果一览

| 任务 | 内容 | 结果 |
|---|---|---|
| T1 | 删死代码 `_raw_collection`；修正 PHASE3/PROJECT_PLAN 的过期表述 | ✅ |
| T2 | 新增 `build` 命令：extract → sections → items → cv → 校验 | ✅ 一条命令，5 阶段 |
| T3 | 解析报告 `parse_report.json` + 校验增强（重复 DOI/标题、字段类型） | ✅ 0 重复、类型全通过 |
| T4 | 待确认清单 `review_needed.json`（含页码/原文/建议动作） | ✅ 2 条 |
| T5 | Schema 增加 §14「面向网站的字段说明」（类型/用途/必填/来源/缺失处理） | ✅ |
| T6 | 回归 + 本报告 | ✅ 163 测试 |

---

## 2. 一条命令

```bash
python -m cvparser.cli build
```

输出：

```
[1/5 提取 PDF]
      30 页 / 5292 span / 120461 字符 → 01_raw.json
[2/5 识别章节]
      12 个章节 → 02_sections.json
[3/5 切条与解析]
      335 条 → 03_items.json
[4/5 生成 cv.json]
[5/5 校验与报告]

完成：4 个栏目 340 条 + 7 个未解析栏目 408 块
  cv.json        output/cv.json（766.8 KB）
  校验报告       output/cv_validation.json
  解析报告       output/parse_report.json
  待人工确认     output/review_needed.json（2 条）
```

幂等：连跑两次，`cv.json` 除 `generated_at` 完全一致（测试 `test_build_is_idempotent`）。
中途失败会指出卡在哪个阶段（`_cmd_build` 的 stage 包装）。

---

## 3. 解析报告（`output/parse_report.json`）

### 3.1 数量与成功率

| 栏目 | 条数 | review 状态 | 重复 |
|---|---|---|---|
| work | 13 | ok 13 | 0 |
| education | 2 | ok 2 | 0 |
| research_interests | 5 | ok 5 | 0 |
| publications | 320 | ok 318 / inferred 2 | 0 |
| **合计** | **340** | ok 338 / inferred 2 | — |
| raw_sections | 7 栏目 / 408 块 | 未解析 | — |

### 3.2 字段填充率

| 栏目 | 字段 | 填充 |
|---|---|---|
| work | position / organization / location / start / dates_status | 13/13 |
| | department | 12/13（助理教授原文无部门） |
| | end | 8/13（2 open_ended + 3 single_date） |
| | description | 0/13（CV 无描述，字段保留） |
| education | degree / degree_level / major / institution / department / location / start / end / advisors / honors | **2/2 全部** |
| publications | title / venue / year | 320/320 |
| | pages 261（82%）、volume 209（65%）、note 42、doi 11（3.4%） |
| research_interests | label | 5/5 |

### 3.3 出版统计（供网页筛选）

```jsonc
"by_group": {"edited_book":2,"book_chapter":1,"editorial":6,"journal":188,"conference":116,"chinese_journal":7},
"by_year": {"2006":3,…,"2026":29},   // 21 个年份
"with_doi": 11, "with_volume": 209, "with_pages": 261
```

---

## 4. 待人工确认（`output/review_needed.json`）

```jsonc
{"counts": {"total": 2, "by_collection": {"publications": 2},
            "unparsed_sections": 7, "unparsed_blocks": 408},
 "items": [
   {"id": "pub:2018:neural-information-processing", "status": "inferred",
    "reasons": ["title_inferred_from_eds"], "page": 13, "block": 2,
    "suggested_action": "核对标题；确认后写入 cms/overrides.json 的 confirm"},
   {"id": "pub:2016:advances-in-neural-networks", …}
 ]}
```

每条都带 `page / block / lines / raw_text / evidence`，可直接回 PDF 核对。

---

## 5. 校验增强（`output/cv_validation.json`）

新增 4 类检查：

| code | 级别 | 说明 |
|---|---|---|
| `duplicate_doi` | error | 同一 DOI 被多条记录使用 |
| `duplicate_title_year` | warning | 同年同标题（可能是同名不同文） |
| `invalid_type` | error | year 非整数、authors 非数组、start/end 非对象等 |
| `invalid_dates_status` / `dates_status_conflict` | error | 日期语义非法或与 current/end 矛盾 |

本轮结果：`ok=true`，0 error，2 warning（2 条推断标题、408 个未解析块）。

---

## 6. 网站字段说明

[docs/CV_SCHEMA.md](CV_SCHEMA.md) 新增 **§14**，按 profile / work / education / publications /
research_interests / raw_sections 分别给出：**类型、用途、是否必填、数据来源、缺失时怎么渲染**。

关键约定：

- `dates_status` 决定时间段怎么显示（`single_date` 只显示起点，不补"至今/已结束"）；
- `raw_sections` 用 `white-space: pre-line` 直接渲染，不要在前端再拆条目；
- 出版物筛选器用 `collections[].groups`，不需要解析 PDF；
- `number_in_source`、`inference` 是内部字段，不渲染。

---

## 7. 测试（163 个）

| 文件 | 数量 | 新增 |
|---|---|---|
| test_text_norm | 16 | — |
| test_pdf_reader | 25 | — |
| test_sections | 36 | — |
| test_itemizer | 13 | — |
| test_publication_parser | 28 | — |
| test_build_cv | 30 | — |
| **test_pipeline** | **15** | build 命令、幂等、解析报告、待确认清单、重复/类型校验 |

```
Ran 163 tests in 17.6s
OK
```

---

## 8. 本次改动文件

| 文件 | 操作 |
|---|---|
| `cvparser/build_cv.py` | 删死代码 `_raw_collection` |
| `cvparser/cli.py` | 新增 `build` 子命令（5 阶段 + 失败定位）；`cv` 命令同时产出两份报告 |
| `cvparser/parse_report.py` | **新增**：字段填充率、成功率、重复、出版统计 |
| `cvparser/review_needed.py` | **新增**：待确认清单 |
| `cvparser/validate_cv.py` | 新增重复 DOI/标题、字段类型检查 |
| `cvparser/config.py` | 新增 `PARSE_REPORT` / `REVIEW_NEEDED` 路径 |
| `tests/test_pipeline.py` | **新增**：15 个用例 |
| `docs/CV_SCHEMA.md` | 新增 §14 网站字段说明 |
| `docs/PHASE3.md` / `docs/PROJECT_PLAN.md` | 勘误：320→335 条、911→766.8 KB |

---

## 9. 最终产物清单

| 文件 | 大小 | 用途 |
|---|---|---|
| `output/cv.json` | 766.8 KB | 网站数据源（schema 1.1.0） |
| `output/cv_validation.json` | ~1 KB | 结构与质量校验（0 error / 2 warning） |
| `output/parse_report.json` | ~4 KB | 解析数量、成功率、字段率、重复、出版统计 |
| `output/review_needed.json` | ~2 KB | 2 条待确认 + 7 个未解析栏目 |
| `output/01_raw.json` … `03_items.json` | — | 中间产物（可追溯） |
| `output/id_registry.json` | 340 条 | 稳定 ID |

---

## 10. 仍未做（按约定）

- CMS 界面、Diff Engine、发布/回滚（Phase 5 设计已提交，未实现）；
- 其他教授适配（Profile 框架未搭）；
- 7 个未解析栏目的 parser（内容已在 `raw_sections` 完整保留）。

## 11. 已知限制

1. Work 的 `description` 恒为空——本 CV 没有职位描述，字段保留；
2. 2 条编著书标题为推断，需人工确认后写 `cms/overrides.json`；
3. 3 条单日期职位（`single_date`）结束时间未知，不推断；
4. raw_sections 的 block 是文本块，不是语义条目（刻意的，避免伪结构化）。
