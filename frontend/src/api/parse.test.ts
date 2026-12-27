import { describe, expect, it } from 'vitest'
import { parseApplication, parseJob, parsePage, parseResume, parseResumeDetail } from './parse'
import { makeApplication, makeJob, makeResumeDetail } from '../test/fixtures'

describe('response parsers', () => {
  it('accepts what the backend sends for a resume, ignoring extra fields', () => {
    const wire = { ...makeResumeDetail(), parsed_text: 'long text', has_parsed_text: true }
    expect(parseResumeDetail(wire)).toEqual(makeResumeDetail())
  })

  it('treats missing optional resume fields as empty', () => {
    const { extracted_skills: _skills, years_experience: _years, education_level: _level, ...bare } = makeResumeDetail()
    expect(parseResumeDetail(bare)).toMatchObject({ extracted_skills: [], years_experience: null, education_level: null })
  })

  it('rejects a status it does not know', () => {
    expect(() => parseResume({ ...makeResumeDetail(), processing_status: 'exploded' })).toThrowError(
      expect.objectContaining({ status: 0, message: expect.stringContaining('does not understand') }),
    )
  })

  it('accepts a job with null optional fields and rejects one missing its title', () => {
    expect(parseJob(makeJob({ department: null, location: null, min_education_level: null }))).toMatchObject({ department: null })
    const { title: _title, ...untitled } = makeJob()
    expect(() => parseJob(untitled)).toThrow()
  })

  it('accepts an application with and without a score', () => {
    expect(parseApplication(makeApplication()).score?.overall_score).toBe(71.5)
    expect(parseApplication(makeApplication({ score: null })).score).toBeNull()
  })

  it('rejects a score with a non-numeric field', () => {
    const bad = { ...makeApplication(), score: { ...makeApplication().score, overall_score: '71.5' } }
    expect(() => parseApplication(bad)).toThrow()
  })

  it('parses a page and rejects a malformed envelope', () => {
    const wire = { items: [makeJob()], total: 1, limit: 100, offset: 0 }
    expect(parsePage(wire, parseJob).items).toHaveLength(1)
    expect(() => parsePage({ items: 'no', total: 0, limit: 1, offset: 0 }, parseJob)).toThrow()
    expect(() => parsePage({ items: [], total: '0', limit: 1, offset: 0 }, parseJob)).toThrow()
    expect(() => parsePage(null, parseJob)).toThrow()
  })
})
