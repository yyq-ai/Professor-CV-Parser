import type { CvDocument } from '../../data/types'
import { joinParts } from '../../lib/format'

export default function Hero({ cv }: { cv: CvDocument }) {
  const p = cv.profile
  const primary = p.affiliations.find((a) => a.current) ?? p.affiliations[0]
  const email = p.contact.emails[0]

  return (
    <section className="hero">
      <div className="container">
        {p.title ? <p className="hero__eyebrow reveal">{p.title}</p> : null}

        <h1 className="hero__name reveal d1">{p.name.display}</h1>

        {primary ? (
          <p className="hero__affil reveal d2">
            {joinParts([primary.unit, primary.name, primary.location])}
          </p>
        ) : null}

        <div className="hero__rule reveal d3" />

        <ul className="hero__links reveal d4">
          {email ? (
            <li>
              <a href={`mailto:${email}`}>{email}</a>
            </li>
          ) : null}
          {p.contact.orcid ? (
            <>
              <li aria-hidden="true" className="sep">
                /
              </li>
              <li>
                <a
                  href={`https://orcid.org/${p.contact.orcid}`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  ORCID
                </a>
              </li>
            </>
          ) : null}
          {p.contact.scholar ? (
            <>
              <li aria-hidden="true" className="sep">
                /
              </li>
              <li>
                <a href={p.contact.scholar} target="_blank" rel="noopener noreferrer">
                  Google Scholar
                </a>
              </li>
            </>
          ) : null}
        </ul>
      </div>
    </section>
  )
}
