import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function FundingPage() {
  return (
    <PageShell title="Funding & Project">
      <DataBoundary>
        {(cv) => {
          const lines = parseRawSection(getRawSection(cv, 'projects'))
          return (
            <p className="prose">
              {lines.length} funded projects, rendered from the original text in Phase 4.
            </p>
          )
        }}
      </DataBoundary>
    </PageShell>
  )
}
