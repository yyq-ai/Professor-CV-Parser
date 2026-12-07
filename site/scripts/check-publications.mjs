/**
 * Publications 页回归检查：真实执行打包后的 JS，核对筛选/分页的实际结果。
 *
 * 用法（先起预览服务）：
 *   npx vite preview --port 4176
 *   node scripts/check-publications.mjs http://127.0.0.1:4176/Professor-CV-Parser
 */
import { JSDOM } from 'jsdom'

const arg = process.argv[2] ?? 'http://127.0.0.1:4176/Professor-CV-Parser'
// 必须带尾斜杠：Vite preview 对 "/repo" 返回 404，对 "/repo/" 才走 SPA 回退
const base = arg.replace(/\/+$/, '') + '/'

async function render(path) {
  const url = base + 'publications' + path
  const html = await (await fetch(url)).text()
  const m = /<script[^>]*type="module"[^>]*src="([^"]+)"/.exec(html)
  const js = await (await fetch(new URL(m[1], url))).text()
  const dom = new JSDOM(html, {
    url,
    runScripts: 'dangerously',
    pretendToBeVisual: true,
    beforeParse(window) {
      window.fetch = (input, init = {}) => {
        const { signal, ...rest } = init ?? {}
        void signal
        return globalThis.fetch(typeof input === 'string' ? new URL(input, url).href : input, rest)
      }
    },
  })
  dom.window.eval(js)
  await new Promise((r) => setTimeout(r, 2000))
  const d = dom.window.document
  const fromSel = d.querySelector('select[aria-label="Year from"]')
  const toSel = d.querySelector('select[aria-label="Year to"]')
  return {
    rows: d.querySelectorAll('.pub').length,
    count: d.querySelector('.results-count')?.textContent?.trim() ?? '',
    chips: [...d.querySelectorAll('.chip')].map((c) => c.textContent.replace(/\s+/g, ' ').trim()),
    empty: Boolean(d.querySelector('.empty')),
    firstYear: d.querySelector('.pub-year__title')?.textContent ?? '',
    fromOptions: fromSel ? fromSel.options.length : 0,
    toOptions: toSel ? toSel.options.length : 0,
  }
}

const cases = [
  { label: '默认（旧→新）', path: '' },
  { label: '仅期刊', path: '?type=journal' },
  { label: '期刊+会议', path: '?type=journal,conference' },
  { label: '方向=Rehab', path: '?topic=Rehabilitation%20robot' },
  { label: '搜索 tactile', path: '?q=tactile' },
  { label: '搜索无结果', path: '?q=zzzzz' },
  { label: '第 7 页', path: '?page=7' },
  { label: '2020–2026', path: '?from=2020&to=2026' },
  { label: '只选起点 2020', path: '?from=2020' },
  { label: '只选终点 2015', path: '?to=2015' },
  { label: '起点>终点(倒置)', path: '?from=2020&to=2015' },
  { label: 'CV 原序', path: '?sort=cv' },
]

for (const c of cases) {
  const r = await render(c.path)
  const extra = r.empty ? '空状态' : r.firstYear ? `首年 ${r.firstYear}` : ''
  console.log(
    `✓ ${c.label.padEnd(16)} 行数 ${String(r.rows).padStart(2)} | ${r.count.padEnd(28)} | ${extra}`,
  )
  if (c.path.includes('from=2020') || c.path.includes('to=2015')) {
    console.log(`    年份选项：起 ${r.fromOptions} 个 / 止 ${r.toOptions} 个`)
  }
  if (c.path === '') console.log('    chips:', r.chips.join(' / '))
}
