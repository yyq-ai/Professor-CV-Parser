import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import PatentCard from '../components/raw/PatentCard'
import type { CvDocument } from '../data/types'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function PatentsPage() {
  return (
    <PageShell title="Patents">
      <DataBoundary>{(cv) => <Body cv={cv} />}</DataBoundary>
    </PageShell>
  )
}

function Body({ cv }: { cv: CvDocument }) {
  const lines = parseRawSection(getRawSection(cv, 'patents'))

  return (
    <div className="raw-page">
      <p className="raw-count">{lines.length} patents</p>
      <div className="patent-grid">
        {lines.map((line) => (
          <PatentCard key={line.text.slice(0, 40)} text={line.text} />
        ))}
      </div>
    </div>
  )
}
