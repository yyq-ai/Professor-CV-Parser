import type { CvDocument } from './types'

/**
 * 数据源接口。
 *
 * 站点的所有页面都只通过 CvProvider 拿数据，而 CvProvider 只依赖这个接口，
 * 所以"数据从哪来"是可以整体替换的：
 *
 *   现在：staticJsonSource —— 读构建时同步的 /data/cv.json
 *   将来：apiSource(url)   —— 读后台接口，返回同一份 CvDocument
 *
 * 切换方式：构建时设置 VITE_API_URL，例如
 *   VITE_API_URL=https://api.example.com npm run build
 * 不设置就走静态文件，行为和现在完全一致。
 */
export interface CvSource {
  /** 用于在报错信息里指明数据来自哪里 */
  id: string
  load(signal?: AbortSignal): Promise<CvDocument>
}

/** 构建时由 sync-data.mjs 把 output/cv.json 复制到 public/data/ */
export const staticJsonSource: CvSource = {
  id: 'static-json',
  async load(signal) {
    const url = `${import.meta.env.BASE_URL}data/cv.json`
    const res = await fetch(url, { signal })
    if (!res.ok) throw new Error(`HTTP ${res.status} — 找不到 ${url}`)
    return (await res.json()) as CvDocument
  },
}

/**
 * 预留的接口数据源。
 *
 * 约定：接口返回 **与 cv.json 结构完全一致** 的文档（同样的 schema_version）。
 * 这样后端换成数据库、CMS 之后，前端不需要改任何字段名。
 *
 * 校验仍然由 useCv 统一做（schema_version 主版本必须为 1）。
 */
export function apiSource(baseUrl: string): CvSource {
  const base = baseUrl.replace(/\/+$/, '')
  return {
    id: `api:${base}`,
    async load(signal) {
      const url = `${base}/cv.json`
      const res = await fetch(url, { signal, headers: { accept: 'application/json' } })
      if (!res.ok) throw new Error(`HTTP ${res.status} — ${url}`)
      return (await res.json()) as CvDocument
    },
  }
}

/**
 * 按构建时配置选择数据源：有 VITE_API_URL 用接口，否则用静态文件。
 *
 * 结果缓存成单例：useCv 的 effect 依赖 source 的引用，
 * 每次渲染都新建对象会导致无限重新加载。
 */
let resolved: CvSource | null = null

export function resolveSource(): CvSource {
  if (!resolved) {
    const apiUrl = import.meta.env.VITE_API_URL as string | undefined
    resolved = apiUrl ? apiSource(apiUrl) : staticJsonSource
  }
  return resolved
}
