import type { CvDocument } from '../../data/types'

export default function ContactSection({ cv }: { cv: CvDocument }) {
  const { contact, affiliations } = cv.profile
  const primary = affiliations.find((a) => a.current) ?? affiliations[0]
  const address = contact.address

  return (
    <section className="contact section">
      <div className="container contact__grid reveal">
        <div>
          <div className="contact__label">Address</div>
          <div className="contact__body">
            {address?.room || address?.building ? (
              <>
                {address?.room ? `Room ${address.room}, ` : ''}
                {address?.building ?? ''}
                <br />
              </>
            ) : null}
            {address?.street ?? address?.raw ?? ''}
            <br />
            {[address?.city, address?.country, address?.postcode].filter(Boolean).join(', ')}
          </div>
        </div>

        <div>
          <div className="contact__label">Contact</div>
          <div className="contact__body">
            {contact.emails.map((email) => (
              <span key={email}>
                <a href={`mailto:${email}`}>{email}</a>
                <br />
              </span>
            ))}
            {contact.phones.length ? (
              <>
                {contact.phones.join(' / ')}
                <br />
              </>
            ) : null}
            {contact.orcid ? (
              <a href={`https://orcid.org/${contact.orcid}`} target="_blank" rel="noopener noreferrer">
                ORCID {contact.orcid}
              </a>
            ) : null}
            {primary?.name ? (
              <>
                <br />
                {primary.name}
              </>
            ) : null}
          </div>
        </div>
      </div>
    </section>
  )
}
