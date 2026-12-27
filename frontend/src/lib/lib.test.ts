import { describe, expect, it } from 'vitest'
import { MAX_RESUME_BYTES, validateResumeFile } from './files'
import { formatBytes, humanize, newestFirst } from './format'
import { filterJobs } from './jobs'
import { experienceNote, previewSkills, skillBreakdown } from './scoring'
import { EXPLANATION, makeJob } from '../test/fixtures'

describe('validateResumeFile', () => {
  it.each(['cv.pdf', 'CV.PDF', 'my resume.docx'])('accepts %s', (name) => {
    expect(validateResumeFile({ name, size: 1000 })).toBeNull()
  })

  it.each(['cv.doc', 'cv.txt', 'cv.pdf.exe', 'pdf'])('refuses %s by type', (name) => {
    expect(validateResumeFile({ name, size: 1000 })).toBe('Only PDF and DOCX files are accepted.')
  })

  it('refuses an empty file and one over the limit', () => {
    expect(validateResumeFile({ name: 'a.pdf', size: 0 })).toBe('That file is empty.')
    expect(validateResumeFile({ name: 'a.pdf', size: MAX_RESUME_BYTES + 1 })).toMatch(/limit is 10\.0 MB/)
    expect(validateResumeFile({ name: 'a.pdf', size: MAX_RESUME_BYTES })).toBeNull()
  })
})

describe('format helpers', () => {
  it('formats sizes and labels', () => {
    expect(formatBytes(500)).toBe('500 B')
    expect(formatBytes(2048)).toBe('2 KB')
    expect(formatBytes(5 * 1024 * 1024)).toBe('5.0 MB')
    expect(humanize('under_review')).toBe('Under review')
  })

  it('sorts newest first without changing the input', () => {
    const items = [{ created_at: '2026-01-01T00:00:00Z' }, { created_at: '2026-03-01T00:00:00Z' }, { created_at: '2026-02-01T00:00:00Z' }]
    expect(newestFirst(items).map((item) => item.created_at.slice(0, 7))).toEqual(['2026-03', '2026-02', '2026-01'])
    expect(items[0]?.created_at.slice(0, 7)).toBe('2026-01')
  })
})

describe('filterJobs', () => {
  const jobs = [
    makeJob({ id: '1', title: 'Backend Engineer', location: 'Berlin', required_skills: ['Python'], preferred_skills: [] }),
    makeJob({ id: '2', title: 'Data Analyst', location: 'Remote', required_skills: ['SQL'], preferred_skills: ['Tableau'] }),
  ]

  it('returns everything for an empty search', () => {
    expect(filterJobs(jobs, '   ')).toHaveLength(2)
  })

  it('matches title, place and skills, ignoring case', () => {
    expect(filterJobs(jobs, 'ANALYST').map((job) => job.id)).toEqual(['2'])
    expect(filterJobs(jobs, 'berlin').map((job) => job.id)).toEqual(['1'])
    expect(filterJobs(jobs, 'tableau').map((job) => job.id)).toEqual(['2'])
  })

  it('needs every word to match', () => {
    expect(filterJobs(jobs, 'data sql').map((job) => job.id)).toEqual(['2'])
    expect(filterJobs(jobs, 'data python')).toEqual([])
  })
})

describe('scoring helpers', () => {
  it('reads the skills block of an explanation', () => {
    expect(skillBreakdown(EXPLANATION)).toEqual({
      matchedRequired: ['Python'],
      matchedPreferred: ['Docker'],
      missingRequired: ['Kubernetes'],
    })
  })

  it.each([null, undefined, 'text', 42, {}, { skills_match: 'nope' }])('returns null for %j', (explanation) => {
    expect(skillBreakdown(explanation)).toBeNull()
  })

  it('ignores non-string entries in the lists', () => {
    const result = skillBreakdown({ skills_match: { matched_required_skills: ['Python', 3, null] } })
    expect(result?.matchedRequired).toEqual(['Python'])
    expect(result?.missingRequired).toEqual([])
  })

  it('writes one sentence about experience, only when it has the numbers', () => {
    expect(experienceNote(EXPLANATION)).toBe('Your resume shows 5 years of experience; the job asks for 3.')
    expect(experienceNote({ experience_match: { resume_years_experience: 1, job_min_years_required: 0 } })).toBe(
      'Your resume shows 1 year of experience; the job asks for 0.',
    )
    expect(experienceNote({ experience_match: {} })).toBeNull()
    expect(experienceNote(null)).toBeNull()
  })

  it('previews a skills comparison, ignoring case and spacing', () => {
    expect(previewSkills(['python', ' FastAPI '], ['Python', 'fastapi', 'Kubernetes'])).toEqual({
      matched: ['Python', 'fastapi'],
      missing: ['Kubernetes'],
    })
  })
})
