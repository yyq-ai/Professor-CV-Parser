import type { RawSection } from '../data/types'

/**
 * 未结构化栏目（Activities / Funding / Teaching / Awards / Students / Patents）
 * 的**唯一**清洗入口。
 *
 * 只做排版，不做内容加工：
 *   - 合并 PDF 提取产生的断行（行尾 `-` 直接拼，否则补一个空格）
 *   - 去掉 `⋆` / `–` 等项目符号，只留文字
 *   - `⋆` 开头视为新条目；`–` 开头视为上一层级；无标记视为上一条的续行
 *
 * 绝不：改写文字、删减内容、重排顺序、推断分组。
 * 结果是渲染用的中间结构，**不写回 cv.json**。
 */

export type RawMarker = 'bullet' | 'dash' | 'number' | 'none'

export interface RawLine {
  text: string
  /** 0 = 顶层条目，1 = 缩进一级（仅当原文写明了层级） */
  level: number
  marker: RawMarker
}

const BULLET = /^[⋆•·]\s*/
const DASH = /^[–—]\s*|^-\s+/
const NUMBER = /^(\d+)\.\s+/

function joinBlockLines(raw: string): string {
  const lines = raw
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l.length > 0)

  let out = ''
  for (const line of lines) {
    if (!out) {
      out = line
      continue
    }
    // 行尾是连字符：断词，直接拼（interven- + tion → intervention）
    if (out.endsWith('-')) {
      out = out.slice(0, -1) + line
    } else {
      out = `${out} ${line}`
    }
  }
  return out.replace(/\s{2,}/g, ' ').trim()
}

/**
 * 把一个 raw_section 的 408 块，合并成可渲染的条目行。
 *
 * 块数 ≠ 条目数：Funding 的 72 块合并后是 38 条，Students 的 42 块是
 * 3 个分组头 + 35 个姓名 + 4 个续行。所以这里按「标记」而不是按「块」切分。
 */
export function parseRawSection(section: RawSection | undefined): RawLine[] {
  if (!section) return []

  const out: RawLine[] = []

  for (const block of section.blocks) {
    const text = joinBlockLines(block.raw_text ?? '')
    if (!text) continue

    if (BULLET.test(text)) {
      out.push({ text: text.replace(BULLET, ''), level: 0, marker: 'bullet' })
      continue
    }

    if (DASH.test(text)) {
      out.push({ text: text.replace(DASH, ''), level: 1, marker: 'dash' })
      continue
    }

    const numbered = NUMBER.exec(text)
    if (numbered) {
      // 保留原编号，去掉句点后的空格由 CSS 控制
      out.push({ text: text, level: 0, marker: 'number' })
      continue
    }

    // 无标记：视为上一条的续行，拼回去
    const prev = out[out.length - 1]
    if (prev) {
      prev.text = prev.text.endsWith('-')
        ? prev.text.slice(0, -1) + text
        : `${prev.text} ${text}`
    } else {
      out.push({ text, level: 0, marker: 'none' })
    }
  }

  return out
}
