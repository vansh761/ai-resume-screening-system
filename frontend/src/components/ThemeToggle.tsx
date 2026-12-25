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
    <button
      type="button"
      onClick={toggle}
      aria-pressed={dark}
      className="rounded border border-edge px-3 py-1.5 text-sm hover:border-ink aria-pressed:bg-ink aria-pressed:text-on-ink"
    >
      Dark mode
    </button>
  )
}
