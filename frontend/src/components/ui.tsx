import { useEffect, useId, useState } from 'react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import type { ProcessingStatus } from '../api/types'
import { buttonClass } from './button-styles'
import type { ButtonVariant } from './button-styles'

/** A page: hairline border, a heavier ink edge on top, no shadow. */
export function Sheet({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`border border-t-[3px] border-rule border-t-ink bg-sheet ${className}`}>{children}</section>
}

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-6">
      <h1 className="font-display text-3xl">{title}</h1>
      {children ? <p className="mt-2 max-w-prose text-muted">{children}</p> : null}
    </header>
  )
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }

export function Button({ variant = 'primary', className = '', ...props }: ButtonProps) {
  return <button className={`${buttonClass(variant)} ${className}`} {...props} />
}

interface TextFieldProps {
  label: string
  name: string
  value: string
  onChange: (value: string) => void
  type?: 'text' | 'email' | 'password'
  autoComplete?: string
  error?: string
  hint?: string
  maxLength?: number
}

export function TextField({ label, name, value, onChange, type = 'text', autoComplete, error, hint, maxLength }: TextFieldProps) {
  const id = useId()
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(' ')
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        name={name}
        type={type}
        value={value}
        autoComplete={autoComplete}
        maxLength={maxLength}
        required
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy || undefined}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 w-full rounded border border-edge bg-sheet px-3 py-2 text-base aria-invalid:border-redpen"
      />
      {hint ? (
        <p id={hintId} className="mt-1 text-sm text-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="mt-1 text-sm text-redpen">
          {error}
        </p>
      ) : null}
    </div>
  )
}

/** An error the user needs to read. The text carries the meaning; the colour only backs it up. */
export function ErrorNotice({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="border border-redpen px-3 py-2 text-sm">
      {children}
    </p>
  )
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div aria-hidden="true" className={`animate-pulse bg-rule ${className}`} />
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="px-6 py-10 text-center">
      <p className="font-display text-xl">{title}</p>
      {children ? <div className="mx-auto mt-2 max-w-prose text-muted">{children}</div> : null}
    </div>
  )
}

const PROCESSING_LOOK: Record<ProcessingStatus, { text: string; color: string }> = {
  pending: { text: 'Processing', color: 'text-waiting' },
  completed: { text: 'Ready', color: 'text-done' },
  failed: { text: "Couldn't read this file", color: 'text-redpen' },
}

/** State is always written out; the colour and the pulsing dot are extra. */
export function ProcessingBadge({ status }: { status: ProcessingStatus }) {
  const look = PROCESSING_LOOK[status]
  return (
    <span className={`inline-flex items-center gap-1.5 text-sm font-medium ${look.color}`}>
      <span aria-hidden="true" className={`size-2 rounded-full bg-current ${status === 'pending' ? 'animate-pulse' : ''}`} />
      {look.text}
    </span>
  )
}

/** A 0-100 bar that grows from empty when it first appears. */
export function ScoreBar({ value, label, showValue = true }: { value: number; label: string; showValue?: boolean }) {
  const percent = Math.max(0, Math.min(100, value))
  const [shown, setShown] = useState(false)
  useEffect(() => {
    const frame = requestAnimationFrame(() => setShown(true))
    return () => cancelAnimationFrame(frame)
  }, [])
  return (
    <div className="flex items-center gap-3">
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(percent)}
        className="h-2 flex-1 bg-rule"
      >
        <div className="h-full bg-ink transition-[width] duration-700 ease-out" style={{ width: shown ? `${percent}%` : '0%' }} />
      </div>
      {showValue ? <span className="w-12 text-right text-sm tabular-nums">{percent.toFixed(1)}</span> : null}
    </div>
  )
}

/** A skill with no judgement attached. */
export function SkillChip({ name }: { name: string }) {
  return <span className="border border-rule px-1.5 py-0.5 text-sm">{name}</span>
}

/** The marker: a skill the resume has. */
export function MatchedSkill({ name }: { name: string }) {
  return <mark className="bg-marker px-1.5 py-0.5 text-sm text-on-marker">{name}</mark>
}

/** The red pen: a required skill the resume lacks. */
export function MissingSkill({ name }: { name: string }) {
  return (
    <span className="px-0.5 text-sm underline decoration-redpen decoration-wavy decoration-2 underline-offset-4">
      {name}
      <span className="sr-only"> (not found)</span>
    </span>
  )
}

export function SkillGroup({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-sm font-medium">{label}</p>
      <div className="mt-1.5 flex flex-wrap gap-2">{children}</div>
    </div>
  )
}
