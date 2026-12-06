import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import FilterBar from '../components/publications/FilterBar'
import PublicationList from '../components/publications/PublicationList'
import Pagination from '../components/publications/Pagination'
import type { CvDocument } from '../data/types'
import { getPublications } from '../data/selectors'
import {
  availableYears,
  facetCounts,
  filterPublications,
  paginate,
  parseQuery,
  sortPublications,
  toParams,
  type PublicationQuery,
} from '../data/publications'

export default function PublicationsPage() {
  return (
    <PageShell title="Publications">
      <DataBoundary>{(cv) => <PublicationsBody cv={cv} />}</DataBoundary>
    </PageShell>
  )
}

function PublicationsBody({ cv }: { cv: CvDocument }) {
  const [params, setParams] = useSearchParams()

  // URL 是唯一状态源：刷新、分享、前进后退、首页 topic 跳转都靠它
  const query = useMemo(() => parseQuery(params), [params])

  /** 改筛选条件时自动回到第 1 页（除非改的就是页码） */
  const update = useCallback(
    (patch: Partial<PublicationQuery>) => {
      const next: PublicationQuery = { ...query, ...patch }
      if (!('page' in patch)) next.page = 1
      setParams(toParams(next), { replace: true })
    },
    [query, setParams],
  )

  const goToPage = useCallback(
    (page: number) => {
      update({ page })
      requestAnimationFrame(() => {
        document.getElementById('pub-list-top')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      })
    },
    [update],
  )

  const all = getPublications(cv)
  const counts = useMemo(() => facetCounts(all, query), [all, query])
  const years = useMemo(() => availableYears(all), [all])
  const filtered = useMemo(() => filterPublications(all, query), [all, query])
  const sorted = useMemo(() => sortPublications(filtered, query.sort), [filtered, query.sort])
  const slice = useMemo(() => paginate(sorted, query.page), [sorted, query.page])

  const span = years.length ? `${years[0]}–${years[years.length - 1]}` : ''

  return (
    <div>
      <p className="results-line">
        <strong>{all.length}</strong> entries{span ? ` · ${span}` : ''}
      </p>

      <FilterBar query={query} counts={counts} years={years} onChange={update} />

      <div id="pub-list-top" className="results-count" aria-live="polite">
        {slice.range
          ? `Showing ${slice.range[0]}–${slice.range[1]} of ${slice.total}`
          : 'No matching entries'}
      </div>

      {slice.total === 0 ? (
        <div className="empty">
          <p>No publications match these filters.</p>
          <button
            type="button"
            className="button"
            onClick={() =>
              update({ q: '', types: [], yearFrom: null, yearTo: null, topic: null, page: 1 })
            }
          >
            Clear all filters
          </button>
        </div>
      ) : (
        <>
          <PublicationList items={slice.items} sort={query.sort} />
          <Pagination page={slice.page} pageCount={slice.pageCount} onChange={goToPage} />
        </>
      )}
    </div>
  )
}
