import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'

export default function CvPage() {
  const pdfHref = `${import.meta.env.BASE_URL}files/cv.pdf`

  return (
    <PageShell title="Curriculum Vitae" lede="The original document this site is generated from">
      <DataBoundary>
        {(cv) => (
          <div>
            <p className="prose">
              Source: <code>{cv.source.pdf.file}</code> · {cv.source.pdf.pages} pages · sha256{' '}
              <code>{cv.source.pdf.sha256.slice(0, 12)}…</code>
            </p>
            <p>
              <a className="button" href={pdfHref} target="_blank" rel="noopener noreferrer">
                Download PDF
              </a>
            </p>
          </div>
        )}
      </DataBoundary>
    </PageShell>
  )
}
