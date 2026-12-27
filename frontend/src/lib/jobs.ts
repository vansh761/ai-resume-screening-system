import type { Job } from '../api/types'

/** Every word the user typed must appear somewhere in the job's title, place or skills. */
export function filterJobs(jobs: readonly Job[], query: string): Job[] {
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean)
  if (terms.length === 0) return [...jobs]
  return jobs.filter((job) => {
    const haystack = [
      job.title,
      job.department ?? '',
      job.location ?? '',
      ...job.required_skills,
      ...job.preferred_skills,
    ]
      .join(' ')
      .toLowerCase()
    return terms.every((term) => haystack.includes(term))
  })
}
