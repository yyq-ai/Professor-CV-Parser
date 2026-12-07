/**
 * cv.json 的类型定义。
 *
 * 每一条都对照 `output/cv.json`（schema 1.1.0）的真实输出手写，不是猜的。
 * 上游解析器改了字段，这里不同步就会在 `npm run typecheck` 时报错——这是故意的。
 *
 * ⚠️ 两个最容易写错的地方：
 *   1. `collections` 是**数组**，不是 `{ key: [...] }` 对象。
 *      取 publications 必须 `collections.find(c => c.key === 'publications')`。
 *   2. 未结构化的栏目不在 `collections` 里，而在 `raw_sections` 里，
 *      内容是逐块的原文（`blocks[].raw_text`），没有字段可读。
 */

export interface CvDocument {
  schema_version: string
  generated_at: string
  source: CvSource
  profile: Profile
  collections: Collection[]
  raw_sections: RawSection[]
  stats: CvStats
}

export interface CvSource {
  pdf: { file: string; sha256: string; pages: number }
  pipeline: Record<string, string>
}

/* ── profile ─────────────────────────────────────────────── */

export interface Profile {
  id: string
  name: PersonName
  title: string | null
  affiliations: Affiliation[]
  contact: Contact
  /** PDF 页脚里的元信息，目前只有 CV 的更新日期 */
  meta?: {
    last_updated?: { raw: string; iso: string | null } | null
  }
}

export interface PersonName {
  display: string
  prefix: string | null
  given: string | null
  family: string | null
}

export interface Affiliation {
  name: string
  role: string | null
  unit: string | null
  location: string | null
  current: boolean
  record_id: string | null
  confidence: number | null
}

export interface Contact {
  emails: string[]
  phones: string[]
  fax: string | null
  address: PostalAddress | null
  orcid: string | null
  homepages: string[]
  scholar: string | null
}

export interface PostalAddress {
  raw: string
  room: string | null
  building: string | null
  street: string | null
  district: string | null
  city: string | null
  country: string | null
  postcode: string | null
}

/* ── collections（结构化栏目）─────────────────────────────── */

export type CollectionType = 'timeline' | 'tags' | 'bibliography'

export interface Collection {
  key: string
  title: string
  type: CollectionType | string
  order: number
  source_section_id: string | null
  pages: number[] | null
  item_count: number
  items: CvItem[]
}

export type ReviewStatus = 'ok' | 'partial' | 'inferred'

export interface Review {
  status: ReviewStatus
  reasons: string[]
  /** 仅在 status=inferred 时出现，说明推断依据 */
  evidence?: string
}

export interface SourceRef {
  page: number
  block: number
  lines: number[]
}

export interface ItemSource {
  pages: number[]
  /** 每条都能指回 PDF 的 页/块/行，用于「查看原文」 */
  refs: SourceRef[]
  raw_text: string
}

export interface CvItem<D = unknown> {
  id: string
  /**
   * 跨版本稳定的主键（如 `pub:0042`）。
   * id 由标题派生，标题一改就变；uid 由登记簿分配，永远不变。
   * 后台的修改、将来的深链都应该挂在 uid 上。
   */
  uid?: string
  order: number
  review: Review
  source: ItemSource
  data: D
  /** 只有 publications 有条目级分组 */
  group?: PublicationGroup
}

/* ── work / education / tags ─────────────────────────────── */

export type DatesStatus = 'range' | 'open_ended' | 'single_date'

export interface DatePoint {
  raw: string
  year: number | null
  month: number | null
}

export interface WorkData {
  position: string | null
  organization: string | null
  department: string | null
  location: string | null
  start: DatePoint | null
  end: DatePoint | null
  current: boolean
  dates_status: DatesStatus | string
  dates_raw: string | null
  description: string[]
  confidence: number | null
}

export type DegreeLevel = 'phd' | 'master' | 'bachelor'

export interface EducationData {
  degree: string | null
  degree_level: DegreeLevel | string | null
  major: string | null
  institution: string | null
  department: string | null
  location: string | null
  start: DatePoint | null
  end: DatePoint | null
  current: boolean
  dates_status: DatesStatus | string
  dates_raw: string | null
  advisors: string[]
  honors: string[]
  confidence: number | null
}

export interface TagData {
  label: string
}

/* ── publications ────────────────────────────────────────── */

export type PublicationGroup =
  | 'journal'
  | 'conference'
  | 'chinese_journal'
  | 'editorial'
  | 'edited_book'
  | 'book_chapter'

export interface Author {
  name: string
  is_self: boolean
  bold?: boolean
}

export interface Venue {
  name: string
  /** 与条目的 group 完全一致（实测 320 条逐一相同） */
  type: PublicationGroup
}

export interface PublicationData {
  authors: Author[]
  title: string
  title_source: string
  venue: Venue
  volume: string | null
  issue: string | null
  pages: string | null
  article_no: string | null
  year: number
  doi: string | null
  note: string | null
  /** CV 里该子节内的编号（每节从 1 重新开始） */
  number_in_source: number
}

/* ── raw_sections（未结构化栏目，原文）───────────────────── */

export interface RawSection {
  key: string
  title: string
  type: 'list' | 'text'
  order: number
  source_section_id: string | null
  pages: number[]
  block_count: number
  blocks: RawBlock[]
}

export interface RawBlock {
  id: string
  order: number
  page: number
  block: number
  lines: number[]
  raw_text: string
}

/* ── stats ───────────────────────────────────────────────── */

export interface CvStats {
  collections: number
  items: number
  by_collection: Record<string, number>
  raw_sections: number
  raw_blocks: number
  review: {
    ok: number
    partial: number
    inferred: number
  }
}
