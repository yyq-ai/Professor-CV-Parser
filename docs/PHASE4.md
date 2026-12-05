# Phase 4 交付（v2）：cv.json = profile + collections + raw_sections

> 状态：**完成，等你审核**。
> 产物：`output/cv.json`（schema 1.1.0，766.8 KB）、`output/cv_validation.json`、`output/id_registry.json`（340）、`cms/overrides.json`。
> 测试：**148 个通过**（Phase 1–4），Publications 无退化（320 = 320，遗漏/重复/错并/错拆全 0）。

---

## 1. 结构（三部分）

```
cv.json
├─ profile          个人信息（单例）
├─ collections[]    已语义解析的栏目：work / education / research_interests / publications
└─ raw_sections[]   未解析栏目：blocks 原样透传（不伪装成语义条目）
```

| 部分 | 栏目 | 数量 |
|---|---|---|
| collections | work / education / research_interests / publications | 13 / 2 / 5 / **320** |
| raw_sections | professional_activities / projects / teaching / awards / students / patents / references | 191 / 72 / 3 / 93 / 42 / 6 / 1 个文本块 |

合计：**340 条结构化条目 + 408 个原始文本块**。

### 1.1 collection 与 item（语义条目）

```jsonc
{
  "key": "work", "title": "Work Experience", "type": "timeline", "order": 2,
  "source_section_id": "S02", "pages": [1, 2], "item_count": 13,
  "items": [{
    "id": "work:2025:distinguished-professor-university-of-chinese",
    "order": 1,
    "review": {"status": "ok", "reasons": []},
    "source": {"pages": [1],
               "refs": [{"page": 1, "block": 3, "lines": [0, 1]}],
               "raw_text": "⋆ Distinguished Professor, 2025. 10 to present\nSchool of …, Beijing, China."},
    "data": {
      "position": "Distinguished Professor",
      "organization": "University of Chinese Academy of Sciences",
      "department": "School of Artificial Intelligence",
      "location": "Beijing, China",
      "start": {"raw": "2025. 10", "year": 2025, "month": 10},
      "end": null, "current": true,
      "dates_raw": "2025. 10 to present",
      "description": [],
      "confidence": 0.9
    }
  }]
}
```

### 1.2 raw_section 与 block（原始文本块）

```jsonc
{
  "key": "professional_activities", "title": "Professional Activities",
  "type": "list", "order": 5, "pages": [2, 7], "block_count": 191,
  "blocks": [{
    "id": "raw:professional_activities:p2-b18",
    "order": 1, "page": 2, "block": 18, "lines": [0, 0],
    "raw_text": "⋆ Fellow of the IEEE (80704467): 2024–present, …"
  }]
}
```

- **没有 `data` 字段**，不假装是条目；
- `id` 是**位置标识符**（`p{page}-b{block}`），不承诺跨 PDF 版本稳定；
- 保留 `page / block / lines / raw_text / order`，网页可按原文渲染、按位置回查。

### 1.3 profile（含推断信息）

```jsonc
"profile": {
  "name": {...}, "title": "Distinguished Professor",
  "affiliations": [
    {"name": "University of Chinese Academy of Sciences", "role": "Distinguished Professor",
     "unit": "School of Artificial Intelligence", "location": "Beijing, China",
     "current": true, "record_id": "work:2025:distinguished-professor-…", "confidence": 0.9},
    {"name": "Institute of Automation, Chinese Academy of Sciences", "role": "Adjunct Professor", …}
  ],
  "contact": {...},
  "inference": {
    "title": {"from": "work", "record_id": "work:2025:distinguished-professor-…",
              "confidence": 0.8, "refs": [{"page": 1, "block": 3, "lines": [0, 1]}]},
    "affiliations": {"from": "work", "record_ids": ["work:2025:…", "work:2025:…"], "confidence": 0.75}
  }
}
```

- 推断只取 `current=true` 的职位；没有就留 null 并写 `reason`（`no_current_position`），不猜；
- 每个推断都带 `record_id` + `refs`，可回到 PDF；
- **覆盖层在推断之后应用**，所以人工改过的 profile 字段不会被下次推断覆盖。

---

## 2. 两个新 Parser

### 2.1 Work（`parsers/work_parser.py`）

输入一条：`⋆ Distinguished Professor, 2025. 10 to present` + 机构行。
输出：`position / organization / department / location / start / end / current / dates_raw / description / confidence / warnings`。

13 条全部解析成功，抽样：

| 职位 | 机构 | 部门 | 时间 |
|---|---|---|---|
| Distinguished Professor | University of Chinese Academy of Sciences | School of Artificial Intelligence | 2025.10–present |
| Adjunct Professor | Institute of Automation, Chinese Academy of Sciences | State Key Laboratory of Multimodal AI Systems | 2025.10–present |
| Associate Professor | Institute of Automation, Chinese Academy of Sciences | State Key Laboratory of Management and Control… | 2011.10–2014.11 |
| Post-Doctoral Research Associate | University of Saskatchewan | Department of Mechanical, College of Engineering | 2010.02–2010.09 |
| Visiting Scholar | Bournemouth University | Faculty of Science and Technology | 2016.04（单日期） |

### 2.2 Education（`parsers/education_parser.py`）

输出：`degree / degree_level / major / institution / department / location / start / end / advisors / honors / confidence / warnings`。

| 学位 | 专业 | 学校 | 导师 | 荣誉 |
|---|---|---|---|---|
| Ph.D. Degree | Control Theory and Control Engineering | Institute of Automation, CAS | Zeng-Guang Hou, Min Tan | Graduated with honor |
| Bachelor Degree | Control Engineering | Nankai University | Qinglin Sun, Zengqiang Chen | Graduated with honor |

两个 parser 共用 `parsers/base.py` 的日期解析与"部门/机构/地点"拆分。
关键细节：机构行之间**行边界等于逗号边界**（`…Systems` ⏎ `Institute of Automation` 拆成两段），
否则会把 "Systems Institute of Automation" 当成一个机构。

---

## 3. 置信度与审核状态

| 状态 | 数量 | 含义 |
|---|---|---|
| `ok` | 338 | 字段齐全（work/education 置信度 ≥ 0.6） |
| `inferred` | 2 | 编著书标题由 `(Eds)` 推断，待人工确认 |
| `partial` | 0 | 有 warnings 或低置信度的记录（当前无） |

置信度规则（`parsers/base.confidence`）：关键字段全中 0.9 / 缺一个 0.6 / 缺两个以上 0.3。
这是**相对排序**用的，不是概率。

---

## 4. 校验报告

`output/cv_validation.json`：`ok=true`，**0 error**，2 条 warning（都是事实）：

```
inferred_titles       : 2 条标题是推断的，需人工确认
raw_sections_present  : 408 个文本块属于未解析栏目
```

errors 覆盖：缺 schema / 缺 PDF 哈希 / **ID 重复**（含 raw block）/ 缺来源 / 缺原文 /
collection 计数不符 / raw block 计数不符 / review.status 非法 / publications 子类计数不符。

新增的针对性检查：

- `work_incomplete` / `education_incomplete`：缺 position/degree 或 confidence；
- `work_low_confidence` / `education_low_confidence`：置信度 < 0.6 的记录 ID 列表；
- `profile_title_missing`：没有 title 时给出原因（如 `no_current_position`）；
- `affiliation_name_missing`：机构名为空。

---

## 5. ID 与幂等

| 类型 | ID 形态 | 稳定性 |
|---|---|---|
| publications | `pub:2026:<title-slug>` | 指纹 = DOI > 年份+标题 > 原文哈希 |
| work | `work:2025:<position>-<organization>` | 同上，换版不因编号变化而变 |
| education | `edu:2004:<degree>-<institution>` | 同上 |
| tags | `tag:<label-slug>` | 标签名 |
| raw blocks | `raw:<section>:p2-b18` | **位置标识符**，换版可变（符合你的要求） |

实测连跑两次：`cv.json` 除时间戳完全一致，注册表 340 → 340（无新增）。

---

## 6. 人工覆盖（规则不变，已适配新结构）

```jsonc
{"overrides": {
  "pub:2018:neural-information-processing": {
    "set": {"data.title": "Neural Information Processing"},
    "confirm": true
  },
  "profile": {"set": {"title": "Professor"}},     // 不会被推断覆盖
  "work:2025:adjunct-professor-…": {"delete": true}
}}
```

规则：人工 > 自动 > null；`delete` 只从输出移除并记入报告；未匹配的覆盖进 `unapplied`。

---

## 7. 测试（148 个）

| 文件 | 数量 | 说明 |
|---|---|---|
| test_build_cv | 30 | 新结构、profile 推断、work/education 字段、raw blocks、幂等、校验、同名冲突 |
| test_publication_parser | 28 | 改为按 `section_type` 取 Publications，320 条断言不变 |
| 其余 | 90 | Phase 1–3，未改动 |

Phase 3 回归：`verify` 仍然 **320 = 320**，遗漏/重复/错误合并/错误拆分 **全 0**。

> 说明：`03_items.json` 现在包含 work(13) + education(2) + publications(320) = **335** 条；
> Publications 的 320 条与字段完全没变。

---

## 8. 待人工确认事项

| # | 内容 | 现在状态 | 建议动作 |
|---|---|---|---|
| 1 | 2 条编著书标题（Neural Information Processing / Advances in Neural Networks） | `inferred` + evidence | 确认后在 `cms/overrides.json` 写 `confirm: true` |
| 2 | Visiting Scholar 2016.04 / 2017.01 / Senior RA 2015.12 只有单日期 | `end=null, current=false` | 语义是"某次访问"还是"仍在任"，需你判断 |
| 3 | profile.title 由 Work 推断（confidence 0.8） | 已填 | 若职称表述不同，用 overrides 覆盖 |
| 4 | 408 个 raw 文本块（7 个栏目） | 未解析 | 后续按需逐章加 parser |

---

## 8.5 一键构建与三份报告（T1–T6 收尾）

```bash
python -m cvparser.cli build      # extract → sections → items → cv → 校验
```

产出：`output/cv.json`、`cv_validation.json`（结构校验）、`parse_report.json`（解析统计）、
`review_needed.json`（待人工确认）。详见 [DELIVERY.md](DELIVERY.md)。

## 9. 日期语义（新增 `dates_status`）

按审核意见，单日期条目的含义写成了**显式字段**，不靠默认理解：

| 值 | 含义 | 允许组合 |
|---|---|---|
| `range` | 起止都有 | start+end，current=false |
| `open_ended` | CV 写 present | start，end=null，current=true |
| `single_date` | **只有一个日期，结束未知** | start，end=null，current=false |
| `unknown` | 无日期 | start=null |

约定：`end=null` ≠ 已结束；`current=false` ≠ 已离任；`single_date` 不得推断区间。
校验器会检查自洽（`dates_status_conflict`）。
完整定义见 [CV_SCHEMA.md](CV_SCHEMA.md) §7。

## 10. 已知限制

1. **raw_sections 的粒度是文本块**（例如 Professional Activities 191 块 ≈ 191 条，Work 这类多行条目若未解析会拆成多块）——这正是"不伪装成语义条目"的代价，等该章有 parser 再合并。
2. **多个当前职位的 title 取 CV 顺序第一个**（Distinguished Professor）；如果教授有多个同级头衔，需要人工确认。
3. **单日期条目**（2015.12 等）没有推断结束时间，`current=false`。
4. **affiliations 只含 current 职位**，历史职位在 `collections.work` 里。
5. cv.json 766 KB（比 v1 小，因为未解析内容从"条目"变成"块"，少了 data 字段）。
