import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { useLoad } from './useLoad'
import { usePollWhile } from './usePollWhile'

describe('useLoad', () => {
  it('loads, then keeps the old data on screen while it reloads', async () => {
    const loader = vi.fn<(signal: AbortSignal) => Promise<string>>().mockResolvedValueOnce('first')
    const { result } = renderHook(() => useLoad(loader))

    expect(result.current.loading).toBe(true)
    await waitFor(() => expect(result.current.data).toBe('first'))
    expect(result.current.loading).toBe(false)

    let release: (value: string) => void = () => {}
    loader.mockReturnValueOnce(new Promise<string>((resolve) => (release = resolve)))
    act(() => result.current.reload())

    expect(result.current.loading).toBe(true)
    expect(result.current.data).toBe('first')
    await act(async () => release('second'))
    await waitFor(() => expect(result.current.data).toBe('second'))
    expect(result.current.loading).toBe(false)
  })

  it("reports the server's message when loading fails", async () => {
    const loader = vi.fn<(signal: AbortSignal) => Promise<string>>().mockRejectedValue(new ApiError(503, 'Temporarily unavailable'))
    const { result } = renderHook(() => useLoad(loader))

    await waitFor(() => expect(result.current.error).toBe('Temporarily unavailable'))
    expect(result.current.loading).toBe(false)
  })

  it('lets a page update its data in place', async () => {
    const loader = vi.fn<(signal: AbortSignal) => Promise<number[]>>().mockResolvedValue([1])
    const { result } = renderHook(() => useLoad(loader))
    await waitFor(() => expect(result.current.data).toEqual([1]))

    act(() => result.current.setData((current) => [...(current ?? []), 2]))

    expect(result.current.data).toEqual([1, 2])
  })
})

describe('usePollWhile', () => {
  afterEach(() => {
    vi.useRealTimers()
    Reflect.deleteProperty(document, 'visibilityState')
  })

  it('ticks while active, and stops when it is not', async () => {
    vi.useFakeTimers()
    const tick = vi.fn().mockResolvedValue(undefined)
    const { rerender } = renderHook(({ active }) => usePollWhile(active, tick, 1000), { initialProps: { active: true } })

    await vi.advanceTimersByTimeAsync(3100)
    expect(tick).toHaveBeenCalledTimes(3)

    rerender({ active: false })
    await vi.advanceTimersByTimeAsync(5000)
    expect(tick).toHaveBeenCalledTimes(3)
  })

  it('does not tick at all when never active', async () => {
    vi.useFakeTimers()
    const tick = vi.fn().mockResolvedValue(undefined)
    renderHook(() => usePollWhile(false, tick, 1000))

    await vi.advanceTimersByTimeAsync(5000)
    expect(tick).not.toHaveBeenCalled()
  })

  it('keeps going after a failed tick', async () => {
    vi.useFakeTimers()
    const tick = vi.fn().mockRejectedValueOnce(new Error('boom')).mockResolvedValue(undefined)
    renderHook(() => usePollWhile(true, tick, 1000))

    await vi.advanceTimersByTimeAsync(2100)
    expect(tick).toHaveBeenCalledTimes(2)
  })

  it('skips ticks while the tab is hidden', async () => {
    vi.useFakeTimers()
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' })
    const tick = vi.fn().mockResolvedValue(undefined)
    renderHook(() => usePollWhile(true, tick, 1000))

    await vi.advanceTimersByTimeAsync(3100)
    expect(tick).not.toHaveBeenCalled()
  })
})
