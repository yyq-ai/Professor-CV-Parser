import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'

import './styles/tokens.css'
import './styles/base.css'
import './styles/layout.css'

const root = document.getElementById('root')
if (!root) throw new Error('#root 不存在，检查 index.html')

// BASE_URL 形如 "/Professor-CV-Parser/"（带尾斜杠），
// react-router 的 basename 不接受尾斜杠，去掉后再传。
const basename = import.meta.env.BASE_URL.replace(/\/$/, '')

createRoot(root).render(
  <StrictMode>
    {/*
     * BrowserRouter + GitHub Pages 的 404.html 回退：
     * 部署时把 index.html 复制一份改名 404.html，直接访问 /publications
     * 或刷新页面时由 Pages 返回它，SPA 再按 location.pathname 渲染。
     */}
    <BrowserRouter basename={basename}>
      <App />
    </BrowserRouter>
  </StrictMode>,
)
