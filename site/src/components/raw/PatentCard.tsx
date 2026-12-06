/**
 * 专利卡片。原文形如：
 *   1. United States Patent (10596056B2), "Upper limb rehabilitation robot system," ... 2020-03-24.
 * 只把开头的编号拆成角标、专利号做成等宽高亮，其余原样呈现。
 */
export default function PatentCard({ text }: { text: string }) {
  const match = /^(\d+)\.\s*(.*)$/s.exec(text)
  const number = match ? match[1].padStart(2, '0') : ''
  const body = match ? match[2] : text

  const parts = body.split(/(\([0-9A-Z]{6,}\))/)

  return (
    <article className="patent">
      {number ? (
        <span className="patent__num" aria-hidden="true">
          {number}
        </span>
      ) : null}
      <p className="patent__text">
        {parts.map((part, i) =>
          /^\([0-9A-Z]{6,}\)$/.test(part) ? (
            <code className="patent__no" key={i}>
              {part.slice(1, -1)}
            </code>
          ) : (
            part
          ),
        )}
      </p>
    </article>
  )
}
