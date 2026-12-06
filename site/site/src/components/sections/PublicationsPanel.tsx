import { Link } from 'react-router-dom'
import type { CvDocument } from '../../data/types'
import { getPublications, publicationStats } from '../../data/selectors'

/**
 * Publications 汇总：总数从数据现算，分类计数同样现算。
 * 面板刻意用暖沙色而非深色，保持整页的淡色调。
 */
export default function PublicationsPanel({ cv }: { cv: CvDocument }) {
  const total = getPublications(cv).length
  const stats = publicationStats(cv)
  if (!total) return null

  return (
    <section className="section section--flush">
      <div className="container">
        <div className="section__head reveal">
          <h2 className="section__title">Publications</h2>
        </div>

        <div className="panel reveal">
          <div>
            <div className="panel__num">{total}</div>
            <div className="panel__unit">entries</div>
          </div>

          <div className="panel__stats">
            {stats.map((s) => (
              <div className="stat" key={s.group}>
                <span>{s.label}</span>
                <b>{s.count}</b>
              </div>
            ))}
          </div>

          <Link className="panel__link" to="/publications">
            Browse all publications <span aria-hidden="true">→</span>
          </Link>
        </div>
      </div>
    </section>
  )
}
