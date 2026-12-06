import { useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { NAV_ITEMS } from '../../routes'
import { useCvData } from '../../data/CvProvider'
import { initials } from '../../lib/format'

/**
 * 顶部导航：左侧 LC 字母章 + 姓名/职称，中间胶囊导航，右侧 CV 下载按钮。
 * CV 单独做成按钮而不是导航项 —— 它是"动作"，其余是"翻页"。
 */
export default function Navbar() {
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const state = useCvData()

  useEffect(() => {
    setOpen(false)
  }, [location.pathname])

  const name = state.status === 'ready' ? state.data.profile.name.display : 'Long Cheng'
  const role =
    state.status === 'ready' ? (state.data.profile.title ?? 'Curriculum Vitae') : 'Curriculum Vitae'

  const links = NAV_ITEMS.filter((i) => i.path !== '/cv')
  const cvItem = NAV_ITEMS.find((i) => i.path === '/cv')

  return (
    <header className="site-header">
      <div className="container site-header__inner">
        <NavLink to="/" className="brand" aria-label="Home">
          <span className="brand__mark" aria-hidden="true">
            {initials(name)}
          </span>
          <span className="brand__text">
            <span className="brand__name">{name}</span>
            <span className="brand__sub">{role}</span>
          </span>
        </NavLink>

        <button
          type="button"
          className="nav-toggle"
          aria-expanded={open}
          aria-controls="primary-nav"
          onClick={() => setOpen((v) => !v)}
        >
          <span className="nav-toggle__bar" />
          <span className="nav-toggle__bar" />
          <span className="nav-toggle__bar" />
          <span className="sr-only">Menu</span>
        </button>

        <nav id="primary-nav" className={`site-nav${open ? ' is-open' : ''}`} aria-label="Primary">
          {links.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) => `site-nav__link${isActive ? ' is-active' : ''}`}
            >
              <span className="site-nav__full">{item.label}</span>
              <span className="site-nav__short" aria-hidden="true">
                {item.shortLabel}
              </span>
            </NavLink>
          ))}
        </nav>

        {cvItem ? (
          <NavLink to={cvItem.path} className="nav-cta">
            CV <span aria-hidden="true">↓</span>
          </NavLink>
        ) : null}
      </div>
    </header>
  )
}
