import { useEffect, useState } from 'react'
import type { CvDocument } from './types'
import { resolveSource, type CvSource } from './source'

/** 支持的最低 schema 版本（主版本号相同即视为兼容）。 */
const SUPPORTED_MAJOR = 1

export type CvState =
  | { status: 'loading' }
  | { status: 'ready'; data: CvDocument }
  | { status: 'error'; message: string; sourceId: string }

/**
 * 读取站点数据。全站只请求一次（70 KB gzip），查询/筛选/排序都在浏览器里做。
 *
 * 数据源由 source.ts 决定：默认读静态文件，设置 VITE_API_URL 后改读接口。
 * 这个 hook 只关心"拿到一份 CvDocument"，不关心它从哪来。
 */
export function useCv(source: CvSource = resolveSource()): CvState {
  const [state, setState] = useState<CvState>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()

    source
      .load(controller.signal)
      .then((data) => {
        const major = Number.parseInt(String(data.schema_version).split('.')[0] ?? '0', 10)
        if (major !== SUPPORTED_MAJOR) {
          throw new Error(
            `cv.json 的 schema 版本是 ${data.schema_version}，本站只支持 ${SUPPORTED_MAJOR}.x。` +
              `数据源升级后请同步更新 src/data/types.ts。`,
          )
        }
        setState({ status: 'ready', data })
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return
        const message = err instanceof Error ? err.message : String(err)
        setState({ status: 'error', message, sourceId: source.id })
      })

    return () => controller.abort()
  }, [source])

  return state
}
