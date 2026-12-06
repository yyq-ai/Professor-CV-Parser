interface Props {
  page: number
  pageCount: number
  onChange: (page: number) => void
}

/** 页码窗口：首页、末页、当前页 ±2，中间用 … 收拢 */
function pageWindow(page: number, pageCount: number): Array<number | '…'> {
  const pages = new Set<number>([1, pageCount, page])
  for (let p = page - 2; p <= page + 2; p += 1) {
    if (p >= 1 && p <= pageCount) pages.add(p)
  }
  const sorted = Array.from(pages).sort((a, b) => a - b)

  const out: Array<number | '…'> = []
  let prev = 0
  for (const p of sorted) {
    if (prev && p - prev > 1) out.push('…')
    out.push(p)
    prev = p
  }
  return out
}

export default function Pagination({ page, pageCount, onChange }: Props) {
  if (pageCount <= 1) return null

  return (
    <nav className="pager" aria-label="Pagination">
      <button
        type="button"
        className="pager__step"
        onClick={() => onChange(page - 1)}
        disabled={page === 1}
      >
        ← Prev
      </button>

      <ol className="pager__pages">
        {pageWindow(page, pageCount).map((p, i) =>
          p === '…' ? (
            <li key={`gap-${i}`} className="pager__gap" aria-hidden="true">
              …
            </li>
          ) : (
            <li key={p}>
              <button
                type="button"
                className={`pager__page${p === page ? ' is-active' : ''}`}
                aria-current={p === page ? 'page' : undefined}
                onClick={() => onChange(p)}
              >
                {p}
              </button>
            </li>
          ),
        )}
      </ol>

      <button
        type="button"
        className="pager__step"
        onClick={() => onChange(page + 1)}
        disabled={page === pageCount}
      >
        Next →
      </button>
    </nav>
  )
}
