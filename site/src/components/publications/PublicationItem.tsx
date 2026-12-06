import type { CvItem, PublicationData } from '../../data/types'

/**
 * 一条论文。
 * 外链策略：有 DOI 走 doi.org；没有（320 条里只有 11 条有）走 Google Scholar 按标题检索。
 */
export default function PublicationItem({ item }: { item: CvItem<PublicationData> }) {
  const d = item.data
  const doi = d.doi?.trim()
  const href = doi
    ? `https://doi.org/${doi}`
    : `https://scholar.google.com/scholar?q=${encodeURIComponent(`"${d.title}"`)}`

  const venue = d.venue?.name ?? ''
  const locator = [
    d.volume ? `vol. ${d.volume}` : '',
    d.issue ? `no. ${d.issue}` : '',
    d.pages ? `pp. ${d.pages}` : '',
    d.article_no ? `art. ${d.article_no}` : '',
  ].filter(Boolean)

  const note = d.note?.trim() ?? ''
  const isAward = /award|best paper/i.test(note)
  const isStatus = /in press|accepted|to appear/i.test(note)
  const asBadge = note.length > 0 && note.length <= 40
  const asFootnote = note.length > 40

  return (
    <li className="pub">
      <div className="pub__authors">
        {d.authors.map((a, i) => (
          <span key={`${a.name}-${i}`}>
            <span className={a.is_self ? 'pub__author is-self' : 'pub__author'}>{a.name}</span>
            {i < d.authors.length - 1 ? ', ' : ''}
          </span>
        ))}
      </div>

      <a className="pub__title" href={href} target="_blank" rel="noopener noreferrer">
        {d.title}
      </a>

      <div className="pub__venue">
        {venue ? <em>{venue}</em> : null}
        {locator.length ? <span className="pub__locator">, {locator.join(', ')}</span> : null}
        <span className="pub__year">, {d.year}</span>

        {asBadge ? (
          <span className={`badge ${isAward ? 'badge--gold' : isStatus ? 'badge--status' : 'badge--plain'}`}>
            {note}
          </span>
        ) : null}
      </div>

      {asFootnote ? <p className="pub__footnote">{note}</p> : null}
    </li>
  )
}
