import type { ReactNode } from 'react'
import { useCvData } from '../../data/CvProvider'
import { usePageMeta } from '../../hooks/usePageMeta'

interface Props {
  title: string
  lede?: string
  description?: string
  children: ReactNode
}

/** 所有内页的统一外壳：<main> + 标题区 + 内容，并同步标签标题与元信息。 */
export default function PageShell({ title, lede, description, children }: Props) {
  const state = useCvData()
  const name = state.status === 'ready' ? state.data.profile.name.display : 'Long Cheng'

  // 每页都有自己的描述；没传就用"栏目 + 姓名"拼一个，别让所有页共用同一句
  const desc = description ?? `${title} — ${name}. Academic homepage generated from the curriculum vitae.`

  usePageMeta(`${title} — ${name}`, desc)

  return (
    <main id="main" className="page container">
      <header className="page__header">
        <h1 className="page__title">{title}</h1>
        {lede ? <p className="page__lede">{lede}</p> : null}
      </header>
      {children}
    </main>
  )
}
