# Phase 5 设计：Diff / Overrides / 审核发布 / 多 CV 适配

> 只提交设计，不含实现。目标是先把"换一版 PDF 之后怎么办"这条链路做可靠。
> 核心原则：**自动解析永远只是草稿；线上数据只能由 publish 写入。**

---

## 1. 现状与缺口

现在 `python -m cvparser.cli cv` 一次就把 `output/cv.json` 覆盖了。缺三件事：

1. 不知道**和上一版比变了什么**（换版后是新增一篇论文，还是解析退化？）；
2. 人工修改散在 `cms/overrides.json`，没有"确认/忽略/删除"的**决策记录**；
3. 没有一个"**草稿 → 审核 → 发布**"的闸门，自动结果能直接覆盖线上。

Phase 5 就补这三件，外加"换一位教授"的适配机制。

---

## 2. 架构：草稿与线上物理分离

```
                         ┌──────────────────────────────┐
  input/cv.pdf ──build──► │ output/cv.draft.json（草稿） │
                         └───────────┬──────────────────┘
                                     │ validate（有 error 直接停）
                                     ▼
                    ┌────────────────────────────────┐
                    │ diff  vs  site/cv.json（线上）  │──► output/diff.json
                    └───────────────┬────────────────┘
                                    ▼
                    ┌────────────────────────────────┐
                    │ review 队列（待人工决定）        │──► output/review.json
                    └───────────────┬────────────────┘
                                    │  人写 cms/decisions.json
                                    │  人写 cms/overrides.json
                                    ▼
                    ┌────────────────────────────────┐
                    │ publish（合并 + 校验 + 快照）    │──► site/cv.json
                    └───────────────┬────────────────┘      cms/history/cv-<ts>.json
                                    │
                                    └── rollback --to <版本> 可回滚
```

**关键约束（不是约定，是代码层面的）**：

1. `build` 只写 `output/cv.draft.json`，**永不**写 `site/cv.json`；
2. `site/cv.json` 只有 `publish` 能写，且 publish 前必须过校验 + 审核闸门；
3. 每次 publish 先归档当前线上版本，再写新版本（可回滚）。

---

## 3. 目录结构

```
导师cv pages/
├─ input/                      # 原始 PDF（一份 CV 一个文件）
│   └─ cv_20261031.pdf
├─ profiles/                   # 每份 CV 的配置（Phase 5.4）
│   └─ long-cheng.json         # 章节别名、切条规则、连字符判定、本人姓名
├─ cvparser/                   # 核心解析（不随 CV 变，不 import cms）
├─ cms/
│   ├─ overrides.json          # 人工修改（字段级，跨版本持久）
│   ├─ decisions.json          # 审核决定（confirm / ignore / delete）
│   ├─ id_aliases.json         # ID 变更映射（旧 ID → 新 ID）
│   └─ history/
│       ├─ index.json          # 版本清单（时间、sha、统计）
│       └─ cv-2026-12-05T10-30-00.json
├─ output/                     # 流水线中间产物 + 草稿
│   ├─ 01_raw.json / 02_sections.json / 03_items.json
│   ├─ cv.draft.json
│   ├─ diff.json
│   ├─ review.json
│   └─ cv_validation.json
└─ site/
    └─ cv.json                 # 线上数据（只有 publish 写）
```

命名上的变化：现在 `output/cv.json` 变成 **`output/cv.draft.json`**，线上位置是 `site/cv.json`。

---

## 4. 数据流（命令序列）

```bash
# 1. 换版后先构建草稿（含校验）
python -m cvparser.cli build            # → output/cv.draft.json + cv_validation.json

# 2. 和上一版比
python -m cvparser.cli diff             # → output/diff.json
#    首次没有线上版本时：全部算 added

# 3. 生成审核队列
python -m cvparser.cli review           # → output/review.json

# 4. 人工处理：编辑 cms/decisions.json（或后续的审核页）
#    需要改字段：编辑 cms/overrides.json

# 5. 发布（合并覆盖 + 决策 + 校验 + 快照）
python -m cvparser.cli publish          # → site/cv.json + cms/history/…
#    有未决策的 added/removed 时默认拒绝，--allow-unreviewed 可强制

# 6. 回滚
python -m cvparser.cli rollback --to cv-2026-12-04T… 
```

---

## 5. diff.json Schema

```jsonc
{
  "schema_version": "1.0.0",
  "generated_at": "2026-12-05T11:00:00+08:00",

  "base": {                                  // 上一版（线上）
    "version": "cv-2026-12-04T09-00-00",
    "file": "cms/history/cv-2026-12-04T09-00-00.json",
    "sha256": "…"
  },
  "target": {                                // 本次草稿
    "file": "output/cv.draft.json",
    "sha256": "…"
  },

  "stats": {
    "added": 1, "removed": 0, "modified": 3, "unchanged": 336,
    "profile_changed": 1,
    "id_remapped": 0,
    "raw_text_added": 2, "raw_text_removed": 0,
    "undecided": 4
  },

  "profile": {
    "changed": true,
    "fields": {                            // 只列变化的字段
      "title": {"before": "Professor", "after": "Distinguished Professor"},
      "affiliations": {"before": [ … ], "after": [ … ]}
    }
  },

  "collections": [
    {
      "key": "publications",
      "added":   [ {"id": "pub:2027:new-paper", "item": { …完整条目… }} ],
      "removed": [ {"id": "pub:2019:old-paper", "item": { …完整条目… }} ],
      "modified": [
        {
          "id": "pub:2026:h-grace-…",
          "match": "doi",                  // doi | fingerprint | heuristic
          "fields": {                      // 只列变化的字段（点号路径）
            "data.doi": {"before": null, "after": "10.1109/TII.2026.3749278"},
            "data.note": {"before": "in press", "after": null}
          },
          "before": {"data": { … }, "source": { … }, "review": { … }},
          "after":  {"data": { … }, "source": { … }, "review": { … }}
        }
      ],
      "unchanged": 320
    },
    { "key": "work",  "added": [], "removed": [], "modified": [], "unchanged": 13 },
    { "key": "education", … }
  ],

  "raw_sections": {
    "compared_by": "text",                     // 明确：不按页面/块号判断语义
    "semantic_changes": false,                 // 原始块的变化不代表履历增删
    "sections": [
      {
        "key": "awards",
        "blocks_before": 93, "blocks_after": 95,
        "text_added":   [ {"page": 10, "text": "⋆ Recipient of …"} ],
        "text_removed": [],
        "unchanged_texts": 93
      }
    ]
  },

  "id_remap": [
    {
      "old": "pub:2019:adaptive-control-of-robot-manipulators",
      "new": "pub:2019:adaptive-control-of-robotic-manipulators",
      "reason": "title_changed",
      "similarity": 0.94,
      "status": "proposed",                    // proposed | confirmed（写在 cms/id_aliases.json）
      "overrides_affected": ["pub:2019:adaptive-control-of-robot-manipulators"]
    }
  ],

  "decisions": {                               // 从 cms/decisions.json 读到的状态
    "confirmed": ["pub:2026:…"],
    "ignored": [],
    "deleted": [],
    "undecided": ["pub:2027:new-paper"]
  }
}
```

### 5.1 匹配规则（决定"是不是同一条"）

| 栏目 | 主键（按优先级） | 说明 |
|---|---|---|
| publications | ① DOI → ② fingerprint（year+规范化标题）→ ③ 启发式（同年 + 首作者相同 + 标题相似度 ≥ 0.9） | DOI 最稳；标题修正时靠启发式给出 `id_remap` 建议 |
| work | 规范化(position) + 规范化(organization) + start.year | 同一职位换表述时给出 remap 建议 |
| education | degree_level + 规范化(institution) + start.year | 同上 |
| research_interests | 规范化(label) | 标签增删 |
| **raw blocks** | **不匹配**，按"文本多重集"比较 | 见 5.2 |

`match` 字段会写明这一条是用哪种方式匹配上的（`doi` / `fingerprint` / `heuristic` / `id`），审核时能一眼看出可信度。

### 5.2 raw blocks 为什么不能按页码/块号比对

PDF 换版后，一个段落换行、页边距变 1pt、多加一行，页码和块号全会平移。如果按 `(page, block)` 比：

- 整节内容会被误报成"全部删除 + 全部新增"；
- 审核队列瞬间几百条，人根本看不过来。

所以 raw 只做**文本级**比较：

```
对每个栏目：把 blocks 的 raw_text 规范化（去空白、去行尾连字符）后做多重集比较
    text_added   = 新版有、旧版没有的文本（附首次出现的 page）
    text_removed = 旧版有、新版没有的文本
    unchanged_texts = 两边都有的数量
```

并且在 JSON 里显式写 `"semantic_changes": false` —— 提醒消费方：**这里的变化不代表履历条目增删**，只是文本变了，语义判断要等该栏目有了 parser。

---

## 6. Overrides 与决策合并（Phase 5.2）

### 6.1 三层数据

| 文件 | 内容 | 生命周期 |
|---|---|---|
| `cms/overrides.json` | 字段级修改（`set` / `unset` / `delete`） | **永久**，跨版本 |
| `cms/decisions.json` | 审核决定（`confirm` / `ignore` / `delete`） | 永久，按条目 ID |
| `cms/id_aliases.json` | 旧 ID → 新 ID 的确认映射 | 永久 |

```jsonc
// decisions.json
{"schema": 1, "decisions": {
  "pub:2027:new-paper": {"status": "confirmed", "at": "2026-12-05T11:20:00", "by": "editor", "note": "新增，已核对"},
  "pub:2018:neural-information-processing": {"status": "confirmed", "note": "标题已人工确认"},
  "work:2015:senior-research-associate-…": {"status": "ignored", "note": "单日期，暂不处理"}
}}
```

### 6.2 合并顺序（唯一入口）

```
自动条目
  → ① ID 重映射（cms/id_aliases.json，把旧 ID 的 overrides 迁到新 ID）
  → ② overrides（字段级 set / unset / delete）
  → ③ decisions（confirm → review.status=ok；ignore → 保留但标 ignored；delete → 移除）
  → ④ 校验 → 输出
```

优先级：**decisions/overrides > 自动解析 > null**。

### 6.3 ID 变化后怎么找回 overrides

这是最容易丢人工修改的地方。设计分两步：

1. **自动建议**：diff 发现"旧 ID 消失 + 新 ID 出现"且满足相似条件（DOI 相同 / 标题相似 ≥ 0.9 / 同机构同年）→ 在 `diff.json.id_remap` 里给 `status: "proposed"`；
2. **人工确认**：编辑 `id_aliases.json` 写 `{"old": "...", "new": "..."}`；publish 时按映射把旧 ID 的 overrides/decisions 继承到新 ID，并在报告里记 `remapped_overrides: n`。

没确认的 remap **不会**自动迁移（避免把 A 的人工修改错误地套到 B 上），只会在报告里提醒"这些 overrides 没找到目标"。

---

## 7. 审核与发布（Phase 5.3）

### 7.1 review.json（待人工处理清单）

```jsonc
{
  "generated_at": "…",
  "base_version": "cv-2026-12-04T09-00-00",
  "items": [
    {"id": "pub:2027:new-paper", "collection": "publications", "action": "added",
     "summary": "新增论文：Neural …", "suggested": "confirm", "source": {"pages": [31]}},
    {"id": "pub:2018:neural-information-processing", "collection": "publications",
     "action": "inferred", "summary": "标题由 (Eds) 推断", "suggested": "confirm|edit",
     "evidence": "(Eds) 之后原文：…"},
    {"id": "work:2015:…", "collection": "work", "action": "modified",
     "summary": "start 从 2015.12 变为 2015.10", "suggested": "confirm"}
  ]
}
```

队列来源 = diff 的 added/removed/modified + 草稿里 `review.status != ok` 的条目。

### 7.2 publish 的闸门

```
publish 前检查：
  ✗ 校验有 error                       → 拒绝
  ✗ 存在 undecided 的 added/removed    → 拒绝（--allow-unreviewed 可绕过，并记录 bypass）
  ✗ 存在 status=inferred 且未 confirm  → 拒绝
  ✓ 其余 → 归档当前 site/cv.json 到 history/，写新版本，更新 index.json
```

### 7.3 回滚

```
rollback --to cv-2026-12-04T09-00-00
  → 把 history 里该版本复制为 site/cv.json
  → 在 index.json 里记一条 rollback 事件（谁、从哪个版本、到哪个版本）
```

历史版本只增不删；每次 publish/rollback 都写 index.json：

```jsonc
{"versions": [
  {"version": "cv-2026-12-05T11-30-00", "at": "…", "action": "publish",
   "sha256": "…", "stats": {"items": 340, "raw_blocks": 408},
   "base": "cv-2026-12-04T09-00-00", "by": "editor"}
]}
```

---

## 8. 多教授适配（Phase 5.4）

**不改核心解析逻辑**，用 Profile + 配置适配：

```jsonc
// profiles/long-cheng.json
{
  "id": "long-cheng",
  "pdf": "input/cv_20261031.pdf",
  "self_name": "Long Cheng",
  "sections": {
    "aliases": {"Research Projects": "projects", "Teaching Experience": "teaching"},
    "expected": ["Basic Information", "Work Experience", "…"]
  },
  "item_rules": {"publications": {"kind": "numbered", "require_sequence": true}},
  "hyphen": {"decisions": {"am|plification": "merge"}},
  "header_style": {"min_size": 15.0, "color": "#701112"}
}
```

加载顺序：`config.py 默认值` ← `profiles/<id>.json` 覆盖。

适配另一位教授的流程（兼容性测试）：

1. 把 PDF 放进 `input/`，写一个 profile（先只填 `pdf` / `self_name`）；
2. 跑 `build`，看 `cv_validation.json` 的 `unknown_headings` 与 `raw_sections`；
3. 按报告补 `sections.aliases` / `item_rules` / `hyphen`；
4. 只在新章节需要**新字段**时，才考虑写新 parser（`parsers/<section>.py`），
   并保持"itemizer 只切、parser 只解"的边界。

**明确不做**：为某一位教授在核心模块里加 if 分支、改 `itemizer` 的通用逻辑。

---

## 9. 实施顺序（建议）

| 步骤 | 内容 | 验收 |
|---|---|---|
| 5.0 | 重命名 `output/cv.json` → `cv.draft.json`，新增 `site/` 与 `cms/history/` | 现有 148 个测试全绿 |
| 5.1 | `diff.py`：匹配 + 差异 + `id_remap` 建议 | 用"上一版 = 当前版本"跑出 0 变更；造 2 版构造新增/删除/修改 |
| 5.2 | `cms/merge.py`：overrides + decisions + aliases 合并 | 覆盖/删除/确认/重映射四类用例 |
| 5.3 | `publish` / `rollback` / `review` 命令 + 闸门 | 未决策时拒绝发布；回滚后文件与历史一致 |
| 5.4 | profile 加载 + 第二位教授跑通 build | 不改核心代码即可出草稿 |

先把 5.1–5.3 做扎实（你说优先保证匹配、覆盖、审核发布），5.4 单独一轮。

---

## 10. 风险与待确认

| 风险 | 应对 |
|---|---|
| 匹配启发式误配（两篇不同论文被当成"修改"） | 只有 DOI 或指纹命中才算"修改"；启发式只用于**建议** remap，不直接判定修改 |
| 换版后 ID 大面积变化 | 注册表 + diff 的 remap 建议；`id_aliases.json` 人工确认 |
| raw 文本变化噪音大 | 只做文本多重集比较 + `semantic_changes: false`，不进审核队列 |
| 未审核内容被发布 | publish 是唯一写 `site/cv.json` 的入口，且有闸门 |

### 需要你确认的 4 个决定

1. **草稿/线上分离**：`output/cv.draft.json` + `site/cv.json` + `cms/history/`，同意吗？
2. **publish 闸门**：存在 undecided 的 added/removed 或未 confirm 的 inferred 时**默认拒绝**（可 `--allow-unreviewed` 强制并记录），同意吗？
3. **raw 比较方式**：只做文本多重集 + 标 `semantic_changes: false`，不进审核队列，同意吗？
4. **ID 重映射**：自动只给建议，必须人工写 `id_aliases.json` 才迁移 overrides，同意吗？

确认后我按 5.0 → 5.1 → 5.2 → 5.3 实现，每步跑测试并给实际 diff 样例。
