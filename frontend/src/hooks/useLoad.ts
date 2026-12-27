import { useCallback, useEffect, useMemo, useState } from 'react'
import { ApiError } from '../api/client'

interface Result<T> {
  /** Which load produced this result. */
  source: object | null
  data: T | null
  error: string | null
}

/**
 * Runs `loader` when the component mounts and whenever `reload` is called.
 * `loader` must be stable (module-level, or wrapped in useCallback).
 *
 * "Loading" is derived: the latest result belongs to an older load than the current one.
 * A reload therefore keeps the previous data on screen, so lists don't flash empty, and
 * in-flight requests are cancelled when the load is replaced or the component unmounts.
 */
export function useLoad<T>(loader: (signal: AbortSignal) => Promise<T>) {
  const [attempt, setAttempt] = useState(0)
  const source = useMemo(() => ({ loader, attempt }), [loader, attempt])
  const [result, setResult] = useState<Result<T>>({ source: null, data: null, error: null })

  useEffect(() => {
    const controller = new AbortController()
    loader(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ source, data, error: null })
      },
      (error: unknown) => {
        if (controller.signal.aborted) return
        const message = error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'
        setResult((previous) => ({ source, data: previous.data, error: message }))
      },
    )
    return () => controller.abort()
  }, [loader, source])

  const reload = useCallback(() => setAttempt((value) => value + 1), [])
  const setData = useCallback(
    (update: (current: T | null) => T | null) => setResult((previous) => ({ ...previous, data: update(previous.data) })),
    [],
  )

  const current = result.source === source
  return { data: result.data, error: current ? result.error : null, loading: !current, reload, setData }
}
