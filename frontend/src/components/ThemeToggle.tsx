import { useState } from 'react'

export function ThemeToggle() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'))

  function toggle() {
    const next = !dark
    document.documentElement.classList.toggle('dark', next)
    try {
      localStorage.setItem('theme', next ? 'dark' : 'light')
    } catch {
      // Storage unavailable: the choice just won't be remembered.
    }
    setDark(next)
  }

  return (
    <button type="button" role="switch" aria-checked={dark} onClick={toggle} className="flex items-center gap-2 text-sm">
      <span
        aria-hidden="true"
        data-on={dark}
        className="relative inline-block h-5 w-9 rounded-full border border-edge bg-paper transition-colors data-[on=true]:border-ink data-[on=true]:bg-ink"
      >
        <span className="absolute top-0.5 left-0.5 size-3.5 rounded-full bg-ink transition-transform in-data-[on=true]:translate-x-4 in-data-[on=true]:bg-on-ink" />
      </span>
      Dark mode
    </button>
  )
}
