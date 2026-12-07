# 更新流程：换一版 CV 之后怎么做

> 适用场景：导师发来新的 PDF，需要把网站内容更新到最新。

---

## 0. 准备

```bash
# 项目根目录
source tools/env.sh          # 用项目内的 Node（不要用系统 node）
.venv/Scripts/python.exe -V  # Python 环境，确认能用
```

---

## 1. 放入新的 PDF

1. 把新 PDF 放进 `input/`
2. 打开 `cvparser/config.py`，把 `INPUT_PDF` 改成新文件名：

```python
INPUT_PDF = PROJECT_ROOT / "input" / "cv_20270101.pdf"
```

> 文件名要改对，否则解析器还在读旧文件。

---

## 2. 重新解析

```bash
.venv/Scripts/python.exe -m cvparser.cli build
```

大约 1 秒，会重新生成 `output/` 下的全部产物。

---

## 3. 检查报告（**必做**）

打开这两个文件，看有没有需要人工处理的东西：

| 文件 | 看什么 |
|---|---|
| `output/review_needed.json` | 待确认条目（如标题是推断的）。数量 > 0 就要处理 |
| `output/cv_validation.json` | `ok` 是否为 true，`warnings` 里有什么 |

**处理待确认条目的方法**：把确认结果写进 `cms/overrides.json`：

```json
{
  "schema": 1,
  "overrides": {
    "pub:2018:neural-information-processing": { "confirm": true }
  }
}
```

然后重跑第 2 步。

---

## 4. 本地预览

```bash
cd site
npm run sync:data      # output/cv.json → site/public/data/
npm run build          # 生成 dist/
npx vite preview --port 4175
```

打开 `http://127.0.0.1:4175/Professor-CV-Parser/` 逐页看一遍：

- 首页：姓名、职称、单位、时间线条数
- Publications：总数是否变化、分页是否正常
- Teaching / Activities / Awards / Funding / Patents：条目数对不对
- 页脚：`CV last updated` 日期是否变成新版 PDF 的日期

---

## 5. 上传到 GitHub

**关键：必须在仓库根目录上传，不能在子目录里点 Add file。**

需要上传的文件（只看变化的部分）：

```
output/cv.json                  ← 数据，必传
output/cv_validation.json       ← 校验报告
output/parse_report.json        ← 解析报告
output/review_needed.json       ← 待确认清单
cms/overrides.json              ← 如果改过
cvparser/config.py              ← 如果改了文件名
input/<新的PDF>                 ← 新 PDF 本身
site/src/**                     ← 如果改了页面代码
```

**上传后确认**：文件列表里的路径应该是 `output/cv.json`，**不是** `site/output/cv.json`。看到 `site/`、`site/site/` 前缀就说明站错目录了，取消重来。

---

## 6. 线上验证

1. 仓库 **Actions** 标签，等 `Deploy site to GitHub Pages` 变绿
2. 打开 `https://yyq-ai.github.io/Professor-CV-Parser/`
3. 重点看：页脚日期、Publications 总数、任意一个栏目的条目数

---

## 7. 出问题怎么回滚

**方式一（推荐）**：GitHub 网页上找到上一次正常提交 → 用 `Revert` 生成反向提交。

**方式二**：本地重新上传上一版的 `output/cv.json`（需要你事先留一份备份）。

**方式三**：如果只是页面样式坏了，本地 `git log` 找到对应提交，把文件恢复后重新上传。

---

## 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| Actions 红叉，报 `npm ci` 失败 | `package-lock.json` 与 `package.json` 不一致 | 本地 `npm install` 后一起上传 lock 文件 |
| 页面 404 | 上传位置错了（进了子目录） | 检查仓库里的文件路径 |
| 内容没更新 | 只传了 `site/`，没传 `output/cv.json` | 补传数据文件 |
| 页脚日期没变 | 新 PDF 的页脚日期没被解析到 | 检查新 PDF 页脚是否有 `Last update:`，以及 `profile.meta.last_updated` |
| 某条论文标题不对 | 解析器推断错误 | 在 `cms/overrides.json` 里用 `set` 覆盖 `data.title` |

---

# 附录：用后台修改内容（Pages CMS）

> 后台是**独立网站** <https://app.pagescms.org>，不在本站里，也不需要自己部署服务器。

## 首次配置（只需一次）

1. 用 GitHub 账号登录 <https://app.pagescms.org>
2. 安装它的 GitHub App，授权 `Professor-CV-Parser` 仓库
3. 选中该仓库，它会自动读取根目录的 `.pages.yml`
4. 左侧出现「内容修改」一个区域

## 日常修改流程

```
1. 打开网站 → /entries（条目索引）→ 搜索要改的那条 → 复制 uid（如 pub:0042）
2. 打开 app.pagescms.org → 内容修改 → 新增一行
3. 填 uid，再填要改的字段（留空的字段不会改动原文）
4. 保存 → Pages CMS 自动提交到 GitHub
5. Actions 重新构建，1–2 分钟后线上生效
```

## 能改什么

| 字段 | 说明 |
|---|---|
| `uid` | 必填，从 /entries 复制 |
| `title` / `venue` / `volume` / `issue` / `pages` / `year` / `note` | 留空 = 不修改 |
| `hidden` | 勾上 = 网站上不显示（数据仍在，取消勾选即恢复） |
| `confirm` | 确认解析器推断出来的内容 |

## 不能改什么

- **不能新增条目**：条目来自 PDF 解析，新增会和原文对不上
- **不能改作者顺序、条目顺序、id**：会破坏 CV 原序和链接锚点
- **不能改未结构化栏目的文字**：那些栏目是原文直出，要改就改 PDF

## 数据怎么走

```
Pages CMS → cms/edits.json（列表）
                ↓ 构建时
         cvparser 转成覆盖表（按 uid）
                ↓
         cv.json（合并后的最终数据）
```

`cms/overrides.json` 仍然保留，给脚本或手工维护用；两者会合并，`edits.json` 优先。
