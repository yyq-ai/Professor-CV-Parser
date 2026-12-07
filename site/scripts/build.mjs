/**
 * 构建脚本：vite build → 生成路由级静态壳 → 404 回退 → 体积报告。
 *
 * 为什么需要"路由级静态壳"（方案 B）：
 *   GitHub Pages 对 /publications 这类路径没有对应文件，只能回退到 404.html，
 *   **返回的状态码是 404**。Google 会把 404 当成页面不存在，即使内容正常。
 *
 *   这里在构建后为每个路由生成一份 dist/<route>/index.html：
 *   - 标题、描述、canonical、og 全部换成该页的
 *   - 正文仍由 JS 渲染（不做 SSR，避免 hydration 不一致）
 *   于是 /publications 命中真实文件 → HTTP 200，且 head 是这一页自己的。
 */
import { spawnSync } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { gzipSync } from 'node:zlib'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const siteRoot = path.resolve(here, '..')
const dist = path.join(siteRoot, 'dist')
const viteBin = path.join(siteRoot, 'node_modules', 'vite', 'bin', 'vite.js')

if (!existsSync(viteBin)) {
  console.error('✗ 找不到 vite，先运行 npm install')
  process.exit(1)
}

const result = spawnSync(process.execPath, [viteBin, 'build'], {
  cwd: siteRoot,
  stdio: 'inherit',
})

if (result.status !== 0) {
  console.error('✗ vite build 失败')
  process.exit(result.status ?? 1)
}

/* ── 路由级静态壳 ───────────────────────────────────────── */

const ORIGIN = 'https://yyq-ai.github.io/Professor-CV-Parser'

/** 与 src/routes.ts 保持一致；改路由时两边都要动 */
const ROUTES = [
  { path: 'publications', title: 'Publications', desc: 'Complete list of peer-reviewed publications' },
  { path: 'teaching', title: 'Teaching & Students', desc: 'Courses taught, current students and alumni' },
  { path: 'activities', title: 'Professional Activities', desc: 'Memberships and professional service' },
  { path: 'awards', title: 'Honors and Awards', desc: 'Honors and awards received' },
  { path: 'patents', title: 'Patents', desc: 'Granted patents' },
  { path: 'funding', title: 'Funding & Project', desc: 'Funded research projects' },
  { path: 'cv', title: 'Curriculum Vitae', desc: 'Download the original curriculum vitae (PDF)' },
  { path: 'research', title: 'Research', desc: 'Research interests' },
  { path: 'entries', title: 'Entry index', desc: 'Find the stable uid of any entry' },
]

const esc = (s) =>
  String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** 从已同步的数据里取姓名/职称，保证标题和页面上的称呼一致 */
let person = { name: 'Long Cheng', role: '', affiliation: '' }
try {
  const cv = JSON.parse(readFileSync(path.join(siteRoot, 'public', 'data', 'cv.json'), 'utf8'))
  person = {
    name: cv.profile?.name?.display ?? person.name,
    role: cv.profile?.title ?? '',
    affiliation: cv.profile?.affiliations?.[0]?.name ?? '',
  }
} catch {
  console.warn('! 读不到 public/data/cv.json，路由壳将使用默认姓名')
}

const template = readFileSync(path.join(dist, 'index.html'), 'utf8')

const withMeta = (html, { url, title, description }) =>
  html
    .replace(/<title>[^<]*<\/title>/, `<title>${esc(title)}</title>`)
    .replace(
      /<meta name="description" content="[^"]*"\s*\/?>/,
      `<meta name="description" content="${esc(description)}">`,
    )
    .replace(/<link rel="canonical" href="[^"]*"\s*\/?>/, `<link rel="canonical" href="${url}">`)
    .replace(/<meta property="og:url" content="[^"]*"\s*\/?>/, `<meta property="og:url" content="${url}">`)
    .replace(
      /<meta property="og:site_name"[^>]*>/,
      `$&\n    <meta property="og:title" content="${esc(title)}">` +
        `\n    <meta property="og:description" content="${esc(description)}">`,
    )

let routeCount = 0
for (const route of ROUTES) {
  const url = `${ORIGIN}/${route.path}/`
  const title = `${route.title} — ${person.name}`
  const description = `${route.desc} — ${[person.role, person.affiliation].filter(Boolean).join(', ')}.`

  const dir = path.join(dist, route.path)
  mkdirSync(dir, { recursive: true })
  writeFileSync(path.join(dir, 'index.html'), withMeta(template, { url, title, description }), 'utf8')
  routeCount += 1
}

console.log(`\n✓ ${routeCount} 个路由级静态壳（/publications/ 等直接命中，不再走 404）`)

/* ── SPA 回退 ───────────────────────────────────────────── */

copyFileSync(path.join(dist, 'index.html'), path.join(dist, '404.html'))
console.log('✓ dist/404.html（未知路径的回退）')

/* ── 体积报告 ───────────────────────────────────────────── */

function walk(dir) {
  const out = []
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) out.push(...walk(full))
    else out.push(full)
  }
  return out
}

const files = walk(dist)
let rawTotal = 0
let gzTotal = 0
const rows = []

for (const file of files) {
  const buf = readFileSync(file)
  const gz = gzipSync(buf, { level: 9 }).length
  rawTotal += buf.length
  gzTotal += gz
  rows.push([path.relative(dist, file).replace(/\\/g, '/'), buf.length, gz])
}

rows.sort((a, b) => b[1] - a[1])

console.log('\n构建产物：')
for (const [name, raw, gz] of rows.slice(0, 10)) {
  console.log(
    `  ${String((raw / 1024).toFixed(0)).padStart(6)} KB  (${String((gz / 1024).toFixed(0)).padStart(4)} KB gz)  ${name}`,
  )
}
if (rows.length > 10) console.log(`  … 另有 ${rows.length - 10} 个文件`)

console.log(
  `\n合计 ${rows.length} 个文件：${(rawTotal / 1024 / 1024).toFixed(2)} MB 原始，` +
    `${(gzTotal / 1024).toFixed(0)} KB gzip`,
)

if (statSync(dist).isDirectory()) {
  console.log(`✓ 构建完成：${dist}`)
}
