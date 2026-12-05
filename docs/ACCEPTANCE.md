# 验收报告：PDF 解析器阶段

日期：2026-12-05　状态：**验收通过，本阶段完成**

---

## 1. 数量差异：335 vs 340（来自 5 条 Research Interests）

| 阶段 | 数量 | 构成 |
|---|---|---|
| `03_items.json` | **335** | work 13 + education 2 + publications 320 |
| `cv.json` 的 `collections` | **340** | 上面 335 + **research_interests 5** |

**原因**：Research Interests 是"每行一个标签"，没有对应的 parser，所以它不在
`03_items.json` 里；`build_cv._tags_collection()` 直接从 `02_sections.json` 的章节内容
逐行生成 `{label}` 条目（5 行 ⋆ → 5 条）。这是设计使然，不是漏条目。

**碎片对账（证明没漏没重）**：

```
02 章节碎片总数 770
  = basic_info 1（→ profile）
  + work 26（→ 13 条）
  + education 4（→ 2 条）
  + research_interests 5（→ 5 条标签）
  + publications 326（→ 320 条）
  + raw_sections 408（7 个栏目）
```

ID 唯一性：collection 340 个 ID 全唯一、raw block 408 个 ID 全唯一、两者交集 0。

---

## 2. 实际运行验收：从 PDF 全新构建

先把 `output/` 下所有产物删除（只留 `archive/` 与 `cms/overrides.json`），再执行：

```bash
python -m cvparser.cli build
```

结果：

```
[1/5 提取 PDF]      30 页 / 5292 span / 120461 字符
[2/5 识别章节]      12 个章节
[3/5 切条与解析]    335 条
[4/5 生成 cv.json]
[5/5 校验与报告]

完成：4 个栏目 340 条 + 7 个未解析栏目 408 块
```

**验收中发现并修复的 bug**：`_items_text()` 只按 Publications 的字段写，
遇到 work/education 抛 `KeyError: 'authors'`。已改为按条目类型分别渲染
（publications / work / education / 通用），并让 `build` 同时重写三份人工核对 txt
与两个连字符审计 CSV —— 之前这些文件只能由单独命令生成，干净重建时会缺失。

修复后，一条命令产出 12 个文件（见 §5），无需再跑其它命令。

---

## 3. 最终数据检查

| 检查 | 结果 |
|---|---|
| 结构化栏目 | **4 个**：work 13 / education 2 / research_interests 5 / publications 320 |
| 未解析栏目 | **7 个**：professional_activities 191 / projects 72 / teaching 3 / awards 93 / students 42 / patents 6 / references 1，共 **408 块** |
| Publications | **320**，子类 2/1/6/188/116/7 |
| inferred 记录 | **2 条**，均保留 `evidence` 与 `page/block/lines` |
| 空原文 / 空 ID | 0 |
| 年份范围 | 2006–2026 |

两条 inferred 的实际定位：

```
pub:2018:neural-information-processing   page 13 / block 2
  evidence: (Eds) 之后原文：Neural Information Processing, Springer …
pub:2016:advances-in-neural-networks     page 13 / block 3
  evidence: (Eds) 之后原文：Advances in Neural Networks, Springer …
```

---

## 4. 重复运行一致性

连续执行两次 `build`，对比（剔除 `generated_at`）：

| 文件 | 一致 |
|---|---|
| cv.json | ✅ |
| parse_report.json | ✅ |
| review_needed.json | ✅ |
| cv_validation.json | ✅ |
| id_registry.json | 340 → 340，新增 0 |

---

## 5. 最终产物（一条命令生成）

| 文件 | 大小 | 内容 |
|---|---|---|
| `01_raw.json` / `.txt` | 2.9 MB / 158 KB | 页/块/行/span + 人工核对版 |
| `02_sections.json` / `.txt` | 247 KB / 162 KB | 12 章节 + 碎片区间 + 核对版 |
| `03_items.json` / `.txt` | 919 KB / 270 KB | 335 条 + 核对版 |
| `03_hyphen_review.csv` / `03_hyphen_decisions.csv` | 72 B / 858 B | 连字符复核与判定记录 |
| `cv.json` | **766.8 KB** | 网站数据源（schema 1.1.0） |
| `cv_validation.json` | 0.8 KB | 0 error / 2 warning |
| `parse_report.json` | 5.7 KB | 数量/成功率/字段率/重复/出版统计 |
| `review_needed.json` | 3.6 KB | 2 条待确认 + 7 个未解析栏目 |
| `id_registry.json` | 109 KB | 340 个稳定 ID |

---

## 6. 测试

```
Ran 163 tests in 18.4s
OK
```

覆盖：文本清洗、PDF 提取（含空格修复）、章节识别、切条、Publications 解析、
cv 构建（profile/collections/raw_sections）、ID 稳定性、覆盖层、校验器、
一键构建与幂等、解析报告、待确认清单、重复/类型检查。

---

## 7. 未解决问题

| # | 问题 | 影响 | 状态 |
|---|---|---|---|
| 1 | 2 条编著书标题为推断 | 需人工确认（已在 review_needed.json） | 待人工，非缺陷 |
| 2 | 3 条单日期职位结束时间未知 | 显示时按 `single_date` 处理 | 已按约定设计 |
| 3 | Work 的 `description` 恒为空 | 本 CV 无描述 | 字段保留，非缺陷 |
| 4 | 7 个栏目未语义化 | 仅透传原文 | 按约定不做 |

没有阻塞性问题。

---

## 8. 结论

**当前 PDF 解析器阶段完成。** 可交付物：一条命令从原始 PDF 生成 `cv.json`、
校验报告、解析报告、待确认清单，且结果可复现、条目可回溯到页码与块号。
