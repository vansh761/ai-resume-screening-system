import { formatBytes } from './format'

// These mirror the backend's limits (ALLOWED_RESUME_EXTENSIONS and MAX_UPLOAD_SIZE_MB) so a bad
// file is refused instantly instead of after an upload. The server still enforces them.
export const MAX_RESUME_BYTES = 10 * 1024 * 1024
export const ALLOWED_RESUME_EXTENSIONS: readonly string[] = ['.pdf', '.docx']

/** Returns a message for the user, or null when the file is acceptable. */
export function validateResumeFile(file: { name: string; size: number }): string | null {
  const name = file.name.toLowerCase()
  if (!ALLOWED_RESUME_EXTENSIONS.some((extension) => name.endsWith(extension))) {
    return 'Only PDF and DOCX files are accepted.'
  }
  if (file.size === 0) return 'That file is empty.'
  if (file.size > MAX_RESUME_BYTES) {
    return `That file is ${formatBytes(file.size)}. The limit is ${formatBytes(MAX_RESUME_BYTES)}.`
  }
  return null
}
