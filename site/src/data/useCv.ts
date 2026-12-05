import { useEffect, useState } from 'react'
import type { CvDocument } from './types'

/** 支持的最低 schema 版本（主版本号相同即视为兼容）。 */
const SUPPORTED_MAJOR = 1

export type CvState =
  | { status: 'loading' }
  | { status: 'ready'; data: CvDocument }
  | { status: 'error'; message: string }

/**
 * 读取站点数据。全站只请求一次（70 KB gzip），查询/筛选/排序都在浏览器里做。
 *
 * 数据文件由 `npm run sync:data` 从 ../../output/cv.json 复制到 public/data/。
 * 读取路径必须带上 Vite 的 base，否则 GitHub Pages 子路径下会 404。
 */
export function useCv(): CvState {
  const [state, setState] = useState<CvState>({ status: 'loading' })

  useEffect(() => {
    let cancelled = false
    const url = `${import.meta.env.BASE_URL}data/cv.json`

    fetch(url)
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status} — 找不到 ${url}`)
        return (await res.json()) as CvDocument
      })
      .then((data) => {
        if (cancelled) return
        const major = Number.parseInt(String(data.schema_version).split('.')[0] ?? '0', 10)
        if (major !== SUPPORTED_MAJOR) {
          throw new Error(
            `cv.json 的 schema 版本是 ${data.schema_version}，本站只支持 ${SUPPORTED_MAJOR}.x。` +
              `解析器升级后请同步更新 src/data/types.ts。`,
          )
        }
        document.title = `${data.profile.name.display} — Curriculum Vitae`
        setState({ status: 'ready', data })
      })
      .catch((err: unknown) => {
        if (cancelled) return
        const message = err instanceof Error ? err.message : String(err)
        setState({ status: 'error', message })
      })

    return () => {
      cancelled = true
    }
  }, [])

  return state
}
