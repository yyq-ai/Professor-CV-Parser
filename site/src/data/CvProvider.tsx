import { createContext, useContext, type ReactNode } from 'react'
import { useCv, type CvState } from './useCv'
import type { CvSource } from './source'

const CvContext = createContext<CvState | null>(null)

/**
 * 全站只加载一次 cv.json，所有页面共享同一份数据。
 *
 * 数据源可通过 source 覆盖（测试时喂假数据用），
 * 默认由 source.ts 按构建配置决定：静态文件或后端接口。
 */
export function CvProvider({ children, source }: { children: ReactNode; source?: CvSource }) {
  const state = useCv(source)
  return <CvContext.Provider value={state}>{children}</CvContext.Provider>
}

export function useCvData(): CvState {
  const state = useContext(CvContext)
  if (!state) throw new Error('useCvData() 必须在 <CvProvider> 内部使用')
  return state
}
