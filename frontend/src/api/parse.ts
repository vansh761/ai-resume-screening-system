/**
 * Checks every response at the boundary. The types in types.ts are promises the compiler
 * cannot verify against a server; these parsers turn a mismatch into one clear error
 * instead of a blank screen or `undefined` deep inside a component.
 */
import { isRecord } from '../lib/guards'
import { ApiError } from './client'
import type {
  Application,
  ApplicationStatus,
  Job,
  JobStatus,
  Page,
  ProcessingStatus,
  Resume,
  ResumeDetail,
  Score,
} from './types'

export function unexpected(): ApiError {
  return new ApiError(0, 'The server sent a response this app does not understand.')
}

const PROCESSING_STATUSES: readonly ProcessingStatus[] = ['pending', 'completed', 'failed']
const JOB_STATUSES: readonly JobStatus[] = ['draft', 'open', 'closed', 'archived']
const APPLICATION_STATUSES: readonly ApplicationStatus[] = ['applied', 'under_review', 'shortlisted', 'rejected', 'hired']

function rec(value: unknown): Record<string, unknown> {
  if (isRecord(value)) return value
  throw unexpected()
}

function str(value: unknown): string {
  if (typeof value === 'string') return value
  throw unexpected()
}

function num(value: unknown): number {
  if (typeof value === 'number' && Number.isFinite(value)) return value
  throw unexpected()
}

function strOrNull(value: unknown): string | null {
  return value === null || value === undefined ? null : str(value)
}

function numOrNull(value: unknown): number | null {
  return value === null || value === undefined ? null : num(value)
}

function strList(value: unknown): string[] {
  if (value === undefined) return []
  if (Array.isArray(value) && value.every((item) => typeof item === 'string')) return value as string[]
  throw unexpected()
}

function oneOf<T extends string>(value: unknown, allowed: readonly T[]): T {
  if (typeof value === 'string') {
    const match = allowed.find((candidate) => candidate === value)
    if (match !== undefined) return match
  }
  throw unexpected()
}

export function parseResume(data: unknown): Resume {
  const r = rec(data)
  return {
    id: str(r.id),
    original_filename: str(r.original_filename),
    file_type: str(r.file_type),
    processing_status: oneOf(r.processing_status, PROCESSING_STATUSES),
    created_at: str(r.created_at),
  }
}

export function parseResumeDetail(data: unknown): ResumeDetail {
  const r = rec(data)
  return {
    ...parseResume(r),
    extracted_skills: strList(r.extracted_skills),
    years_experience: numOrNull(r.years_experience),
    education_level: strOrNull(r.education_level),
  }
}

export function parseJob(data: unknown): Job {
  const r = rec(data)
  return {
    id: str(r.id),
    title: str(r.title),
    description: str(r.description),
    department: strOrNull(r.department),
    location: strOrNull(r.location),
    min_experience_years: num(r.min_experience_years),
    min_education_level: strOrNull(r.min_education_level),
    status: oneOf(r.status, JOB_STATUSES),
    created_at: str(r.created_at),
    required_skills: strList(r.required_skills),
    preferred_skills: strList(r.preferred_skills),
  }
}

function parseScore(data: unknown): Score {
  const r = rec(data)
  return {
    skills_match_score: num(r.skills_match_score),
    experience_match_score: num(r.experience_match_score),
    education_match_score: num(r.education_match_score),
    certification_score: num(r.certification_score),
    project_score: num(r.project_score),
    ats_score: num(r.ats_score),
    resume_quality_score: num(r.resume_quality_score),
    semantic_similarity_score: num(r.semantic_similarity_score),
    overall_score: num(r.overall_score),
    explanation: r.explanation,
  }
}

export function parseApplication(data: unknown): Application {
  const r = rec(data)
  return {
    id: str(r.id),
    job_id: str(r.job_id),
    resume_id: str(r.resume_id),
    status: oneOf(r.status, APPLICATION_STATUSES),
    created_at: str(r.created_at),
    score: r.score === null || r.score === undefined ? null : parseScore(r.score),
  }
}

export function parsePage<T>(data: unknown, parseItem: (item: unknown) => T): Page<T> {
  const r = rec(data)
  if (!Array.isArray(r.items)) throw unexpected()
  return {
    items: r.items.map((item: unknown) => parseItem(item)),
    total: num(r.total),
    limit: num(r.limit),
    offset: num(r.offset),
  }
}
