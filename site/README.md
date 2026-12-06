# site/ — 学术主页前端

React + TypeScript + Vite，构建产物是纯静态文件，部署在 GitHub Pages。

数据来源只有一份：仓库根的 `output/cv.json`（由 `cvparser` 生成）。

## 命令

```bash
source tools/env.sh      # 项目内 Node 环境（首次或新开终端时）
cd site

npm run sync:data        # output/cv.json → public/data/cv.json；input/*.pdf → public/files/cv.pdf
npm run dev              # 本地开发 http://localhost:5173/Professor-CV-Parser/
npm run typecheck        # 类型检查（src + vite.config.ts）
npm run build            # 生产构建 → dist/，并生成 404.html 回退
npm run preview          # 预览构建产物
node scripts/smoke.mjs   # 渲染冒烟测试（需先 preview 起来，见下）
```

`sync:data` 在每次解析器重新产出 `cv.json` 之后都要跑一次，否则页面还是旧数据。

## 渲染冒烟测试

构建成功不等于页面能渲染。Provider 没包住、fetch 路径写错、路由 basename 不匹配，
这些在 `vite build` 时都不会报错。跑一次真实 DOM 验证：

```bash
npx vite preview --port 4174 &
node scripts/smoke.mjs "http://localhost:4174/Professor-CV-Parser/" 2500 "320 entries"
# 第 4 个参数是可选断言：页面里必须出现这段文字
```

## 结构

```
public/data/cv.json    构建时同步，不入库（.gitignore）
public/files/cv.pdf    同上
src/data/types.ts      cv.json 的类型，逐字段对照 schema 1.1.0
src/data/useCv.ts      加载 + schema 版本校验（1.x 以外直接报错）
src/data/selectors.ts  取栏目、算统计（所有数字现算，不硬编码）
src/lib/rawText.ts     未结构化栏目的唯一清洗入口（只排版，不回写数据）
src/routes.ts          8 条路由（首页 + 6 栏目 + CV），Navbar 与 Routes 共用
```

## 三个必须知道的约束

1. **`base` 必须是 `/Professor-CV-Parser/`**，否则 GitHub Pages 子路径下 CSS/JS 全部 404。
   换自定义域名时用 `VITE_BASE=/ npm run build` 覆盖。

2. **`collections` 是数组**，不是 `{ key: [...] }`。取数据一律
   `collections.find(c => c.key === 'publications')`。

3. **未结构化栏目只能读 `raw_sections[].blocks[].raw_text`**，那里没有字段。
   第一版按原文展示，不允许伪造结构化记录。

## 部署

推到 GitHub 后由 Actions 构建 `site/` 并发布 `dist/`。`dist/404.html` 是 SPA 回退：
直接访问 `/publications` 或刷新时，Pages 返回它，前端路由再接管。
