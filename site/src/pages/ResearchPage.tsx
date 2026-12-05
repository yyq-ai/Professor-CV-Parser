import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import { getTags } from '../data/selectors'

export default function ResearchPage() {
  return (
    <PageShell title="Research Interests" lede="Research Interests">
      <DataBoundary>
        {(cv) => {
          const tags = getTags(cv)
          return (
            <ul className="tag-list">
              {tags.map((tag) => (
                <li key={tag} className="tag">
                  {tag}
                </li>
              ))}
            </ul>
          )
        }}
      </DataBoundary>
    </PageShell>
  )
}
