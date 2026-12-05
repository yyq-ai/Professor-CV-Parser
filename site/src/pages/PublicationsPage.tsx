import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import { getPublications, publicationStats } from '../data/selectors'

export default function PublicationsPage() {
  return (
    <PageShell title="Publications" lede="Publications">
      <DataBoundary>
        {(cv) => {
          const pubs = getPublications(cv)
          const stats = publicationStats(cv)
          return (
            <div>
              <p className="prose">
                {pubs.length} entries, grouped by the six subsections of the original CV.
              </p>
              <dl className="smoke__grid">
                {stats.map((s) => (
                  <div key={s.group}>
                    <dt>{s.label}</dt>
                    <dd>{s.count}</dd>
                  </div>
                ))}
              </dl>
              <p className="dev-note">
                Search, filters, sorting and paging arrive in Phase 3. Counts are computed from
                cv.json, not hardcoded.
              </p>
            </div>
          )
        }}
      </DataBoundary>
    </PageShell>
  )
}
