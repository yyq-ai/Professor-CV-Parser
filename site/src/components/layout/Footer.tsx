import { useCvData } from '../../data/CvProvider'

export default function Footer() {
  const state = useCvData()
  const year = new Date().getFullYear()
  const name = state.status === 'ready' ? state.data.profile.name.display : 'Long Cheng'
  // 这是数据快照时间，不是 CV 首页写的 "Last update"（后者暂不在 cv.json 里）
  const snapshot = state.status === 'ready' ? state.data.generated_at.slice(0, 10) : null

  return (
    <footer className="site-footer">
      <div className="container site-footer__inner">
        <span>
          © {year} {name}
        </span>
        {snapshot ? <span>Data snapshot {snapshot}</span> : null}
      </div>
    </footer>
  )
}
