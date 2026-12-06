/**
 * 对比度审计：按 WCAG 2.1 计算文字与背景的对比度（AA 正文要求 >= 4.5）。
 *
 * 直接用 layout.css / tokens.css 里的实际色值，不凭感觉。
 * 用法：node scripts/check-contrast.mjs
 */

function hexToRgb(hex) {
  const h = hex.replace('#', '')
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h
  return [0, 2, 4].map((i) => Number.parseInt(full.slice(i, i + 2), 16))
}

function luminance([r, g, b]) {
  const srgb = [r, g, b].map((v) => {
    const c = v / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * srgb[0] + 0.7152 * srgb[1] + 0.0722 * srgb[2]
}

function ratio(fg, bg) {
  const [l1, l2] = [luminance(hexToRgb(fg)), luminance(hexToRgb(bg))].sort((a, b) => b - a)
  return (l1 + 0.05) / (l2 + 0.05)
}

const PAIRS = [
  ['正文 ink / 页面底', '#15171a', '#faf6f1'],
  ['次要 muted / 页面底', '#575d66', '#faf6f1'],
  ['弱化 faint / 页面底', '#666b72', '#faf6f1'],
  ['弱化 faint / 暖底', '#666b72', '#f6efe8'],
  ['主色 wine / 页面底', '#82272f', '#faf6f1'],
  ['金色 gold / 页面底', '#7a5c35', '#faf6f1'],
  ['金色 gold / 联系区底', '#7a5c35', '#f1e4da'],
  ['金色 gold / 面板底', '#7a5c35', '#f3e7dc'],
  ['金色 gold / 卡片面', '#7a5c35', '#fffcf8'],
  ['导航 muted / 顶栏', '#575d66', '#f3eae1'],
  ['导航 wine / 激活底', '#82272f', '#f6e9ea'],
  ['按钮白字 / wine', '#ffffff', '#82272f'],
  ['徽章金 / 金底', '#7c5a2c', '#f8f0e2'],
  ['卡片 muted / 卡片面', '#575d66', '#fffcf8'],
  ['面板 muted / 面板底', '#575d66', '#f3e7dc'],
]

let failed = 0
for (const [label, fg, bg] of PAIRS) {
  const r = ratio(fg, bg)
  const ok = r >= 4.5
  if (!ok) failed += 1
  console.log(`${ok ? '✓' : '✗'} ${label.padEnd(22)} ${r.toFixed(2)}:1`)
}

console.log(`\n${PAIRS.length - failed}/${PAIRS.length} 通过 AA（4.5:1）`)
process.exit(failed === 0 ? 0 : 1)
