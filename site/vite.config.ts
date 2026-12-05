import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

/**
 * GitHub Pages 项目页地址是 https://<user>.github.io/<repo>/
 * 所以静态资源必须带仓库名前缀，否则 CSS/JS 全部 404。
 * 部署到自定义域名时用 VITE_BASE=/ 覆盖。
 */
const base = process.env.VITE_BASE ?? '/Professor-CV-Parser/'

export default defineConfig({
  base,
  plugins: [react()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
})
