import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function TeachingPage() {
  return (
    <PageShell title="Teaching & Students" lede="Teaching · Students">
      <DataBoundary>
        {(cv) => {
          const teaching = parseRawSection(getRawSection(cv, 'teaching'))
          const students = parseRawSection(getRawSection(cv, 'students'))
          return (
            <p className="prose">
              Teaching: {teaching.length} entries · Students: {students.length} entries. Rendered from
              the original text in Phase 4.
            </p>
          )
        }}
      </DataBoundary>
    </PageShell>
  )
}
