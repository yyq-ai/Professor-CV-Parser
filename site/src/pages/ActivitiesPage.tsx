import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function ActivitiesPage() {
  return (
    <PageShell title="Professional Activities">
      <DataBoundary>
        {(cv) => {
          const lines = parseRawSection(getRawSection(cv, 'professional_activities'))
          return <p className="prose">{lines.length} entries, rendered from the original text in Phase 4.</p>
        }}
      </DataBoundary>
    </PageShell>
  )
}
