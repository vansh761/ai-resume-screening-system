import { useId } from 'react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

/** A page: hairline border, a heavier ink edge on top, no shadow. */
export function Sheet({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`border border-t-[3px] border-rule border-t-ink bg-sheet ${className}`}>{children}</section>
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'quiet' }

export function Button({ variant = 'primary', className = '', ...props }: ButtonProps) {
  const look =
    variant === 'primary'
      ? 'bg-ink text-on-ink hover:opacity-90'
      : 'border border-edge bg-sheet text-ink hover:border-ink'
  return (
    <button
      className={`rounded px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${look} ${className}`}
      {...props}
    />
  )
}

interface TextFieldProps {
  label: string
  name: string
  value: string
  onChange: (value: string) => void
  type?: 'text' | 'email' | 'password'
  autoComplete?: string
  error?: string
}

export function TextField({ label, name, value, onChange, type = 'text', autoComplete, error }: TextFieldProps) {
  const id = useId()
  const errorId = `${id}-error`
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
        required
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        onChange={(event) => onChange(event.target.value)}
        className="mt-1 w-full rounded border border-edge bg-sheet px-3 py-2 text-base aria-invalid:border-redpen"
      />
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
