import type { DatePoint } from '../data/types'

/** 日期点 → "2025.10" / "2025" / "" */
export function formatPoint(p: DatePoint | null | undefined): string {
  if (!p) return ''
  const year = p.year ?? ''
  return p.month ? `${year}.${String(p.month).padStart(2, '0')}` : String(year)
}

interface DateRangeInput {
  start: DatePoint | null
  end: DatePoint | null
  current: boolean
  dates_status: string
  dates_raw?: string | null
}

/**
 * 严格按 dates_status 渲染，绝不补 CV 没写的东西：
 *   range       → "2014.11 — 2022.12"
 *   open_ended  → "2025.10 — present"
 *   single_date → "2015.12"（原文只有起始，不加破折号也不加 present）
 */
export function formatDates(d: DateRangeInput): string {
  const start = formatPoint(d.start)
  switch (d.dates_status) {
    case 'open_ended':
      return start ? `${start} — present` : ''
    case 'single_date':
      return start
    case 'range':
      return `${start} — ${formatPoint(d.end)}`
    default:
      return d.dates_raw ?? start
  }
}

/** "School of AI · UCAS · Beijing" —— 去掉空项，不留多余的间隔点 */
export function joinParts(parts: Array<string | null | undefined>, sep = ' · '): string {
  return parts.filter(Boolean).join(sep)
}

export function initials(display: string): string {
  return display
    .split(/\s+/)
    .map((w) => w[0] ?? '')
    .join('')
    .slice(0, 2)
    .toUpperCase()
}
