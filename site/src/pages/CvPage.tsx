import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'

export default function CvPage() {
  const pdfHref = `${import.meta.env.BASE_URL}files/cv.pdf`

  return (
    <PageShell title="Curriculum Vitae" lede="The original document this site is generated from">
      <DataBoundary>
        {(cv) => (
          <div className="cv-page">
            <p className="prose">
              Everything on this site is parsed from the PDF below. Where the original document
              lists something, this site shows it; where it does not, nothing is invented.
            </p>

            <p>
              <a className="button" href={pdfHref} target="_blank" rel="noopener noreferrer">
                Download PDF
              </a>
            </p>

            <dl className="cv-meta">
              <div>
                <dt>Source file</dt>
                <dd>
                  <code>{cv.source.pdf.file}</code>
                </dd>
              </div>
              <div>
                <dt>Pages</dt>
                <dd>{cv.source.pdf.pages}</dd>
              </div>
              <div>
                <dt>Parsed entries</dt>
                <dd>{cv.stats.items}</dd>
              </div>
              <div>
                <dt>SHA-256</dt>
                <dd>
                  <code>{cv.source.pdf.sha256.slice(0, 16)}…</code>
                </dd>
              </div>
            </dl>
          </div>
        )}
      </DataBoundary>
    </PageShell>
  )
}
