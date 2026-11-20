import { highlightSkill } from './highlightSkill'

interface BannerTitleProps {
  as: 'h1' | 'h2'
  title: string
  skills: readonly { name: string }[]
  className?: string
}

/**
 * Titular del estilo banner (T-FE-17b.04): grande, Inter semibold con
 * interletrado ajustado y la habilidad obligatoria del título en acento.
 */
export function BannerTitle({ as: Tag, title, skills, className = '' }: BannerTitleProps) {
  return (
    <Tag
      className={`text-[clamp(2.5rem,5vw,4.75rem)] leading-[1.05] font-semibold tracking-tight text-balance break-words text-fg ${className}`}
    >
      {highlightSkill(title, skills).map((part, index) =>
        part.accent ? (
          <span key={index} className="text-accent">
            {part.text}
          </span>
        ) : (
          part.text
        ),
      )}
    </Tag>
  )
}
