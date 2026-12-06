import type { CvItem, PublicationData, PublicationGroup } from './types'
import { tagKeywords } from './selectors'

export type SortKey = 'oldest' | 'newest' | 'venue' | 'cv'

export interface PublicationQuery {
  /** 关键词，多个词之间是 AND */
  q: string
  /** 选中的类型；空数组 = 全部 */
  types: PublicationGroup[]
  yearFrom: number | null
  yearTo: number | null
  sort: SortKey
  /** 1-based */
  page: number
  /** 首页卡片带过来的研究方向 */
  topic: string | null
}

export const PAGE_SIZE = 50

export const DEFAULT_QUERY: PublicationQuery = {
  q: '',
  types: [],
  yearFrom: null,
  yearTo: null,
  sort: 'oldest',
  page: 1,
  topic: null,
}

const VALID_SORTS: SortKey[] = ['oldest', 'newest', 'venue', 'cv']
const VALID_TYPES: PublicationGroup[] = [
  'journal',
  'conference',
  'chinese_journal',
  'editorial',
  'edited_book',
  'book_chapter',
]

const normalize = (s: string) => s.toLowerCase().replace(/[–—]/g, '-')

/** URLSearchParams → 查询对象（非法值一律忽略，不抛错） */
export function parseQuery(params: URLSearchParams): PublicationQuery {
  const q = params.get('q') ?? ''
  const typeRaw = params.get('type') ?? ''
  const types = typeRaw
    .split(',')
    .map((t) => t.trim())
    .filter((t): t is PublicationGroup => VALID_TYPES.includes(t as PublicationGroup))

  const num = (v: string | null): number | null => {
    if (!v) return null
    const n = Number.parseInt(v, 10)
    return Number.isFinite(n) ? n : null
  }

  const sortRaw = params.get('sort') as SortKey | null
  const page = Math.max(1, num(params.get('page')) ?? 1)

  // 手改 URL 可能出现 起 > 止，交换成一个合法区间，而不是筛出空结果
  let yearFrom = num(params.get('from'))
  let yearTo = num(params.get('to'))
  if (yearFrom !== null && yearTo !== null && yearFrom > yearTo) {
    ;[yearFrom, yearTo] = [yearTo, yearFrom]
  }

  return {
    q,
    types,
    yearFrom,
    yearTo,
    sort: sortRaw && VALID_SORTS.includes(sortRaw) ? sortRaw : DEFAULT_QUERY.sort,
    page,
    topic: params.get('topic') || null,
  }
}

/** 查询对象 → URLSearchParams（默认值不写进 URL，保持链接干净） */
export function toParams(query: PublicationQuery): URLSearchParams {
  const p = new URLSearchParams()
  if (query.q) p.set('q', query.q)
  if (query.types.length) p.set('type', query.types.join(','))
  if (query.yearFrom !== null) p.set('from', String(query.yearFrom))
  if (query.yearTo !== null) p.set('to', String(query.yearTo))
  if (query.sort !== DEFAULT_QUERY.sort) p.set('sort', query.sort)
  if (query.page > 1) p.set('page', String(query.page))
  if (query.topic) p.set('topic', query.topic)
  return p
}

function searchableText(item: CvItem<PublicationData>): string {
  const d = item.data
  const authors = d.authors.map((a) => a.name).join(' ')
  return normalize(`${d.title} ${authors} ${d.venue?.name ?? ''}`)
}

/** 只做「搜索 + 类型 + 年份 + 研究方向」过滤，不含分页 */
export function filterPublications(
  items: CvItem<PublicationData>[],
  query: PublicationQuery,
): CvItem<PublicationData>[] {
  const terms = normalize(query.q).split(/\s+/).filter(Boolean)
  const topicKeywords = query.topic ? tagKeywords(query.topic) : []

  return items.filter((item) => {
    const d = item.data
    const year = d.year

    if (query.types.length && !query.types.includes(item.group ?? d.venue?.type)) return false
    if (query.yearFrom !== null && year < query.yearFrom) return false
    if (query.yearTo !== null && year > query.yearTo) return false

    if (topicKeywords.length) {
      const title = normalize(d.title)
      if (!topicKeywords.some((k) => title.includes(k))) return false
    }

    if (terms.length) {
      const haystack = searchableText(item)
      if (!terms.every((t) => haystack.includes(t))) return false
    }

    return true
  })
}

export function sortPublications(
  items: CvItem<PublicationData>[],
  sort: SortKey,
): CvItem<PublicationData>[] {
  const out = [...items]
  switch (sort) {
    case 'newest':
      return out.sort((a, b) => b.data.year - a.data.year || a.order - b.order)
    case 'oldest':
      return out.sort((a, b) => a.data.year - b.data.year || a.order - b.order)
    case 'venue':
      return out.sort(
        (a, b) =>
          (a.data.venue?.name ?? '').localeCompare(b.data.venue?.name ?? '') ||
          a.data.year - b.data.year,
      )
    case 'cv':
    default:
      return out.sort((a, b) => a.order - b.order)
  }
}

export interface PageSlice {
  items: CvItem<PublicationData>[]
  page: number
  pageCount: number
  total: number
  /** 1-based，含首尾 */
  range: [number, number] | null
}

export function paginate(
  items: CvItem<PublicationData>[],
  page: number,
  size = PAGE_SIZE,
): PageSlice {
  const total = items.length
  const pageCount = Math.max(1, Math.ceil(total / size))
  const safePage = Math.min(Math.max(1, page), pageCount)
  const start = (safePage - 1) * size
  const slice = items.slice(start, start + size)

  return {
    items: slice,
    page: safePage,
    pageCount,
    total,
    range: total ? [start + 1, start + slice.length] : null,
  }
}

/**
 * 每种类型在当前「其他筛选条件」下还剩多少条 —— 用于 chip 上的计数。
 * 计算时只看搜索词 / 年份 / 方向，不看类型本身，否则一选类型其他计数就归零。
 */
export function facetCounts(
  items: CvItem<PublicationData>[],
  query: PublicationQuery,
): Record<PublicationGroup, number> {
  const withoutTypes = filterPublications(items, { ...query, types: [] })
  const counts = Object.fromEntries(VALID_TYPES.map((t) => [t, 0])) as Record<PublicationGroup, number>
  for (const item of withoutTypes) {
    const g = item.group ?? item.data.venue?.type
    if (g && g in counts) counts[g] += 1
  }
  return counts
}

export function availableYears(items: CvItem<PublicationData>[]): number[] {
  return Array.from(new Set(items.map((i) => i.data.year))).sort((a, b) => a - b)
}
