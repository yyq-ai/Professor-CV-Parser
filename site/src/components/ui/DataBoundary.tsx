import type { ReactNode } from 'react'
import { useCvData } from '../../data/CvProvider'
import type { CvDocument } from '../../data/types'

/**
 * 数据加载边界：统一处理 loading / error / ready 三态。
 * 数据没加载成功时页面显示明确的错误原因，不会白屏。
 */
export default function DataBoundary({ children }: { children: (cv: CvDocument) => ReactNode }) {
  const state = useCvData()

  if (state.status === 'loading') {
    return (
      <p className="state" role="status">
        Loading CV data…
      </p>
    )
  }

  if (state.status === 'error') {
    return (
      <div className="state state--error" role="alert">
        <strong>Could not load cv.json</strong>
        <p>{state.message}</p>
        <p className="state__hint">
          Data source: <code>{state.sourceId}</code>. Run <code>npm run sync:data</code> to copy{' '}
          <code>output/cv.json</code> into <code>public/data/</code>, then reload.
        </p>
      </div>
    )
  }

  return <>{children(state.data)}</>
}
