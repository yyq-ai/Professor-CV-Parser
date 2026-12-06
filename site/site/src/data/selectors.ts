import type {
  Collection,
  CvDocument,
  CvItem,
  EducationData,
  PublicationData,
  PublicationGroup,
  RawSection,
  TagData,
  WorkData,
} from './types'

/** 按 key 取结构化栏目。找不到返回 undefined，调用方自己决定怎么降级。 */
export function findCollection(cv: CvDocument, key: string): Collection | undefined {
  // collections 是数组，不是对象 —— 这里刻意不提供 cv.collections[key]
  return cv.collections.find((c) => c.key === key)
}

export function getPublications(cv: CvDocument): CvItem<PublicationData>[] {
  return (findCollection(cv, 'publications')?.items ?? []) as CvItem<PublicationData>[]
}

export function getWork(cv: CvDocument): CvItem<WorkData>[] {
  return (findCollection(cv, 'work')?.items ?? []) as CvItem<WorkData>[]
}

export function getEducation(cv: CvDocument): CvItem<EducationData>[] {
  return (findCollection(cv, 'education')?.items ?? []) as CvItem<EducationData>[]
}

export function getTags(cv: CvDocument): string[] {
  const items = (findCollection(cv, 'research_interests')?.items ?? []) as CvItem<TagData>[]
  return items.map((i) => i.data.label).filter(Boolean)
}

/** 未结构化栏目：按 key 取原文块。 */
export function getRawSection(cv: CvDocument, key: string): RawSection | undefined {
  return cv.raw_sections.find((s) => s.key === key)
}

/* ── 研究兴趣 ↔ 论文的模糊关联 ───────────────────────────── */

const STOP_WORDS = new Set([
  'of', 'and', 'the', 'for', 'with', 'based', 'using', 'in', 'on', 'a', 'an', 'to',
])

/**
 * 每个研究兴趣额外补充的同义词（人工挑选，仅用于计数匹配）。
 * 缺席的标签会自动用标签自身的词，不会报错。
 */
const TAG_EXTRA_KEYWORDS: Record<string, string[]> = {
  'rehabilitation robot': ['exoskeleton'],
  'human-robot interaction': ['physical human'],
  'tactile perception': ['haptic', 'touch'],
  'intelligent control': ['adaptive control'],
  'neural networks': ['spiking'],
}

export function tagKeywords(label: string): string[] {
  const base = label
    .toLowerCase()
    .split(/[^a-z-]+/)
    .filter((w) => w.length > 2 && !STOP_WORDS.has(w))
  const extra = TAG_EXTRA_KEYWORDS[label.toLowerCase()] ?? []
  return Array.from(new Set([...base, ...extra]))
}

/**
 * 标签命中的论文条数 —— **按标题关键词匹配，不是人工标注**。
 * 卡片上会写明 "matched by keyword"，不假装这是精确分类。
 */
export function tagMatchCount(cv: CvDocument, label: string): number {
  const keywords = tagKeywords(label)
  if (!keywords.length) return 0
  const normalize = (s: string) => s.toLowerCase().replace(/[–—]/g, '-')
  return getPublications(cv).filter((p) => {
    const title = normalize(p.data.title ?? '')
    return keywords.some((k) => title.includes(k))
  }).length
}

/* ── publications 统计 ───────────────────────────────────── */

/**
 * 分组顺序 = CV 原文子节顺序（Publications 一节的 6 个子标题）。
 * 这些是**界面标签**，不是数据；"每组多少条"一律从 cv.json 现算。
 */
export const PUBLICATION_GROUP_ORDER: PublicationGroup[] = [
  'edited_book',
  'book_chapter',
  'editorial',
  'journal',
  'conference',
  'chinese_journal',
]

export const PUBLICATION_GROUP_LABELS: Record<PublicationGroup, { short: string; full: string }> = {
  edited_book: { short: 'Edited Book', full: 'Edited Book' },
  book_chapter: { short: 'Book Chapter', full: 'Book Chapter' },
  editorial: { short: 'Editorial', full: 'Editorial' },
  journal: { short: 'Journal', full: 'Referred Journal Papers' },
  conference: { short: 'Conference', full: 'Referred International Conference Papers' },
  chinese_journal: { short: 'Chinese Journal', full: 'Referred Papers in Chinese Journals' },
}

export interface GroupCount {
  group: PublicationGroup
  label: string
  full: string
  count: number
}

/**
 * 从数据现算每类条数。不硬编码任何数字 ——
 * 解析器修好一条、增删一条，卡片自动跟着变。
 * 计数为 0 的分组不返回（避免出现 "0" 这种噪音）。
 */
export function publicationStats(cv: CvDocument): GroupCount[] {
  const counts = new Map<PublicationGroup, number>()
  for (const item of getPublications(cv)) {
    const g = item.group ?? item.data.venue?.type
    if (!g) continue
    counts.set(g, (counts.get(g) ?? 0) + 1)
  }

  return PUBLICATION_GROUP_ORDER.filter((g) => (counts.get(g) ?? 0) > 0).map((g) => ({
    group: g,
    label: PUBLICATION_GROUP_LABELS[g].short,
    full: PUBLICATION_GROUP_LABELS[g].full,
    count: counts.get(g) ?? 0,
  }))
}
