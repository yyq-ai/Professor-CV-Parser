import { useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { NAV_ITEMS } from '../../routes'

/**
 * 顶部导航。9 个栏目在桌面端平铺，900px 以下收进抽屉。
 * 路由变化时自动收起抽屉，避免点完链接菜单还挂着。
 */
export default function Navbar() {
  const [open, setOpen] = useState(false)
  const location = useLocation()

  useEffect(() => {
    setOpen(false)
  }, [location.pathname])

  return (
    <header className="site-header">
      <div className="container site-header__inner">
        <NavLink to="/" className="site-brand" aria-label="Home">
          <span className="site-brand__name">Long Cheng</span>
          <span className="site-brand__sub">Curriculum Vitae</span>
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

        <nav id="primary-nav" className={`site-nav${open ? ' is-open' : ''}`}>
          {NAV_ITEMS.map((item) => (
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
      </div>
    </header>
  )
}
