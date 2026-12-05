import type { ReactNode } from 'react'

interface Props {
  title: string
  lede?: string
  children: ReactNode
}

/** 所有内页的统一外壳：<main> + 标题区 + 内容。 */
export default function PageShell({ title, lede, children }: Props) {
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
