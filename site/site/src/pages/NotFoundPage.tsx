import { Link } from 'react-router-dom'
import PageShell from '../components/layout/PageShell'

export default function NotFoundPage() {
  return (
    <PageShell title="Page not found">
      <p className="prose">
        This address does not exist. <Link to="/">Back to the home page</Link>.
      </p>
    </PageShell>
  )
}
