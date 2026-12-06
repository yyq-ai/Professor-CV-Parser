import { useState, type CSSProperties } from 'react'
import type { CvDocument } from '../../data/types'
import { getEducation, getWork } from '../../data/selectors'
import { formatDates, joinParts } from '../../lib/format'

const VISIBLE_WORK = 5

/**
 * 学术经历时间线。
 *
 * 顺序严格按 CV 原文，绝不按日期重排 —— CV 的编排是有意为之的。
 * 13 条工作经历默认只显示前 5 条，其余折叠；教育经历只有 2 条，始终可见。
 */
export default function ExperienceTimeline({ cv }: { cv: CvDocument }) {
  const [open, setOpen] = useState(false)
  const work = getWork(cv)
  const education = getEducation(cv)
  const hiddenCount = Math.max(0, work.length - VISIBLE_WORK)

  if (!work.length && !education.length) return null

  return (
    <section className="section">
      <div className="container">
        <div className="section__head reveal">
          <h2 className="section__title">Academic Experience</h2>
        </div>

        {work.length ? (
          <div className="timeline-block reveal">
            <h3 className="section__sub">Work Experience</h3>

            <div className={`timeline${open ? '' : ' is-collapsed'}`} id="work-timeline">
              {work.map((item, i) => {
                const d = item.data
                const extra = i >= VISIBLE_WORK
                return (
                  <div
                    key={item.id}
                    className={`exp${d.current ? ' exp--current' : ''}${extra ? ' exp--extra' : ''}`}
                    style={extra ? ({ '--i': i } as CSSProperties) : undefined}
                  >
                    <span className="exp__dot" aria-hidden="true" />
                    <div className="exp__role">
                      {d.position}
                      {d.current ? <span className="badge-now">present</span> : null}
                    </div>
                    <div className="exp__org">
                      {joinParts([d.organization, d.department, d.location])}
                    </div>
                    <div className="exp__date">{formatDates(d)}</div>
                  </div>
                )
              })}
            </div>

            {hiddenCount > 0 ? (
              <div className="timeline-more">
                <button
                  type="button"
                  className="timeline-toggle"
                  aria-expanded={open}
                  aria-controls="work-timeline"
                  onClick={() => setOpen((v) => !v)}
                >
                  {open ? (
                    <>
                      Show less <span aria-hidden="true">↑</span>
                    </>
                  ) : (
                    <>
                      Show all {work.length} positions <span aria-hidden="true">↓</span>
                    </>
                  )}
                </button>
              </div>
            ) : null}
          </div>
        ) : null}

        {education.length ? (
          <div className="timeline-block reveal">
            <h3 className="section__sub">Education</h3>
            <div className="timeline">
              {education.map((item) => {
                const d = item.data
                return (
                  <div key={item.id} className="exp">
                    <span className="exp__dot" aria-hidden="true" />
                    <div className="exp__role">
                      {d.degree}
                      {d.major ? ` in ${d.major}` : ''}
                    </div>
                    <div className="exp__org">{joinParts([d.institution, d.department])}</div>
                    <div className="exp__date">{formatDates(d)}</div>
                  </div>
                )
              })}
            </div>
          </div>
        ) : null}
      </div>
    </section>
  )
}
