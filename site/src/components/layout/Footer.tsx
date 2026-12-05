import { useCvData } from '../../data/CvProvider'

export default function Footer() {
  const state = useCvData()
  const year = new Date().getFullYear()
  const name = state.status === 'ready' ? state.data.profile.name.display : 'Long Cheng'
  const generatedAt = state.status === 'ready' ? state.data.generated_at.slice(0, 10) : null

  return (
    <footer className="site-footer">
      <div className="container site-footer__inner">
        <p className="site-footer__line">
          © {year} {name}
        </p>
        <p className="site-footer__meta">
          {/* 这是数据快照时间，不是 CV 的最后更新日期 —— 后者目前不在 cv.json 里 */}
          {generatedAt ? <span>Data snapshot: {generatedAt}</span> : null}
        </p>
      </div>
    </footer>
  )
}
