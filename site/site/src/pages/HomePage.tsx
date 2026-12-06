import { useCvData } from '../data/CvProvider'
import { useReveal } from '../hooks/useReveal'
import { usePageMeta } from '../hooks/usePageMeta'
import DataBoundary from '../components/ui/DataBoundary'
import Hero from '../components/sections/Hero'
import ResearchCards from '../components/sections/ResearchCards'
import PublicationsPanel from '../components/sections/PublicationsPanel'
import ExperienceTimeline from '../components/sections/ExperienceTimeline'
import ContactSection from '../components/sections/ContactSection'

/**
 * 首页：Hero → Research Interests → Publications → Academic Experience → Contact。
 *
 * 没有任何一块是编出来的内容：
 *   - 研究兴趣就是 CV 里的 5 个标签
 *   - 论文计数从 cv.json 现算
 *   - 经历按原序，长的折叠
 *   - 没有 Biography（CV 原文没有简介段落）
 */
export default function HomePage() {
  const state = useCvData()
  useReveal(state.status === 'ready')

  const ready = state.status === 'ready'
  const name = ready ? state.data.profile.name.display : 'Long Cheng'
  const affiliation = ready ? state.data.profile.affiliations[0]?.name : null
  const role = ready ? state.data.profile.title : null

  // 首页自己的标签标题与描述；内页由 PageShell 负责，互不覆盖
  usePageMeta(
    `${name} — Curriculum Vitae`,
    [role, affiliation].filter(Boolean).join(', ') +
      '. Publications, teaching, awards, patents and the full curriculum vitae.',
  )

  return (
    <main id="main">
      <DataBoundary>
        {(cv) => (
          <>
            <Hero cv={cv} />
            <ResearchCards cv={cv} />
            <PublicationsPanel cv={cv} />
            <ExperienceTimeline cv={cv} />
            <ContactSection cv={cv} />
          </>
        )}
      </DataBoundary>
    </main>
  )
}
