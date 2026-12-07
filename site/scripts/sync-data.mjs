/**
 * 把解析器产物同步到前端静态目录。
 *
 *   output/cv.json            → site/public/data/cv.json
 *   input/cv_20261031.pdf     → site/public/files/cv.pdf
 *
 * 为什么复制而不是让 Vite 直接引用 ../../output：
 *   1. 数据与构建解耦 —— 将来接 CMS 换个数据文件即可，不动前端代码；
 *   2. 避免把整个 output/ 和解析器目录暴露给构建工具的 fs 访问。
 *
 * public/data/cv.json 已在 .gitignore 里，仓库里不会出现两份数据。
 */
import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const siteRoot = path.resolve(here, '..')
const projectRoot = path.resolve(siteRoot, '..')

const src = path.join(projectRoot, 'output', 'cv.json')
const dstDir = path.join(siteRoot, 'public', 'data')
const dst = path.join(dstDir, 'cv.json')

if (!existsSync(src)) {
  console.error(`✗ 找不到 ${src}`)
  console.error('  先运行：python -m cvparser.cli build')
  process.exit(1)
}

mkdirSync(dstDir, { recursive: true })
copyFileSync(src, dst)

const raw = readFileSync(dst, 'utf8')
const cv = JSON.parse(raw)
const kb = (statSync(dst).size / 1024).toFixed(0)

console.log(`✓ cv.json  ${kb} KB  schema ${cv.schema_version}  ${cv.stats.items} items`)

// CV 原件：/cv 页下载用。文件不在也不阻断构建，只是下载链接会 404。
const pdfSrc = path.join(projectRoot, 'input', 'cv_20261031.pdf')
const pdfDstDir = path.join(siteRoot, 'public', 'files')
const pdfDst = path.join(pdfDstDir, 'cv.pdf')

if (existsSync(pdfSrc)) {
  mkdirSync(pdfDstDir, { recursive: true })
  copyFileSync(pdfSrc, pdfDst)
  const pdfKb = (statSync(pdfDst).size / 1024).toFixed(0)
  console.log(`✓ cv.pdf   ${pdfKb} KB`)
} else {
  console.warn(`! 找不到 ${pdfSrc}，/cv 页的下载链接会失效`)
}
