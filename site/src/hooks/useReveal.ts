import { useEffect } from 'react'

/**
 * 滚动入场：给视口内的 .reveal 元素补上 .in-view，触发 CSS 动画。
 *
 * 只在数据就绪后启动（enabled），否则观察的是还没渲染出来的空节点。
 * 浏览器不支持 IntersectionObserver 时直接全部显示，不让内容消失。
 */
export function useReveal(enabled: boolean): void {
  useEffect(() => {
    if (!enabled) return

    const nodes = Array.from(document.querySelectorAll<HTMLElement>('.reveal:not(.in-view)'))
    if (!nodes.length) return

    if (!('IntersectionObserver' in window)) {
      nodes.forEach((n) => n.classList.add('in-view'))
      return
    }

    const io = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue
          entry.target.classList.add('in-view')
          io.unobserve(entry.target)
        }
      },
      { threshold: 0.12, rootMargin: '0px 0px -40px 0px' },
    )

    nodes.forEach((n) => io.observe(n))
    return () => io.disconnect()
  }, [enabled])
}
