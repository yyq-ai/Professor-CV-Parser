import { useMemo, useState } from 'react'
import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import Pagination from '../components/ui/Pagination'
import type { CvDocument } from '../data/types'

const PAGE_SIZE = 50

/**
 * 条目索引（只读）。
 *
 * 用途：编辑内容时先在 Pages CMS 里填一条 uid，而 uid 不直观。
 * 这个页面让人按标题搜到目标条目，复制它的 uid 即可。
 *
 * 只读，不需要登录，也不会改动任何数据。
 */
export default function EntriesPage() {
  return (
    <PageShell title="Entry index" lede="Copy the uid into Pages CMS">
      <p className="prose">
        在 <strong>Pages CMS</strong>（app.pagescms.org）里新增一条修改时，需要填 <code>uid</code>。
        在这里搜索标题，复制对应的 uid 即可：
        <code>pub:0042</code> 这类编号<strong>不随标题改变</strong>，是稳定的引用方式。
      </p>
      <DataBoundary>{(cv) => <EntriesBody cv={cv} />}</DataBoundary>
    </PageShell>
  )
}

function EntriesBody({ cv }: { cv: CvDocument }) {
  const [query, setQuery] = useState('')
  const [active, setActive] = useState<string[]>([]) // 空 = 全部栏目
  const [page, setPage] = useState(1)
  const [copied, setCopied] = useState<string | null>(null)

  const items = useMemo(
    () => cv.collections.flatMap((c) => c.items.map((item) => ({ collection: c.key, item }))),
    [cv],
  )

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return items.filter(({ collection, item }) => {
      if (active.length && !active.includes(collection)) return false
      if (!q) return true
      const d = item.data as Record<string, unknown>
      const text = [
        item.id,
        item.uid,
        d.title,
        d.position,
        d.degree,
        d.label,
        d.organization,
        (d.venue as { name?: string } | undefined)?.name,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      return text.includes(q)
    })
  }, [items, query, active])

  const collectionCounts = useMemo(() => {
    const map = new Map<string, number>()
    for (const { collection } of items) map.set(collection, (map.get(collection) ?? 0) + 1)
    return map
  }, [items])

  const toggle = (key: string) => {
    setActive((prev) => (prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]))
    setPage(1)
  }

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, pageCount)
  const slice = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)

  const copy = async (uid: string) => {
    try {
      await navigator.clipboard.writeText(uid)
      setCopied(uid)
      window.setTimeout(() => setCopied((c) => (c === uid ? null : c)), 1500)
    } catch {
      setCopied(null)
    }
  }

  return (
    <div>
      <div className="entries-toolbar">
        <input
          className="filters__search"
          type="search"
          placeholder="搜索标题 / 职位 / 标签 / uid…"
          value={query}
          aria-label="Search entries"
          onChange={(e) => {
            setQuery(e.target.value)
            setPage(1)
          }}
        />
        <span className="raw-count">{filtered.length} 条</span>
      </div>

      <div className="filters__chips">
        <button
          type="button"
          className={`chip${active.length === 0 ? ' is-active' : ''}`}
          aria-pressed={active.length === 0}
          onClick={() => {
            setActive([])
            setPage(1)
          }}
        >
          全部<span className="chip__count">{items.length}</span>
        </button>
        {cv.collections.map((c) => (
          <button
            key={c.key}
            type="button"
            className={`chip${active.includes(c.key) ? ' is-active' : ''}`}
            aria-pressed={active.includes(c.key)}
            onClick={() => toggle(c.key)}
          >
            {c.title}
            <span className="chip__count">{collectionCounts.get(c.key) ?? 0}</span>
          </button>
        ))}
      </div>

      <ul className="entry-list">
        {slice.map(({ collection, item }) => {
          const d = item.data as Record<string, unknown>
          const title =
            String(d.title ?? '') ||
            String(d.position ?? '') ||
            String(d.degree ?? '') ||
            String(d.label ?? '') ||
            item.id

          return (
            <li className="entry-row" key={item.id}>
              <div className="entry-row__main">
                <div className="entry-row__title">{title}</div>
                <div className="entry-row__meta">
                  <span className="entries-tag">{collection}</span>
                  {item.review.status !== 'ok' ? (
                    <span className="entries-tag entries-tag--warn">{item.review.status}</span>
                  ) : null}
                  <span className="entry-row__uid">{item.uid ?? '（无 uid）'}</span>
                </div>
              </div>
              <button
                type="button"
                className="button button--ghost"
                onClick={() => item.uid && copy(item.uid)}
                disabled={!item.uid}
              >
                {copied === item.uid ? '已复制' : '复制 uid'}
              </button>
            </li>
          )
        })}
      </ul>

      <Pagination page={safePage} pageCount={pageCount} onChange={setPage} />
    </div>
  )
}
