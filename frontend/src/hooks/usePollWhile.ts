import { useEffect } from 'react'

/**
 * While `active` is true, calls `tick` every `intervalMs`, waiting for each call to finish
 * before scheduling the next. Skips ticks while the tab is hidden. A failed tick is simply
 * tried again on the next round. `tick` must be stable (useCallback).
 */
export function usePollWhile(active: boolean, tick: () => Promise<void>, intervalMs: number): void {
  useEffect(() => {
    if (!active) return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout> | undefined

    const run = async () => {
      if (document.visibilityState !== 'hidden') {
        try {
          await tick()
        } catch {
          // The next round will retry.
        }
      }
      if (!cancelled) timer = setTimeout(run, intervalMs)
    }
    timer = setTimeout(run, intervalMs)

    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [active, tick, intervalMs])
}
