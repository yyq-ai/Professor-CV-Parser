import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import PagedRawList from '../components/raw/PagedRawList'
import type { CvDocument } from '../data/types'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function ActivitiesPage() {
  return (
    <PageShell title="Professional Activities">
      <DataBoundary>{(cv) => <Body cv={cv} />}</DataBoundary>
    </PageShell>
  )
}

function Body({ cv }: { cv: CvDocument }) {
  const lines = parseRawSection(getRawSection(cv, 'professional_activities'))

  return (
    <div className="raw-page">
      <p className="raw-count">{lines.length} entries</p>
      <PagedRawList lines={lines} pageSize={30} />
    </div>
  )
}
