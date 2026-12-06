import { Link } from 'react-router-dom'
import type { CvDocument } from '../../data/types'
import { getTags, tagMatchCount } from '../../data/selectors'

const ACCENTS = ['wine', 'sage', 'gold', 'wine', 'sage'] as const

/**
 * 5 个研究兴趣做成卡片：桌面 2 大 + 3 小，平板起统一等宽，手机单列。
 * 卡片上的条目数是关键词匹配结果（见 selectors.tagMatchCount），界面上如实标注。
 */
export default function ResearchCards({ cv }: { cv: CvDocument }) {
  const tags = getTags(cv)
  if (!tags.length) return null

  return (
    <section className="section">
      <div className="container">
        <div className="section__head reveal">
          <h2 className="section__title">Research Interests</h2>
          <span className="section__note">Select a topic to see related publications</span>
        </div>

        <div className="card-grid">
          {tags.map((tag, i) => {
            const accent = ACCENTS[i % ACCENTS.length]
            const count = tagMatchCount(cv, tag)
            const wide = i < 2

            return (
              <Link
                key={tag}
                to={`/publications?topic=${encodeURIComponent(tag)}`}
                className={`card reveal ${wide ? 'card--wide' : ''} card--${accent}`}
              >
                <div>
                  <div className="card__label">{tag}</div>
                </div>
                <div className="card__bottom">
                  <div className="card__meta">
                    <span>{count} entries</span>
                  </div>
                  <span className="card__hint">matched by keyword</span>
                </div>
                <span className="card__arrow" aria-hidden="true">
                  →
                </span>
              </Link>
            )
          })}
        </div>
      </div>
    </section>
  )
}
