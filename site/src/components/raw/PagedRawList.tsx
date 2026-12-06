import { useSearchParams } from 'react-router-dom'
import Pagination from '../ui/Pagination'
import type { RawLine } from '../../lib/rawText'

interface Props {
  lines: RawLine[]
  pageSize: number
  noun?: string
}

/**
 * 原文长列表的分页呈现（Professional Activities / Awards）。
 *
 * 和 Publications 用同一套分页组件，但**没有筛选**：
 * 这两栏的条目结构是自由文本，做成筛选等于要解析年份、机构，属于加工。
 * 页码写在 URL (?page=2)，可分享、可刷新、可后退。
 */
export default function PagedRawList({ lines, pageSize, noun = 'entries' }: Props) {
  const [params, setParams] = useSearchParams()

  const pageCount = Math.max(1, Math.ceil(lines.length / pageSize))
  const raw = Number.parseInt(params.get('page') ?? '1', 10)
  const page = Math.min(Math.max(1, Number.isFinite(raw) ? raw : 1), pageCount)

  const start = (page - 1) * pageSize
  const slice = lines.slice(start, start + pageSize)

  const goToPage = (next: number) => {
    const p = new URLSearchParams(params)
    if (next > 1) p.set('page', String(next))
    else p.delete('page')
    setParams(p, { replace: true })
    requestAnimationFrame(() => {
      document.getElementById('raw-list-top')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }

  return (
    <div>
      <div id="raw-list-top" className="results-count" aria-live="polite">
        Showing {start + 1}–{start + slice.length} of {lines.length} {noun}
      </div>

      <ol className="raw-list">
        {slice.map((line, i) => (
          <li
            className={`raw-item${line.level > 0 ? ' is-child' : ''}`}
            key={`${start + i}-${line.text.slice(0, 24)}`}
          >
            {line.text}
          </li>
        ))}
      </ol>

      <Pagination page={page} pageCount={pageCount} onChange={goToPage} />
    </div>
  )
}
