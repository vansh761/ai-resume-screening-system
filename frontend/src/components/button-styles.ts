export type ButtonVariant = 'primary' | 'quiet'

/** Class names shared by <Button> and by links that should look like one. */
export function buttonClass(variant: ButtonVariant = 'primary'): string {
  const look =
    variant === 'primary'
      ? 'bg-ink text-on-ink hover:opacity-90'
      : 'border border-edge bg-sheet text-ink hover:border-ink'
  return `inline-block rounded px-4 py-2 text-center text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${look}`
}
