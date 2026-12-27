import { isRecord } from './guards'
import type { Score } from '../api/types'

export type FactorKey =
  | 'skills_match_score'
  | 'semantic_similarity_score'
  | 'experience_match_score'
  | 'education_match_score'
  | 'ats_score'
  | 'resume_quality_score'
  | 'certification_score'
  | 'project_score'

export const SCORE_FACTORS: readonly { key: FactorKey; label: string; hint: string }[] = [
  { key: 'skills_match_score', label: 'Skills match', hint: "The job's skills that your resume mentions" },
  { key: 'semantic_similarity_score', label: 'Relevance', hint: 'How closely the wording of your resume fits the job description' },
  { key: 'experience_match_score', label: 'Experience', hint: 'Your years of experience against what the job asks for' },
  { key: 'education_match_score', label: 'Education', hint: "Your highest education level against the job's requirement" },
  { key: 'ats_score', label: 'Readability', hint: 'How easily automated systems can read the structure of your resume' },
  { key: 'resume_quality_score', label: 'Resume quality', hint: 'Length and use of bullet points' },
  { key: 'certification_score', label: 'Certifications', hint: 'Certification keywords found' },
  { key: 'project_score', label: 'Projects', hint: 'Project keywords found' },
]

export interface SkillBreakdown {
  matchedRequired: string[]
  matchedPreferred: string[]
  missingRequired: string[]
}

function stringList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : []
}

/** Reads the skills block of a stored explanation. Null when the score has none. */
export function skillBreakdown(explanation: unknown): SkillBreakdown | null {
  if (!isRecord(explanation)) return null
  const block = explanation.skills_match
  if (!isRecord(block)) return null
  return {
    matchedRequired: stringList(block.matched_required_skills),
    matchedPreferred: stringList(block.matched_preferred_skills),
    missingRequired: stringList(block.missing_required_skills),
  }
}

/** One plain sentence about experience, when the explanation has the numbers. */
export function experienceNote(explanation: unknown): string | null {
  if (!isRecord(explanation)) return null
  const block = explanation.experience_match
  if (!isRecord(block)) return null
  const have = block.resume_years_experience
  const need = block.job_min_years_required
  if (typeof have !== 'number' || typeof need !== 'number') return null
  return `Your resume shows ${have} ${have === 1 ? 'year' : 'years'} of experience; the job asks for ${need}.`
}

export function factorValue(score: Score, key: FactorKey): number {
  return score[key]
}

export interface SkillPreview {
  matched: string[]
  missing: string[]
}

/** A quick, client-side comparison before applying. The official score is the server's. */
export function previewSkills(resumeSkills: readonly string[], required: readonly string[]): SkillPreview {
  const have = new Set(resumeSkills.map((skill) => skill.trim().toLowerCase()))
  const matched: string[] = []
  const missing: string[] = []
  for (const skill of required) {
    if (have.has(skill.trim().toLowerCase())) matched.push(skill)
    else missing.push(skill)
  }
  return { matched, missing }
}
