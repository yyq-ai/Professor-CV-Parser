import { createContext, useContext, type ReactNode } from 'react'
import { useCv, type CvState } from './useCv'

const CvContext = createContext<CvState | null>(null)

/**
 * 全站只加载一次 cv.json，所有页面共享同一份数据。
 * 放在 Provider 里而不是每个页面各调一次 useCv()，
 * 避免路由切换时重复请求 767 KB 的文件。
 */
export function CvProvider({ children }: { children: ReactNode }) {
  const state = useCv()
  return <CvContext.Provider value={state}>{children}</CvContext.Provider>
}

export function useCvData(): CvState {
  const state = useContext(CvContext)
  if (!state) throw new Error('useCvData() 必须在 <CvProvider> 内部使用')
  return state
}
