// Small building blocks in the shadcn/ui style: plain components styled with Tailwind.
import { cva, type VariantProps } from 'class-variance-authority'
import { clsx, type ClassValue } from 'clsx'
import { AlertCircle, ExternalLink, Inbox } from 'lucide-react'
import type { ComponentProps, ReactNode } from 'react'
import { twMerge } from 'tailwind-merge'
import type { Loadable } from '../lib/api'

const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs))

export function Card({ title, note, children, className }: { title?: string; note?: string; children: ReactNode; className?: string }) {
  return (
    <section className={cn('min-w-0 rounded-xl border border-line bg-surface p-5', className)}>
      {title && <h2 className="text-base font-semibold">{title}</h2>}
      {note && <p className="mt-1 text-sm text-muted">{note}</p>}
      <div className={title ? 'mt-4' : ''}>{children}</div>
    </section>
  )
}

const buttonStyles = cva(
  'inline-flex cursor-pointer items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent',
  { variants: { variant: { outline: 'border border-line hover:bg-page', ghost: 'text-accent hover:underline' } }, defaultVariants: { variant: 'outline' } },
)
export function Button({ variant, className, ...props }: ComponentProps<'button'> & VariantProps<typeof buttonStyles>) {
  return <button type="button" className={cn(buttonStyles({ variant }), className)} {...props} />
}

export function Badge({ children }: { children: ReactNode }) {
  return <span className="inline-flex items-center rounded-md border border-line px-2 py-0.5 text-xs text-muted">{children}</span>
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-start gap-3 py-6 text-sm text-muted">
      <Inbox className="size-5 shrink-0" aria-hidden />
      <div>{children}</div>
    </div>
  )
}

/** Handles loading and error once, so every view behaves the same way. */
export function Load<T>({ state, children }: { state: Loadable<T>; children: (data: T) => ReactNode }) {
  if (state.error)
    return (
      <div role="alert" className="flex flex-wrap items-center gap-3 py-6 text-sm">
        <AlertCircle className="size-5 text-critical" aria-hidden />
        <span>Could not load this: {state.error}</span>
        <Button onClick={state.retry}>Try again</Button>
      </div>
    )
  if (state.data === undefined)
    return (
      <div role="status" className="py-6">
        <span className="sr-only">Loading</span>
        <div className="h-4 w-2/3 animate-pulse rounded bg-line" />
        <div className="mt-3 h-4 w-1/2 animate-pulse rounded bg-line" />
      </div>
    )
  return children(state.data)
}

export function SourceLink({ url, children }: { url: string; children: ReactNode }) {
  // Collected links are untrusted: only normal web links become clickable.
  if (!/^https?:\/\//i.test(url)) return <span>{children}</span>
  return (
    <a href={url} target="_blank" rel="noopener noreferrer nofollow" className="inline-flex items-center gap-1 text-accent hover:underline">
      {children}
      <ExternalLink className="size-3.5 shrink-0" aria-hidden />
    </a>
  )
}
