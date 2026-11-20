interface JobPostingContentProps {
  title: string
  description: string
}

export function JobPostingContent({ title, description }: JobPostingContentProps) {
  return (
    <article>
      <h2>{title}</h2>
      <p className="whitespace-pre-line">{description}</p>
    </article>
  )
}
