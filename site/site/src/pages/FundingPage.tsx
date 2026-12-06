import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import type { CvDocument } from '../data/types'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function FundingPage() {
  return (
    <PageShell title="Funding & Project">
      <DataBoundary>{(cv) => <Body cv={cv} />}</DataBoundary>
    </PageShell>
  )
}

function Body({ cv }: { cv: CvDocument }) {
  const lines = parseRawSection(getRawSection(cv, 'projects'))

  return (
    <div className="raw-page">
      <p className="raw-count">{lines.length} funded projects</p>
      {/* 38 条在 3 屏内，一次展示，不分页 */}
      <ol className="raw-list">
        {lines.map((line, i) => (
          <li className={`raw-item${line.level > 0 ? ' is-child' : ''}`} key={`${i}-${line.text.slice(0, 24)}`}>
            {line.text}
          </li>
        ))}
      </ol>
    </div>
  )
}
