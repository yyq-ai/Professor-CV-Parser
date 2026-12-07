/**
 * 渲染冒烟测试：用 jsdom 真正执行打包后的 JS，确认 React 能挂载、数据能加载。
 *
 * 为什么需要：构建成功 ≠ 页面能渲染。Provider 没包住、fetch 路径写错、
 * 路由 basename 不匹配，这些在 `vite build` 时都不会报错，只有跑起来才炸。
 * 本机沙箱里 Edge 无头起不来，所以用 jsdom 代替。
 *
 * 为什么手动 eval：jsdom 不支持 <script type="module">，而 Vite 产出的正是 ES module。
 * 好在没有路由级懒加载时，入口 chunk 是自包含的，可以直接在 window 上求值。
 * 将来若引入 dynamic import，这里会先暴露出来（求值会抛错），不会静默放过。
 *
 * 用法（先把站点跑起来）：
 *   npx vite preview --port 4174
 *   node scripts/smoke.mjs http://localhost:4174/Professor-CV-Parser/
 */
import { JSDOM, VirtualConsole } from 'jsdom'

const target = process.argv[2] ?? 'http://localhost:4174/Professor-CV-Parser/'
const waitMs = Number(process.argv[3] ?? 2500)
/** 可选：页面里必须出现的字符串（用于断言某页真的渲染了预期内容） */
const expect = process.argv[4]

const errors = []
const virtualConsole = new VirtualConsole()
virtualConsole.on('jsdomError', (e) => errors.push(`jsdomError: ${e.message}`))
virtualConsole.on('error', (...args) => errors.push(`console.error: ${args.join(' ')}`))

const pageRes = await fetch(target)
if (!pageRes.ok) {
  console.error(`✗ 打不开 ${target}（HTTP ${pageRes.status}）—— 站点起来了吗？`)
  process.exit(1)
}
const html = await pageRes.text()

const scriptMatch = /<script[^>]*type="module"[^>]*src="([^"]+)"/.exec(html)
if (!scriptMatch) {
  console.error('✗ 页面里找不到 type="module" 的入口脚本')
  process.exit(1)
}
const scriptUrl = new URL(scriptMatch[1], target).href
const jsRes = await fetch(scriptUrl)
const js = await jsRes.text()

const dom = new JSDOM(html, {
  url: target,
  runScripts: 'dangerously',
  pretendToBeVisual: true,
  virtualConsole,
  beforeParse(window) {
    // jsdom 不自带 fetch，转发到 Node 的全局 fetch。
    // 注意两点：
    //  1. 浏览器里相对路径合法，Node 的 fetch 只认绝对 URL，这里补一层解析；
    //  2. jsdom 的 AbortSignal 和 Node 的不是同一个 realm，直接透传会报错，丢掉即可。
    window.fetch = (input, init = {}) => {
      const { signal, ...rest } = init ?? {}
      void signal
      const url = typeof input === 'string' ? new URL(input, target).href : input
      return globalThis.fetch(url, rest)
    }
  },
})
dom.window.eval(js)

await new Promise((resolve) => setTimeout(resolve, waitMs))

const { document } = dom.window
const text = document.body.textContent?.replace(/\s+/g, ' ').trim() ?? ''
const rootChildren = document.getElementById('root')?.children.length ?? 0

console.log(`URL    ${target}`)
console.log(`入口   ${scriptUrl.split('/').pop()}（${(js.length / 1024).toFixed(0)} KB）`)
console.log(`#root  ${rootChildren} 个子节点`)
console.log(`正文   ${text.slice(0, 260)}${text.length > 260 ? '…' : ''}`)

if (errors.length > 0) {
  console.error('\n✗ 控制台报错：')
  for (const e of errors) console.error('  ' + e)
  process.exit(1)
}

if (rootChildren === 0) {
  console.error('\n✗ #root 为空 —— React 没有挂载')
  process.exit(1)
}

if (/Could not load cv\.json/.test(text)) {
  console.error('\n✗ 数据加载失败（见页面错误提示）')
  process.exit(1)
}

if (expect && !text.includes(expect)) {
  console.error(`\n✗ 页面里没有找到预期内容：${JSON.stringify(expect)}`)
  process.exit(1)
}

console.log('\n✓ 渲染正常，无控制台错误')
dom.window.close()
