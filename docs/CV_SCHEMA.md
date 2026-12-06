# cv.json Schema 规范（v1.1.0）

> 面向网页与 CMS 的最终数据结构。解析中间产物（01/02/03）不在本规范范围内。
> 本文是**约定**：字段含义、空值含义、ID 规则、校验规则都以这里为准。

---

## 1. 顶层结构

```jsonc
{
  "schema_version": "1.1.0",
  "generated_at": "2026-12-05T10:30:00+08:00",
  "source": {
    "pdf": {"file": "input/cv_20261031.pdf", "sha256": "2535…", "pages": 30},
    "pipeline": {"raw": "1", "sections": "2.0", "items": "3.0", "schema": "1.1.0"}
  },
  "profile": { … },          // 个人信息（单例）
  "collections": [ … ],      // 已语义解析的栏目
  "raw_sections": [ … ],     // 未解析栏目（原样文本块）
  "stats": { … }
}
```

三段式的理由：

| 部分 | 含义 | 消费者 |
|---|---|---|
| `profile` | 姓名、联系方式、职称、所属机构 | 网页头部 |
| `collections` | 有 `data` 的语义条目（工作、教育、兴趣、论文） | 列表/时间线/文献组件 |
| `raw_sections` | 只有 `raw_text` 的原始块（未解析栏目） | 兜底展示；有 parser 后再迁入 collections |

**不变量**：同一个 `key` 只能出现在 `collections` 或 `raw_sections` 之一，不会两处都有。

---

## 2. profile

```jsonc
{
  "id": "profile",
  "name": {"display": "Long Cheng", "given": "Long", "family": "Cheng", "prefix": null},
  "title": "Distinguished Professor",
  "affiliations": [{
    "name": "University of Chinese Academy of Sciences",
    "role": "Distinguished Professor",
    "unit": "School of Artificial Intelligence",
    "location": "Beijing, China",
    "current": true,
    "record_id": "work:2025:distinguished-professor-university-of-chinese",
    "confidence": 0.9
  }],
  "contact": {
    "emails": ["chenglong@ucas.ac.cn", "long.cheng.1982@gmail.com"],
    "phones": ["86-10-82544741", "86-10-88256540"],
    "fax": "86-10-82544531",
    "address": {"raw": "Room 317, …", "room": "317", "building": "Zonghe Building",
                "street": "No. 19 Yuquan Road", "district": "Shijingshan District",
                "city": "Beijing", "country": "China", "postcode": "100049"},
    "orcid": "0000-0001-7565-8788",
    "homepages": ["http://people.ucas.ac.cn/~chenglong"],
    "scholar": "https://scholar.google.com/citations?user=…"
  },
  "inference": {
    "title": {"from": "work", "record_id": "work:2025:…", "confidence": 0.8,
              "refs": [{"page": 1, "block": 3, "lines": [0, 1]}]},
    "affiliations": {"from": "work", "record_ids": ["work:2025:…"], "confidence": 0.75}
  },
  "source": {"refs": [{"page": 1, "block": 2, "lines": [0, 8]}]}
}
```

| 字段 | 含义 | 空值含义 |
|---|---|---|
| `title` | 职称，从 Work 的**当前**职位推断 | null = 没有当前职位或无法推断，见 `inference.title.reason` |
| `affiliations` | 当前任职机构（只含 `current=true`） | [] = 未推断 |
| `inference.*` | 推断来源：`from` / `record_id(s)` / `confidence` / `refs` | null = 该字段不是推断来的 |
| `contact.address.raw` | 地址原文，**永远保留** | null = CV 没写地址 |
| `contact.address.*` | 从原文拆出的分量 | null = 未拆出（不代表地址里没有） |

**覆盖优先**：`cms/overrides.json` 的 `profile` 覆盖在推断之后应用，重新构建不会被推断值盖掉。

---

## 3. collections 与 item

```jsonc
{
  "key": "work",                 // 规范键（网页路由用）
  "title": "Work Experience",    // CV 原文标题
  "type": "timeline",            // 渲染类型：timeline / list / tags / bibliography / text
  "order": 2,                    // 展示顺序（PDF 章节顺序）
  "source_section_id": "S02",
  "pages": [1, 2],
  "item_count": 13,
  "items": [ … ]
}
```

`type` 的取值与栏目：

| type | 栏目 | 条目的 data |
|---|---|---|
| `timeline` | work, education | 职位/学位（见 §4、§5） |
| `tags` | research_interests | `{label}` |
| `bibliography` | publications | 论文（见 §6） |
| `list` / `text` | 目前只出现在 raw_sections | — |

### item 信封（所有 collection 通用）

```jsonc
{
  "id": "work:2025:distinguished-professor-university-of-chinese",
  "order": 1,
  "group": "journal",            // 可选，仅 publications 有
  "review": {"status": "ok", "reasons": [], "evidence": null},
  "source": {
    "pages": [1],
    "refs": [{"page": 1, "block": 3, "lines": [0, 1]}],
    "raw_text": "⋆ Distinguished Professor, 2025. 10 to present\nSchool of …"
  },
  "data": { … }
}
```

| 字段 | 含义 |
|---|---|
| `source.pages` | 涉及的 PDF 页码（1 起） |
| `source.refs[]` | 精确位置：页 + 块 + 行区间（与 `02_sections.json` 的碎片引用一致） |
| `source.raw_text` | 原始文本（跨行原样），**规范化结果不覆盖它** |
| `review.status` | `ok` / `inferred` / `partial`（见 §8） |
| `review.reasons` | 触发该状态的原因代码 |
| `review.evidence` | 推断依据原文（目前只有编著书标题用） |

---

## 4. data.work

| 字段 | 类型 | 含义 | 空值含义 |
|---|---|---|---|
| `position` | string | 职位原文 | null = 未识别 |
| `organization` | string | 机构（含 University/Institute/Academy） | null = 未识别 |
| `department` | string | 部门/实验室（机构之前的部分） | null = 原文没有部门层级 |
| `location` | string | 城市/国家 | null = 原文没写地点 |
| `start` | object | `{raw, year, month}` | null = 没有可识别日期 |
| `end` | object | 同上 | **null 仅表示"CV 未提供结束日期"**，不代表已结束 |
| `current` | bool | 是否在任 | false = **没有足够证据**认定为当前职位 |
| `dates_status` | string | 日期语义（见 §7） | 不允许 null |
| `dates_raw` | string | 日期原文（如 `2025. 10 to present`） | null = 无 |
| `description` | array | 职位描述（本 CV 没有） | [] |
| `confidence` | number | 0–1 的相对置信度 | 0.0 |

---

## 5. data.education

| 字段 | 含义 | 空值含义 |
|---|---|---|
| `degree` | 学位原文（`Ph.D. Degree`） | null = 未识别 |
| `degree_level` | 归一化：`phd` / `master` / `bachelor` | null = 识别不了 |
| `major` | 专业 | null = 原文没写 |
| `institution` / `department` / `location` | 同 work | 同上 |
| `start` / `end` / `current` / `dates_status` / `dates_raw` | 同 work | 同上 |
| `advisors` | 导师姓名数组 | [] |
| `honors` | 荣誉（如 `Graduated with honor`） | [] |
| `confidence` | 0–1 | 0.0 |

---

## 6. data.publications

| 字段 | 含义 |
|---|---|
| `authors[]` | `{name, is_self, bold?}`，`is_self` 标本人 |
| `title` | 标题（引号内或 `(Eds)` 推断） |
| `title_source` | `quoted`（可信）/ `eds_inferred`（**推断，待确认**） |
| `venue` | `{name, type}`，type ∈ journal / conference / edited_book / book_chapter / editorial / chinese_journal |
| `volume` / `issue` / `pages` / `article_no` | 各自原文；没有就是 null |
| `year` | 整数 |
| `doi` | 字符串（含括号里提取的） |
| `note` | 备注（奖项、in press、accepted 等） |
| `number_in_source` | PDF 里的编号，仅用于对照，**不参与 ID** |

---

## 7. 日期语义（`dates_status`）—— 重要

| 值 | 含义 | 允许的组合 |
|---|---|---|
| `range` | 有明确起止 | `start` 非空、`end` 非空、`current=false` |
| `open_ended` | CV 写 "present" | `start` 非空、`end=null`、`current=true` |
| `single_date` | **只有一个日期，结束时间未知** | `start` 非空、`end=null`、`current=false` |
| `unknown` | 没有可识别日期 | `start=null` |

**约定（务必遵守）**：

1. `end=null` 只表示"CV 没有提供结束日期"，**不等于已结束**；
2. `current=false` 只表示"没有足够证据认定为当前职位"，**不等于已离任**；
3. `single_date` **不得**被解释为"已结束"，也**不得**据此推断任职区间；
4. 只有 `open_ended` 才表示"在任中"；
5. 校验器会检查 `dates_status` 与 `current/end` 是否自洽（`dates_status_conflict`）。

本 CV 的实际分布：work 8 条 `range`、2 条 `open_ended`、3 条 `single_date`；education 2 条 `range`。

---

## 8. review.status 与 confidence

| status | 含义 | 当前数量 |
|---|---|---|
| `ok` | 字段齐全、来源可信 | 338 |
| `inferred` | 有字段是**推断**的（如编著书标题），需人工确认 | 2 |
| `partial` | 有 warnings 或置信度 < 0.6 | 0 |

`confidence` 是**相对值**（核心字段全中 0.9 / 缺一个 0.6 / 缺两个以上 0.3），不是概率。
它用于给审核排序，不参与任何自动决策。

---

## 9. raw_sections 与 blocks

```jsonc
{
  "key": "professional_activities",
  "title": "Professional Activities",
  "type": "list",
  "order": 5,
  "source_section_id": "S05",
  "pages": [2, 7],
  "block_count": 191,
  "blocks": [{
    "id": "raw:professional_activities:p2-b18",
    "order": 1,
    "page": 2,
    "block": 18,
    "lines": [0, 0],
    "raw_text": "⋆ Fellow of the IEEE (80704467): 2024–present, …"
  }]
}
```

每个 block 必须保留四样东西（校验器强制）：

| 要求 | 字段 |
|---|---|
| 所属栏目 | 父对象 `key` / `title` / `source_section_id` |
| 原始顺序 | `order`（栏目内 1 起，连续） |
| 原始文本 | `raw_text`（跨行原样） |
| PDF 页码与位置 | `page` + `block` + `lines` |

**ID 规则**：`raw:<栏目>:p<page>-b<block>` 是**位置标识符**，
不承诺跨 PDF 版本稳定 —— 这些内容还没有语义身份，换版后位置变就换 ID。
这与 `collections` 里条目的 ID（指纹+注册表，跨版本稳定）是两套机制，不要混用。

**不合并、不伪装**：block 就是文本块，不代表"一条履历"。
等某栏目有了 parser，再把它的内容迁进 `collections`，`raw_sections` 里移除。

---

## 10. ID 规则

| 类型 | 形态 | 稳定性 |
|---|---|---|
| publications | `pub:<year>:<title-slug>` | 指纹 `doi` > `title:<year>:<slug>` > `raw:<hash>` |
| work | `work:<year>:<position>-<org>` | 同上 |
| education | `edu:<year>:<degree>-<institution>` | 同上 |
| tags | `tag:<label-slug>` | 标签名 |
| raw blocks | `raw:<section>:p<page>-b<block>` | **位置标识符，不承诺稳定** |

- 编号（`number_in_source`）**不参与 ID**，避免换版时全量平移；
- 有 DOI 的论文用 DOI 做指纹，改标题也不换 ID；
- 同指纹但原文不同 → 追加哈希后缀并记入 `id_conflicts`；
- 注册表在 `output/id_registry.json`，重复运行不新增条目。

---

## 11. overrides 规则

```jsonc
{"schema": 1, "overrides": {
  "pub:2018:neural-information-processing": {
    "set": {"data.title": "Neural Information Processing", "data.year": 2018},
    "unset": ["review.evidence"],
    "confirm": true
  },
  "work:2025:adjunct-professor-…": {"delete": true},
  "profile": {"set": {"title": "Professor"}}
}}
```

| 键 | 作用 |
|---|---|
| `set` | 按点号路径覆盖（人工 > 自动 > null） |
| `unset` | 置 null（保留字段结构） |
| `delete` | 整条不输出，记入报告 `deleted`（可恢复） |
| `confirm` | `review.status` → `ok`，清空 reasons，加 `confirmed: true` |

找不到 ID 的覆盖写进报告 `unapplied`，不静默丢弃。

---

## 12. 校验规则

`python -m cvparser.cli cv` 每次构建后自动校验，结果写 `output/cv_validation.json`。

**errors（有错不发布，CLI 退出码 1）**

| code | 触发条件 |
|---|---|
| `missing_schema_version` | 缺 `schema_version` |
| `missing_source_hash` | 缺 PDF sha256 |
| `missing_id` / `duplicate_id` | 条目或 block 缺 ID / ID 重复（跨 collections 与 raw_sections） |
| `missing_source_refs` / `missing_raw_text` | 条目缺来源或原文 |
| `invalid_review_status` | review.status 不在白名单 |
| `item_count_mismatch` / `block_count_mismatch` | 声明的数量与实际不符 |
| `group_count_mismatch` | Publications 子类计数合计 ≠ items 数 |
| `invalid_dates_status` / `dates_status_conflict` | 日期语义非法或与 current/end 矛盾 |

**warnings（可发布，需人看）**

`publication_fields_missing`、`inferred_titles`、`work_incomplete` / `education_incomplete`、
`work_low_confidence` / `education_low_confidence`、`profile_title_missing`、
`affiliation_name_missing`、`raw_sections_present`、`overrides_unapplied`、
`items_deleted_by_override`。

---

## 13. 版本与兼容

- `schema_version` 采用语义化版本：字段**新增**（向后兼容）升 minor（1.0 → 1.1），
  **删除/改义**升 major。
- v1.1.0 相对 v1.0.0 的变化：新增 `dates_status`；结构从"全部塞进 collections"
  改为 `collections + raw_sections`；新增 `profile.inference`。
- 网页应只依赖 `schema_version` 的 major 与本文档，不要依赖解析中间产物。

---

## 14. 面向网站的字段说明

这一节是给前端/组件用的：**照表实现，不用再猜**。
"必填"= 该栏目的正常条目一定有值；缺失时按"缺失处理"列渲染。

### 14.1 profile

| 字段 | 类型 | 用途 | 必填 | 来源 | 缺失时 |
|---|---|---|---|---|---|
| `name.display` | string | 页面标题、首页大标题 | ✅ | Basic Information `Name:` | 整个 profile 视为不完整（校验 warning） |
| `name.given` / `family` | string | 排序、引用格式 | 否 | 从 display 拆分 | null → 用 display |
| `title` | string | 姓名下方的职称 | 否 | Work 当前职位推断 | null → 不渲染该行 |
| `affiliations[]` | array | 单位列表（页面右侧/页脚） | 否 | Work 当前职位 | [] → 不渲染 |
| `affiliations[].name/role/unit/location` | string | 单位名/职位/部门/地点 | 否 | 同上 | null → 省略该项 |
| `contact.emails[]` | array | 联系区 | 否 | `Email:` | [] → 不渲染 |
| `contact.phones[]` / `fax` | array / string | 联系区 | 否 | `Tel:` / `Fax:` | null → 不渲染 |
| `contact.address.raw` | string | 地址整行 | 否 | `Correspondence Address:` | null → 不渲染 |
| `contact.address.room/building/...` | string | 地址拆分（地图/结构化） | 否 | 从 raw 拆分 | null → 用 raw |
| `contact.orcid` | string | ORCID 徽标链接 | 否 | `ORCID:` | null → 不渲染 |
| `contact.homepages[]` / `scholar` | array / string | 个人主页 / 学术主页 | 否 | `Homepage:` | null → 不渲染 |
| `inference.*` | object | 内部溯源（record_id/refs/confidence），**不渲染** | — | 推断过程 | — |

### 14.2 work（type=timeline）

| 字段 | 类型 | 用途 | 必填 | 来源 | 缺失时 |
|---|---|---|---|---|---|
| `position` | string | 时间线标题 | ✅ | 首行 `职位, 日期` | null → 校验 warning |
| `organization` | string | 时间线副标题 | ✅ | 机构行 | null → 显示 department |
| `department` | string | 部门小字 | 否 | 机构行的前段 | null → 省略 |
| `location` | string | 地点 | 否 | 结尾"城市, 国家" | null → 省略 |
| `start` | object `{raw,year,month}` | 排序、显示"2025.10" | ✅ | 日期段 | null → 排序放末尾 |
| `end` | object / null | 结束时间 | 否 | 日期段 | null → 见 `dates_status` |
| `current` | bool | 是否"至今" | ✅ | CV 是否写 present | false → 正常 |
| `dates_status` | enum | **决定怎么显示时间段** | ✅ | 由 start/end/current 推导 | 不允许 null |
| `dates_raw` | string | 原文（悬浮提示） | 否 | 日期段原文 | null → 省略 |
| `description` | array | 职位描述 | 否 | 原文（本 CV 无） | [] → 不渲染 |

**渲染建议**：`range` 显示"起 – 止"；`open_ended` 显示"起 – 至今"；
`single_date` 只显示"起"，**不要补"至今"或"已结束"**。

### 14.3 education（type=timeline）

| 字段 | 类型 | 用途 | 必填 | 来源 | 缺失时 |
|---|---|---|---|---|---|
| `degree` | string | 学位标题（`Ph.D. Degree`） | ✅ | 首行 | null → 校验 warning |
| `degree_level` | enum `phd/master/bachelor` | 图标/分组 | 否 | 从 degree 归一 | null → 用 degree |
| `major` | string | 专业 | 否 | `degree in <major>` | null → 省略 |
| `institution` | string | 学校 | ✅ | 机构行 | null → 校验 warning |
| `department` | string | 院系 | 否 | 机构行前段 | null → 省略 |
| `location` | string | 地点 | 否 | 结尾 | null → 省略 |
| `start` / `end` / `dates_status` | 同上 | 时间段 | ✅ | 首行日期段 | 同上 |
| `advisors[]` | array | 导师 | 否 | `Advisors:` | [] → 省略 |
| `honors[]` | array | 荣誉 | 否 | `(Graduated with honor)` | [] → 省略 |

### 14.4 publications（type=bibliography）

| 字段 | 类型 | 用途 | 必填 | 来源 | 缺失时 |
|---|---|---|---|---|---|
| `authors[]` | array `{name,is_self,bold?}` | 作者列表，本人加粗 | ✅ | 引号前 | [] → 校验 warning |
| `title` | string | 文献标题 | ✅ | 引号内（或 `(Eds)` 推断） | null → 校验 warning |
| `title_source` | enum `quoted/eds_inferred` | 标"推断"徽标 | 否 | 解析 | null → 不显示徽标 |
| `venue.name` | string | 期刊/会议名 | ✅ | 引号后 | null → 校验 warning |
| `venue.type` | enum | 过滤/图标 | 否 | 子类映射 | unknown → 用 group |
| `volume` / `issue` / `pages` / `article_no` | string | 文献细节 | 否 | 正则 | null → 省略（**不要填占位符**） |
| `year` | int | 排序、年份筛选 | ✅ | 文本最后一个 4 位年 | null → 校验 warning |
| `doi` | string | 外链 `https://doi.org/<doi>` | 否 | 正则（含括号内） | null → 不显示链接 |
| `note` | string | 奖项/in press 等标签 | 否 | 句末括号或状态词 | null → 省略 |
| `number_in_source` | int | 内部对照，**不渲染** | — | PDF 编号 | — |
| `group` | string（item 级） | 子类筛选 | ✅ | Phase 2 子标题 | other |

**子类筛选**：用 `collections[].groups`（key/title/count）渲染筛选器，
按 `item.group` 过滤，**不需要解析 PDF**。

### 14.5 research_interests（type=tags）

| 字段 | 类型 | 用途 | 必填 | 来源 | 缺失时 |
|---|---|---|---|---|---|
| `label` | string | 标签文字 | ✅ | `⋆` 行 | null → 跳过该条 |

### 14.6 raw_sections（未解析栏目）

| 字段 | 类型 | 用途 | 必填 | 来源 | 缺失时 |
|---|---|---|---|---|---|
| `key` / `title` | string | 栏目锚点/标题 | ✅ | Phase 2 章节 | — |
| `blocks[].raw_text` | string | 原样文本（可换行） | ✅ | PDF 文本块 | 不会缺失（校验 error） |
| `blocks[].page` / `block` / `lines` | int / int / [int,int] | 回溯 PDF 位置 | ✅ | 同上 | 校验 error |
| `blocks[].order` | int | 栏目内顺序 | ✅ | 文档顺序 | — |
| `blocks[].id` | string | 位置标识 `raw:<key>:p<页>-b<块>` | ✅ | 位置 | **不要**当稳定主键用 |

**渲染建议**：`white-space: pre-line` 直接显示 `raw_text`，按 `order` 排序；
不要尝试从文本里再拆条目（那是 parser 的活）。

---

## 15. profile.meta（v1.2.0 新增）

PDF 页脚带有 `Last update: September 28, 2026`，它不属于任何章节（落在 `unassigned` 里，
`reason=footer`）。这是唯一一条"PDF 里有、结构化字段拿不到"的元信息，网页页脚需要它。

| 字段 | 类型 | 用途 | 必填 | 来源 | 缺失时 |
|---|---|---|---|---|---|
| `profile.meta.last_updated.raw` | string | 原样日期，如 `September 28, 2026` | 否 | 页脚 | 整个 `meta` 可缺省 |
| `profile.meta.last_updated.iso` | string \| null | 规范化 `2026-09-28`，便于机器读 | 否 | 由 raw 解析 | 解析失败为 null |

**为什么要单独放**：`generated_at` 是"这次解析跑的时间"，`last_updated` 是"这份 CV 最后修订的时间"，
两者含义不同，不能互相顶替。网页应优先显示 `last_updated`。
