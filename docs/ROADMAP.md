# 后续规划：内容管理与批量导入

> 这份文档记录**尚未实现**的需求与设计约束，避免以后做方案时丢失上下文。
> 当前阶段（截至 Phase 6）没有后台，内容更新靠「重新解析 + 上传文件」。

---

## 1. 目标

| 需求 | 说明 |
|---|---|
| **导师自助更新** | 不用懂 git、不用找我们，能在网页上确认或修改内容 |
| **解析器批量导入** | 换一位教授时，能复用同一套解析器与站点，而不是重做一遍 |

---

## 2. 三条不可动摇的约束

这三条来自项目一路走下来的原则，做后台时不能破：

1. **PDF 是内容源**。`cv.json` 每次由解析器重建，任何后台都不能直接改它——否则下次重跑解析就被覆盖。
2. **人工修改走覆盖层**。`cms/overrides.json` 支持 `set / unset / delete / confirm`，构建时合并。后台要写的是这里。
3. **不重新分类、不加工原文**。未结构化的栏目只能按原文渲染；后台也不提供"把这些条目重新分组"这类能力。

---

## 3. 开工前必须先修的地基

### 条目 ID 不稳定

现在的 ID 形如 `pub:2018:neural-information-processing` = **年份 + 标题 slug**。

问题：如果导师在 PDF 里改了标题，指纹变化 → 解析器分配**新 ID** → 旧 ID 上的 overrides 全部失联（会被记进 `unapplied` 报告，但不会自动迁移）。

**做后台之前必须**：给条目分配不可变 `uid`（如 `pub:2018:0042`），标题只作为可读别名。否则导师每改一次标题，他的修改就丢一次。

---

## 4. 分阶段方案

### 阶段一：审阅台（低成本，零后端）

- 由 `review_needed.json` + `overrides.json` 生成一个本地页面
- 导师勾选"确认 / 隐藏 / 修改某字段"
- 页面导出一段 JSON，粘贴进仓库

**优点**：不需要服务器、不需要账号。**缺点**：仍要碰 GitHub。

### 阶段二：Git-based CMS（推荐）

- 接 [Decap CMS](https://decapcms.org/) 或 Sveltia CMS，挂在 `/admin` 路径
- 表单字段映射到 overrides，导师用 GitHub 账号登录，改完直接提交
- 提交 → Actions 构建 → 1–2 分钟上线
- 需要：GitHub OAuth 代理（可用免费方案），导师被加为仓库 collaborator

**字段白名单**（必须限制，否则会破坏结构）：

| 允许 | 禁止 |
|---|---|
| `data.title` / `venue` / `volume` / `pages` / `note` / `year` | `id` / `order` / `authors` 顺序 |
| `confirm`（确认推断条目） | 新增条目（必须改 PDF） |
| `delete`（隐藏某条） | 改变栏目归属 |

### 阶段三：批量导入（多份 CV）

现状：`cvparser/config.py` 里把 PDF 路径、本人姓名、栏目白名单写死了。

要做批量导入，需要抽出 `profiles/<id>.json`：

```jsonc
{
  "id": "long-cheng",
  "pdf": "input/cv_20261031.pdf",
  "self_name": "Long Cheng",
  "sections": { "aliases": {}, "expected": [...] },
  "site": { "base": "/Professor-CV-Parser/", "title": "..." }
}
```

然后：

```
profiles/          每位教授一份配置
output/<id>/       每份 CV 的解析产物
site/              同一套站点，构建时读对应 profile
```

批量命令设想：`python -m cvparser.cli build --all-profiles`

---

## 5. 建议顺序

```
Phase 6（当前）  预渲染壳 + 更新文档
  ↓
1. 加不可变 uid（解析器，1 轮）
2. 审阅台（1 轮）
3. Decap CMS（1–2 轮）
4. 多 profile + 批量导入（2 轮）
```

**为什么不在现在做**：站点结构（栏目、字段范围）还在收尾阶段，后台表单要依赖最终的字段清单。等 Phase 6 交付、站点定稿后再做，能少返工。

---

## 6. 数据层接口（已实现）

站点与数据的连接点收在一个文件里：`site/src/data/source.ts`。

```ts
interface CvSource {
  id: string
  load(signal?: AbortSignal): Promise<CvDocument>
}
```

三种使用方式：

| 场景 | 做法 |
|---|---|
| 现在 | 默认 `staticJsonSource`，读 `public/data/cv.json` |
| 将来接后台 | 构建时设 `VITE_API_URL=https://api.example.com`，自动切到 `apiSource` |
| 测试 | `<CvProvider source={fakeSource}>` 直接喂假数据 |

**接口契约**：`GET {VITE_API_URL}/cv.json` 返回**与 cv.json 结构完全一致**的文档
（同样的 `schema_version`、同样的字段）。前端字段名不变，后端可以是数据库、CMS 或别的服务。

**为什么要这样留**：静态站和接口站共用同一套页面代码，切换只改构建参数，
不存在"为了上线接口再改一遍前端"的二次开发。
