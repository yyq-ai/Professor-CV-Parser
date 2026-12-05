import DataBoundary from '../components/ui/DataBoundary'
import { getPublications, getWork, getEducation, getTags } from '../data/selectors'

/**
 * 首页（Phase 1：只做数据链路冒烟验证）。
 * 完整结构见 docs：Hero → Research Interests → Publications 卡片 →
 * Academic Experience → Contact。视觉在 Phase 2，内容区块在 Phase 3/4。
 */
export default function HomePage() {
  return (
    <main id="main">
      <DataBoundary>
        {(cv) => {
          const pubs = getPublications(cv)
          const work = getWork(cv)
          const education = getEducation(cv)
          const tags = getTags(cv)
          const primary = cv.profile.affiliations.find((a) => a.current) ?? cv.profile.affiliations[0]

          return (
            <div className="container">
              <section className="hero">
                <p className="hero__eyebrow">{cv.profile.title}</p>
                <h1 className="hero__name">{cv.profile.name.display}</h1>
                {primary ? (
                  <p className="hero__affiliation">
                    {[primary.unit, primary.name, primary.location].filter(Boolean).join(' · ')}
                  </p>
                ) : null}

                <ul className="hero__links">
                  {cv.profile.contact.emails.slice(0, 1).map((email) => (
                    <li key={email}>
                      <a href={`mailto:${email}`}>{email}</a>
                    </li>
                  ))}
                  {cv.profile.contact.orcid ? (
                    <li>
                      <a
                        href={`https://orcid.org/${cv.profile.contact.orcid}`}
                        rel="noopener noreferrer"
                        target="_blank"
                      >
                        ORCID
                      </a>
                    </li>
                  ) : null}
                  {cv.profile.contact.scholar ? (
                    <li>
                      <a href={cv.profile.contact.scholar} rel="noopener noreferrer" target="_blank">
                        Google Scholar
                      </a>
                    </li>
                  ) : null}
                </ul>
              </section>

              <section className="smoke">
                <h2 className="smoke__title">Data connected</h2>
                <dl className="smoke__grid">
                  <div>
                    <dt>Schema</dt>
                    <dd>{cv.schema_version}</dd>
                  </div>
                  <div>
                    <dt>Publications</dt>
                    <dd>{pubs.length}</dd>
                  </div>
                  <div>
                    <dt>Work / Education</dt>
                    <dd>
                      {work.length} / {education.length}
                    </dd>
                  </div>
                  <div>
                    <dt>Research tags</dt>
                    <dd>{tags.length}</dd>
                  </div>
                  <div>
                    <dt>Raw sections</dt>
                    <dd>{cv.raw_sections.length}</dd>
                  </div>
                  <div>
                    <dt>Total items</dt>
                    <dd>{cv.stats.items}</dd>
                  </div>
                </dl>
                <p className="dev-note">
                  Phase 1 skeleton — all numbers above are computed from <code>output/cv.json</code> at
                  runtime, none are hardcoded.
                </p>
              </section>
            </div>
          )
        }}
      </DataBoundary>
    </main>
  )
}
