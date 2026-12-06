import PageShell from '../components/layout/PageShell'
import DataBoundary from '../components/ui/DataBoundary'
import StudentGroups, { groupStudents } from '../components/raw/StudentGroups'
import type { CvDocument } from '../data/types'
import { getRawSection } from '../data/selectors'
import { parseRawSection } from '../lib/rawText'

export default function TeachingPage() {
  return (
    <PageShell title="Teaching & Students" lede="Teaching · Students">
      <DataBoundary>{(cv) => <Body cv={cv} />}</DataBoundary>
    </PageShell>
  )
}

function Body({ cv }: { cv: CvDocument }) {
  const teaching = parseRawSection(getRawSection(cv, 'teaching'))
  const students = parseRawSection(getRawSection(cv, 'students'))

  // 原文里没有项目符号的那一行是说明文字，其余是课程
  const lead = teaching.filter((l) => l.marker === 'none')
  const courses = teaching.filter((l) => l.marker !== 'none')

  const groups = groupStudents(students)
  const nameCount = groups.reduce((n, g) => n + g.names.length, 0)

  return (
    <div className="raw-page">
      <section className="raw-section">
        <h2 className="section__sub">Teaching</h2>
        {lead.map((l, i) => (
          <p className="raw-lead" key={i}>
            {l.text}
          </p>
        ))}
        <ul className="course-list">
          {courses.map((c) => {
            const [head, ...rest] = c.text.split(':')
            const name = rest.join(':').trim()
            return (
              <li className="course" key={c.text}>
                {name ? (
                  <>
                    <code className="course__code">{head.trim()}</code>
                    <span className="course__name">{name}</span>
                  </>
                ) : (
                  c.text
                )}
              </li>
            )
          })}
        </ul>
      </section>

      <section className="raw-section">
        <h2 className="section__sub">
          Students
          <span className="raw-count">
            {nameCount} names · {groups.length} groups
          </span>
        </h2>
        <StudentGroups lines={students} />
      </section>
    </div>
  )
}
