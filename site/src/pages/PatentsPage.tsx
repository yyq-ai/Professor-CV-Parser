import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function PatentsPage() {
  return (
    <PageShell title="Patents">
      <DataBoundary>
        {(cv) => {
          const lines = parseRawSection(getRawSection(cv, 'patents'))
          return <p className="prose">{lines.length} patents, rendered from the original text in Phase 4.</p>
        }}
      </DataBoundary>
    </PageShell>
  )
}
