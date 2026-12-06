import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { useCvData } from '../../data/CvProvider'

interface Props {
  title: string
  lede?: string
  children: ReactNode
}

/** 所有内页的统一外壳：<main> + 标题区 + 内容，并同步浏览器标签标题。 */
export default function PageShell({ title, lede, children }: Props) {
  const state = useCvData()
  const name = state.status === 'ready' ? state.data.profile.name.display : 'Long Cheng'

  useEffect(() => {
    document.title = `${title} — ${name}`
  }, [title, name])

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
