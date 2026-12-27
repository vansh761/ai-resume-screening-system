import { useRef, useState } from 'react'
import type { ChangeEvent, DragEvent } from 'react'
import { ApiError } from '../api/client'
import { uploadResume } from '../api/resources'
import type { ResumeDetail } from '../api/types'
import { ALLOWED_RESUME_EXTENSIONS, MAX_RESUME_BYTES, validateResumeFile } from '../lib/files'
import { formatBytes } from '../lib/format'
import { useToast } from './toast-context'
import { ErrorNotice } from './ui'

export function UploadZone({ onUploaded }: { onUploaded: (resume: ResumeDetail) => void }) {
  const toast = useToast()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  async function handleFiles(files: FileList | null) {
    const list = files ? Array.from(files) : []
    if (list.length === 0) return
    if (list.length > 1) {
      setMessage('Please upload one file at a time.')
      return
    }
    const file = list[0]
    const problem = validateResumeFile(file)
    if (problem) {
      setMessage(problem)
      return
    }
    setMessage(null)
    setBusy(true)
    try {
      const resume = await uploadResume(file)
      onUploaded(resume)
      toast.notify(`Uploaded ${file.name}. We're reading it now.`)
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : 'The upload failed. Please try again.')
    } finally {
      setBusy(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  function onDragOver(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setDragging(true)
  }

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setDragging(false)
    if (!busy) void handleFiles(event.dataTransfer.files)
  }

  return (
    <div>
      <label
        onDragOver={onDragOver}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        data-dragging={dragging}
        className="block cursor-pointer border-2 border-dashed border-edge bg-sheet px-6 py-8 text-center transition-colors focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-ink hover:border-ink data-[dragging=true]:border-ink data-[dragging=true]:bg-marker data-[dragging=true]:text-on-marker"
      >
        <input
          ref={inputRef}
          type="file"
          accept={ALLOWED_RESUME_EXTENSIONS.join(',')}
          disabled={busy}
          className="sr-only"
          onChange={(event: ChangeEvent<HTMLInputElement>) => void handleFiles(event.target.files)}
        />
        <span className="block font-display text-xl">{busy ? 'Uploading…' : 'Drop your resume here, or choose a file'}</span>
        <span className="mt-1 block text-sm text-muted">
          PDF or DOCX, up to {formatBytes(MAX_RESUME_BYTES)}
        </span>
      </label>
      {message ? (
        <div className="mt-3">
          <ErrorNotice>{message}</ErrorNotice>
        </div>
      ) : null}
    </div>
  )
}
