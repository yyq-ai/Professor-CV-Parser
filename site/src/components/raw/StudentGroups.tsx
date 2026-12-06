import type { RawLine } from '../../lib/rawText'

export interface StudentGroup {
  title: string
  names: string[]
}

/**
 * Students 的分组：原文里 `⋆ PhD Students:` 是组标题，下面的 `– 姓名` 是成员。
 * 只认原文写明的层级，不推断任何分组。
 */
export function groupStudents(lines: RawLine[]): StudentGroup[] {
  const groups: StudentGroup[] = []

  for (const line of lines) {
    const isHeader = line.marker === 'bullet' || (line.level === 0 && /:$/.test(line.text))
    if (isHeader) {
      groups.push({ title: line.text.replace(/:\s*$/, ''), names: [] })
      continue
    }
    const last = groups[groups.length - 1]
    if (last) last.names.push(line.text)
    else groups.push({ title: '', names: [line.text] })
  }

  return groups
}

const isAlumni = (title: string) => /alumni/i.test(title)

/**
 * 在读学生与校友分开呈现：
 * 原文里 Alumni 就是 Students 下的一个子标题，归属不动；
 * 但校友条目带"现在在某处工作"的长句，挤在两列姓名网格里没法读，
 * 所以单独成段、单列排。
 */
export default function StudentGroups({ lines }: { lines: RawLine[] }) {
  const groups = groupStudents(lines)
  if (!groups.length) return null

  const current = groups.filter((g) => !isAlumni(g.title))
  const alumni = groups.filter((g) => isAlumni(g.title))

  return (
    <div className="student-groups">
      {current.map((g) => (
        <section className="student-group" key={g.title || g.names[0]}>
          <h3 className="student-group__title">
            {g.title}
            <span className="student-group__count">{g.names.length}</span>
          </h3>
          <ul className="student-list">
            {g.names.map((name, i) => (
              <li key={`${name}-${i}`}>{name}</li>
            ))}
          </ul>
        </section>
      ))}

      {alumni.map((g) => (
        <section className="student-group student-group--alumni" key={g.title}>
          <h3 className="student-group__title">
            {g.title}
            <span className="student-group__count">{g.names.length}</span>
            <span className="student-group__note">former students</span>
          </h3>
          <ul className="alumni-list">
            {g.names.map((name, i) => (
              <li key={`${name}-${i}`}>{name}</li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
