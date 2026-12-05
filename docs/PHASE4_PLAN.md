# Phase 4 设计：面向网页的 cv.json（方案，暂不编码）

> 目标：把 Phase 3 的解析结果**转换**成网页可直接消费的数据，而不是把 `02_sections.json` 复制一份。
> 原则：解析器不认识网页；网页不需要懂 PDF；中间数据保留可追溯性。

---

## 1. 三层数据的关系

```
input/cv.pdf
   │  Phase 1  pdf_reader        → 01_raw.json      页/块/行/span（含坐标、字号）
   │  Phase 2  sections          → 02_sections.json 章节 + 块碎片引用
   │  Phase 3  itemizer+parser   → 03_items.json    条目 + 字段 + 来源位置
   ▼
   Phase 4  builder（本设计）     → cv.json          面向网页的稳定结构
                                   review.json      需人工确认清单
                                   diff.json        与上一版的差异
```

| 层 | 服务对象 | 能否被网页直接读 | 说明 |
|---|---|---|---|
| 01/02/03 | 开发者、审核 | 不建议 | 结构贴近 PDF 排版，字段是"提取视角" |
| **cv.json** | 网页 / CMS | **是** | 字段是"展示视角"，与 PDF 排版解耦 |

三条硬规矩：

1. `cv.json` 不引用 `page/block` 作为**主键**（只作为溯源字段保留）；
2. 解析器（Phase 1–3）不 import 任何 Phase 4 代码；
3. Phase 4 不修改 01/02/03，只读。

---

## 2. cv.json 顶层结构

```jsonc
{
  "schema_version": "1.0.0",
  "generated_at": "2026-12-05T00:10:00+08:00",
  "source": {
    "pdf": {"file": "input/cv_20261031.pdf", "sha256": "253574db…", "pages": 30},
    "pipeline": {"raw": "1", "sections": "2.0", "items": "3.0", "schema": "1.0.0"}
  },
  "profile": { … },            // 个人基本信息（单例）
  "collections": [ … ],        // 按栏目组织的条目（数组，顺序即展示顺序）
  "stats": { … }               // 计数与审核状态汇总
}
```

为什么是 `profile` + `collections`：

- `profile` 永远只有一个，单独放，网页头部直接读；
- 其余栏目数量随 CV 变化（有的教授没有 Patents），用数组更灵活；
- 每个 collection 自带 `key`（规范键）和 `title`（CV 原文），网页用 key 路由、用 title 显示。

---

## 3. profile

```jsonc
"profile": {
  "id": "long-cheng",
  "name": {"display": "Long Cheng", "prefix": "Dr.", "given": "Long", "family": "Cheng"},
  "title": null,
  "affiliations": [
    {"name": "University of Chinese Academy of Sciences", "role": "Distinguished Professor", "current": true},
    {"name": "Institute of Automation, Chinese Academy of Sciences", "role": "Adjunct Professor", "current": true}
  ],
  "contact": {
    "emails": ["chenglong@ucas.ac.cn", "long.cheng.1982@gmail.com"],
    "phones": ["86-10-82544741", "86-10-88256540"],
    "fax": "86-10-82544531",
    "address": {
      "raw": "Room 317, Zonghe Building, No. 19 Yuquan Road, Shijingshan District, Beijing, China, 100049",
      "room": "317", "building": "Zonghe Building", "street": "No. 19 Yuquan Road",
      "district": "Shijingshan District", "city": "Beijing", "country": "China", "postcode": "100049"
    },
    "orcid": "0000-0001-7565-8788",
    "homepages": ["http://people.ucas.ac.cn/~chenglong"],
    "scholar": "https://scholar.google.com/citations?user=mwId02MAAAAJ&hl=en&oi=ao"
  },
  "research_interests": ["Rehabilitation robot", "Human-robot interaction", "Tactile perception",
                          "Intelligent control", "Neural networks"],
  "source": {"refs": [{"page": 1, "block": 2, "lines": [0, 8]}]}
}
```

要点：

- **保留 `raw`**：地址拆成 room/building/postcode 是推断，原始串必须留着（拆错时可回退）；
- `research_interests` 从 Research Interests 章节抽取，但**不放进 collection**（它是标签，不是条目）；
- `affiliations` 目前只能从封面/Work Experience 粗提，Phase 4 首版可置空，网页隐藏即可。

---

## 4. collections 与 item 信封

### 4.1 collection

```jsonc
{
  "key": "publications",                 // 规范键（网页路由用）
  "title": "Publications",               // CV 原文标题
  "type": "bibliography",                // 数据类型，见 §4.3
  "order": 11,                           // 展示顺序（按 PDF 章节顺序）
  "source_section_id": "S11",
  "pages": [13, 30],
  "item_count": 320,
  "groups": [ … ],                       // 可选：子类（Publications 专用）
  "items": [ … ]
}
```

### 4.2 item 信封（所有条目统一）

```jsonc
{
  "id": "pub:2026:torque-sensorless-physical-human-robot",
  "order": 1,                            // 栏目内顺序
  "group": "journal",                    // 可选：子类
  "review": {"status": "ok", "reasons": []},
  "source": {
    "pages": [13],
    "refs": [{"page": 13, "block": 14, "lines": [0, 1]}],
    "raw_text": "1. Zhenghua Ma, Long Cheng, … in com-\npliant robotic joints,” …, accepted, 2026."
  },
  "data": { … }                          // 按 type 不同
}
```

- `source.refs` 是**溯源**，不是主键；网页平时不用，审核页用来"跳到 PDF 第几页"。
- `raw_text` 永远保留（跨行原样），即使 `data` 已经规范化。
- `review.status` 三态：`ok` / `inferred`（推断，如编著书标题）/ `not_parsed`（只有原文，没解析字段）。

### 4.3 各栏目的 `type` 与 `data`

| collection key | type | data 字段（都可为 null） |
|---|---|---|
| `basic_info` | `key_value` | 由 profile 承载，collection 可省略 |
| `work` | `timeline` | `position`, `organization`, `department`, `location`, `start{raw,year,month}`, `end{raw,year,month}`, `current`, `description[]` |
| `education` | `timeline` | `degree`, `major`, `institution`, `start`, `end`, `advisors[]`, `honors` |
| `research_interests` | `tags` | `label` |
| `professional_activities` | `list` | `role`, `organization`, `detail`, `start`, `end`, `current` |
| `projects` | `list` | `name`, `grant_no`, `role`, `period`, `amount`, `description` |
| `teaching` | `list` | `course_code`, `course_name`, `period` |
| `awards` | `list` | `name`, `level`, `issuer`, `year`, `rank` |
| `students` | `list` | `name`, `degree`, `status`, `destination`, `group` |
| `patents` | `list` | `title`, `patent_no`, `country`, `inventors[]`, `date` |
| `publications` | `bibliography` | 见 §4.4 |
| `references` | `text` | `text` |

> 首版只有 `publications` 有 `data`；其余章节 `type` 保留、`data` 为空、`review.status="not_parsed"`，
> 网页可以先按 `source.raw_text` 原样展示，等 parser 补齐后再填 `data`。

### 4.4 publications 的 data

```jsonc
"data": {
  "authors": [
    {"name": "Zhenghua Ma", "is_self": false},
    {"name": "Long Cheng", "is_self": true, "highlight": "bold"}
  ],
  "title": "Torque-sensorless physical human-robot interaction in compliant robotic joints",
  "title_source": "quoted",              // quoted | eds_inferred
  "venue": {"name": "IEEE Robotics and Automation Letters", "type": "journal"},
  "volume": null, "issue": null, "pages": null, "article_no": null,
  "year": 2026,
  "doi": null,
  "note": "accepted",
  "number_in_source": 1                  // PDF 里的编号，便于对照
}
```

`groups`（Publications 的子类）：

```jsonc
"groups": [
  {"key": "edited_book", "title": "Edited Book", "count": 2},
  {"key": "book_chapter", "title": "Book Chapter", "count": 1},
  {"key": "editorial", "title": "Editorial", "count": 6},
  {"key": "journal", "title": "Referred Journal Papers", "count": 188},
  {"key": "conference", "title": "Referred International Conference Papers", "count": 116},
  {"key": "chinese_journal", "title": "Referred Papers in Chinese Journals", "count": 7}
]
```

网页做"一大栏 + 子类筛选"时：用 `groups` 渲染筛选器，用 `item.group` 过滤，**不需要懂 PDF**。

---

## 5. 从 03_items.json 到 cv.json 的转换流程

```
03_items.json ──┐
02_sections.json├─► build_profile()      Basic Information → profile
                │   build_collections()  publications → 完整 data；其余 → raw item
                │   assign_ids()         稳定 id（见 §6）
                │   merge_overrides()    cms_overrides.json 人工修改
                │   validate()           schema + 计数 + id 唯一
                └─► cv.json / review.json / diff.json
```

| 步骤 | 输入 | 输出 | 失败时 |
|---|---|---|---|
| 1 profile | 02 的 Basic Information 内容 | profile | 解析不全 → 字段留 null，不猜 |
| 2 collections | 03 的 items + 02 的 section 顺序 | 12 个 collection | 未解析章节 → raw item |
| 3 ids | 条目内容 | 稳定 id | 冲突 → 加短哈希后缀 |
| 4 overrides | cms_overrides.json | 合并后的条目 | 找不到 id → 记 warning |
| 5 validate | 上述结果 | 通过/报错 | 计数不符、id 重复 → 拒绝输出 |
| 6 diff | 新 cv.json + 旧 cv.json | diff.json | 无旧版 → 跳过 |

---

## 6. id 的稳定性（CMS 更新时最关键）

PDF 每次更新，条目会增删、编号会变。**id 不能依赖编号**，否则所有 id 平移，CMS 里的关联全部失效。

提议：

```
publications:  pub:<year>:<title-slug>         例  pub:2026:torque-sensorless-physical-human-robot
其他（已解析）:  <key>:<year>:<slug>
未解析（raw）:   <key>:raw-<hash8>             例  work:raw-3f9a1c2b
```

- `title-slug`：标题小写、非字母数字转 `-`、截断 48 字符；
- 标题缺失或 slug 冲突时，追加 `-<hash8>`；
- 条目**改名**会导致 id 变化 —— 这是预期行为（内容真的变了），由 diff.json 报"删除+新增"，CMS 侧看到后手动合并；
- 编号（`number_in_source`）只作为字段保留，**不参与 id**。

---

## 7. 人工审核与 CMS 维护

### 7.1 review.json（给审核用，不面向访客）

```jsonc
{
  "generated_at": "…",
  "items": [
    {"id": "pub:2018:neural-information-processing", "collection": "publications",
     "status": "inferred",
     "reasons": ["title_inferred_from_eds"],
     "evidence": "(Eds) 之后原文：Neural Information Processing, Springer LNCS, vols. 11301-11307, …",
     "suggested_action": "确认标题是否为 Neural Information Processing"}
  ]
}
```

当前会进 review.json 的：2 条编著书（标题推断）。连字符 13 条已确认，不再进。

### 7.2 cms_overrides.json（人工修改层，不放进解析器）

PDF 是**内容源**，但有些东西 PDF 里没有或写错（个人主页链接失效、职称变化、要隐藏某条）。

```jsonc
{
  "overrides": {
    "pub:2018:neural-information-processing": {
      "set": {"data.title": "Neural Information Processing"},
      "confirm": true                       // 人工确认后，review.status 变 ok
    },
    "profile": {
      "set": {"contact.homepages": ["https://people.ucas.ac.cn/~chenglong"]}
    }
  }
}
```

构建时合并，**PDF 重新生成不会覆盖人工修改**。这解决了"每次换 PDF 都要手工重改"的问题。

### 7.3 diff.json（换版时看变化）

```jsonc
{
  "previous": {"sha256": "…", "generated_at": "…"},
  "added":   [{"id": "pub:2027:new-paper", "title": "…"}],
  "removed": [{"id": "pub:2025:old-paper"}],
  "changed": [{"id": "pub:2026:h-grace…", "fields": {"doi": [null, "10.1109/…"]}}]
}
```

CMS 的工作流：**换 PDF → 跑流水线 → 看 review.json 和 diff.json → 处理 overrides → 发布**。

---

## 8. 适配其他教授 CV

| 差异点 | 处理方式 |
|---|---|
| 章节名称不同（Research Projects vs Funding & Project） | `section_type` + 别名表；`collections[].title` 保留原文 |
| 章节缺失/新增 | collections 是数组，少一个不影响；未知章节进 `other:<slug>`，`data` 为空、原文保留 |
| 列表符号不同（`•` `-` `▪`） | 每份 CV 一份 config：`SECTION_ITEM_RULES` |
| 论文格式不同（APA/IEEE/中文） | 换 `publications` parser 或加配置；itemizer 不动 |
| 语言（中/英） | 字段名保持英文；`title/venue` 保留原语言；`slug` 生成时非 ASCII 用哈希 |
| 没有的字段（无 DOI、无卷期） | 一律 null，网页渲染时跳过 |

**建议的目录演进**（Phase 5）：

```
configs/
  long-cheng.py          # 章节白名单、切条规则、连字符判定
  another-prof.py
```

`config.py` 变成"默认配置 + 从 configs/<id> 加载"。

---

## 9. 需要人工确认 / 存在不确定性的地方

| # | 内容 | 当前状态 | 在 cv.json 里的标记 |
|---|---|---|---|
| 1 | 2 条编著书标题（`(Eds)` 推断） | 已标 partial + evidence | `review.status="inferred"` |
| 2 | 13 条连字符判定 | 已人工确认并固化 | 不再标记（但 `raw_text` 保留原形） |
| 3 | Work/Education/Activities 等 8 个章节的字段 | 未解析（只有原文） | `review.status="not_parsed"` |
| 4 | Students 的 35 个 `–` 条目 | 被 3 个标签吞并（见 ITEMIZER_SCOPE.md） | `review.status="partial_structure"` |
| 5 | profile 的地址拆分、姓名拆分 | 启发式推断 | `profile` 保留 `raw`，拆出的字段不覆盖原文 |
| 6 | venue 里含年份（如 `Proceeding of The 2024 IEEE …`） | 故意不剥离 | 原样存 `venue.name`，不另设 `year_in_venue` |
| 7 | 35% 条目没有卷期、97% 没有 DOI | CV 本身如此 | 字段 null，网页跳过 |
| 8 | 作者名消歧、机构抽取 | 未做 | 后续阶段再加，`authors[].affiliation` 预留 |

---

## 10. 待你确认的问题

1. **结构选型**：`profile` + `collections[]`（本文方案），还是把所有内容塞进一个 `sections[]`？
2. **未解析章节**：首版用 `raw_text` 直出（网页先能看），还是等 parser 补齐再进 cv.json？
3. **id 策略**：`年份 + 标题 slug` 可以吗？（编号不进 id，避免换版时全量平移）
4. **overrides 机制**：接受"PDF 生成 + 人工覆盖层"两层结构吗？
5. **cv.json 体积**：预计 1–1.5 MB（自包含原文）。可接受，还是要求网页按需加载分片？
