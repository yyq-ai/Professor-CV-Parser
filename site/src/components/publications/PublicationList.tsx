import type { CvItem, PublicationData } from '../../data/types'
import type { SortKey } from '../../data/publications'
import PublicationItem from './PublicationItem'

interface Props {
  items: CvItem<PublicationData>[]
  sort: SortKey
}

/**
 * 列表。按年份排序时插入年份分组标题；按 CV 原序时不分组。
 */
export default function PublicationList({ items, sort }: Props) {
  const grouped = sort === 'oldest' || sort === 'newest'

  if (!grouped) {
    return (
      <ol className="pub-list">
        {items.map((item) => (
          <PublicationItem key={item.id} item={item} />
        ))}
      </ol>
    )
  }

  const groups: Array<{ year: number; items: CvItem<PublicationData>[] }> = []
  for (const item of items) {
    const last = groups[groups.length - 1]
    if (last && last.year === item.data.year) last.items.push(item)
    else groups.push({ year: item.data.year, items: [item] })
  }

  return (
    <div className="pub-groups">
      {groups.map((g) => (
        <section className="pub-year" key={g.year}>
          <h3 className="pub-year__title">{g.year}</h3>
          <ol className="pub-list">
            {g.items.map((item) => (
              <PublicationItem key={item.id} item={item} />
            ))}
          </ol>
        </section>
      ))}
    </div>
  )
}
