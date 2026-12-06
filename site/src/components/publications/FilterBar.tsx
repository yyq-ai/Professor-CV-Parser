import type { PublicationGroup } from '../../data/types'
import type { PublicationQuery, SortKey } from '../../data/publications'
import { PUBLICATION_GROUP_LABELS, PUBLICATION_GROUP_ORDER } from '../../data/selectors'

interface Props {
  query: PublicationQuery
  counts: Record<PublicationGroup, number>
  years: number[]
  onChange: (patch: Partial<PublicationQuery>) => void
}

const SORT_LABELS: Array<{ key: SortKey; label: string }> = [
  { key: 'oldest', label: 'Oldest first' },
  { key: 'newest', label: 'Newest first' },
  { key: 'venue', label: 'Venue A–Z' },
  { key: 'cv', label: 'CV order' },
]

export default function FilterBar({ query, counts, years, onChange }: Props) {
  const toggleType = (group: PublicationGroup) => {
    const next = query.types.includes(group)
      ? query.types.filter((t) => t !== group)
      : [...query.types, group]
    onChange({ types: next })
  }

  return (
    <div className="filters">
      {query.topic ? (
        <div className="filters__topic">
          <span>
            Topic: <strong>{query.topic}</strong>
          </span>
          <button type="button" onClick={() => onChange({ topic: null })} aria-label="Clear topic">
            ×
          </button>
        </div>
      ) : null}

      <input
        className="filters__search"
        type="search"
        value={query.q}
        placeholder="Search title, author, or venue…"
        aria-label="Search publications"
        onChange={(e) => onChange({ q: e.target.value })}
      />

      <div className="filters__chips" role="group" aria-label="Filter by publication type">
        {PUBLICATION_GROUP_ORDER.map((group) => {
          const active = query.types.includes(group)
          const count = counts[group] ?? 0
          return (
            <button
              key={group}
              type="button"
              className={`chip${active ? ' is-active' : ''}`}
              aria-pressed={active}
              disabled={count === 0 && !active}
              onClick={() => toggleType(group)}
            >
              {PUBLICATION_GROUP_LABELS[group].short}
              <span className="chip__count">{count}</span>
            </button>
          )
        })}
      </div>

      <div className="filters__row">
        <label className="filters__field">
          <span className="filters__label">Year</span>
          <select
            value={query.yearFrom ?? ''}
            aria-label="Year from"
            onChange={(e) => {
              const v = e.target.value ? Number(e.target.value) : null
              // 起点晚于当前终点时清空终点，避免出现 2020–2015 这种倒置区间
              const to =
                v !== null && query.yearTo !== null && v > query.yearTo ? null : query.yearTo
              onChange({ yearFrom: v, yearTo: to })
            }}
          >
            <option value="">Any</option>
            {/* 起点不能晚于已选终点 */}
            {years
              .filter((y) => query.yearTo === null || y <= query.yearTo)
              .map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
          </select>
          <span className="filters__dash">–</span>
          <select
            value={query.yearTo ?? ''}
            aria-label="Year to"
            onChange={(e) => onChange({ yearTo: e.target.value ? Number(e.target.value) : null })}
          >
            <option value="">Any</option>
            {/* 终点不能早于已选起点：早于起点的年份直接从选项里消失 */}
            {years
              .filter((y) => query.yearFrom === null || y >= query.yearFrom)
              .map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
          </select>
        </label>

        <label className="filters__field">
          <span className="filters__label">Sort</span>
          <select value={query.sort} onChange={(e) => onChange({ sort: e.target.value as SortKey })}>
            {SORT_LABELS.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  )
}
