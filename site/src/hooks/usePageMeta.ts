import { useEffect } from 'react'

/**
 * 页面级元信息：<title>、description、Open Graph。
 *
 * 之前全站共用 index.html 里那一份，分享到微信/邮件时每页卡片都一样。
 * 这里按页面覆盖，恢复成"这一页是什么"。
 */
function upsertMeta(attr: 'name' | 'property', key: string, content: string | undefined) {
  if (!content) return
  let tag = document.head.querySelector<HTMLMetaElement>(`meta[${attr}="${key}"]`)
  if (!tag) {
    tag = document.createElement('meta')
    tag.setAttribute(attr, key)
    document.head.appendChild(tag)
  }
  tag.setAttribute('content', content)
}

export function usePageMeta(title: string, description?: string): void {
  useEffect(() => {
    document.title = title
    upsertMeta('name', 'description', description)
    upsertMeta('property', 'og:title', title)
    upsertMeta('property', 'og:description', description)
    upsertMeta('property', 'og:type', 'website')
  }, [title, description])
}
