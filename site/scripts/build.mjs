/**
 * 构建脚本：vite build + GitHub Pages 的 404 回退 + 体积报告。
 *
 * 为什么需要 404.html：
 *   GitHub Pages 是纯静态托管，直接访问 /publications 或刷新页面时
 *   找不到对应文件会返回 404。复制一份 index.html 改名 404.html，
 *   Pages 就会把它当作 SPA 入口返回，前端路由再按 location.pathname 渲染。
 */
import { spawnSync } from 'node:child_process'
import { copyFileSync, existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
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

// SPA 回退
copyFileSync(path.join(dist, 'index.html'), path.join(dist, '404.html'))
console.log('\n✓ dist/404.html（SPA 回退）')

// 体积报告：原始 vs gzip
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
  console.log(`  ${String((raw / 1024).toFixed(0)).padStart(6)} KB  (${String((gz / 1024).toFixed(0)).padStart(4)} KB gz)  ${name}`)
}
if (rows.length > 10) console.log(`  … 另有 ${rows.length - 10} 个文件`)

console.log(
  `\n合计 ${rows.length} 个文件：${(rawTotal / 1024 / 1024).toFixed(2)} MB 原始，` +
    `${(gzTotal / 1024).toFixed(0)} KB gzip`,
)

if (statSync(dist).isDirectory()) {
  console.log(`✓ 构建完成：${dist}`)
}
