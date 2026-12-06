import { useCvData } from '../../data/CvProvider'

export default function Footer() {
  const state = useCvData()
  const year = new Date().getFullYear()
  const name = state.status === 'ready' ? state.data.profile.name.display : 'Long Cheng'

  // 优先用 PDF 页脚里的 "Last update"（真正的 CV 更新日期）；
  // 老数据没有这个字段时，退回显示数据快照日期，不假装是同一件事。
  const lastUpdated =
    state.status === 'ready' ? (state.data.profile.meta?.last_updated?.raw ?? null) : null
  const snapshot = state.status === 'ready' ? state.data.generated_at.slice(0, 10) : null

  return (
    <footer className="site-footer">
      <div className="container site-footer__inner">
        <span>
          © {year} {name}
        </span>
        <span>
          {lastUpdated ? `CV last updated ${lastUpdated}` : snapshot ? `Data snapshot ${snapshot}` : ''}
        </span>
      </div>
    </footer>
  )
}
