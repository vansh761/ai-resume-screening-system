import type { Application, Job, Resume, ResumeDetail, Score } from '../api/types'

// Shaped like the backend's Pydantic schemas (ResumeRead, JobRead, ApplicationRead, ScoreRead).

export function makeResume(overrides: Partial<Resume> = {}): Resume {
  return {
    id: 'resume-1',
    original_filename: 'cara-resume.pdf',
    file_type: 'pdf',
    processing_status: 'completed',
    created_at: '2026-03-01T10:00:00Z',
    ...overrides,
  }
}

export function makeResumeDetail(overrides: Partial<ResumeDetail> = {}): ResumeDetail {
  return {
    ...makeResume(),
    extracted_skills: ['python', 'fastapi'],
    years_experience: 5,
    education_level: 'bachelor',
    ...overrides,
  }
}

export function makeJob(overrides: Partial<Job> = {}): Job {
  return {
    id: 'job-1',
    title: 'Backend Engineer',
    description: 'Build and run backend services.',
    department: 'Engineering',
    location: 'Remote',
    min_experience_years: 3,
    min_education_level: 'bachelor',
    status: 'open',
    created_at: '2026-03-02T10:00:00Z',
    required_skills: ['Python', 'Kubernetes'],
    preferred_skills: ['Docker'],
    ...overrides,
  }
}

export const EXPLANATION = {
  weights_used: { skills_match: 0.3 },
  skills_match: {
    matched_required_skills: ['Python'],
    matched_preferred_skills: ['Docker'],
    missing_required_skills: ['Kubernetes'],
  },
  experience_match: { resume_years_experience: 5, job_min_years_required: 3 },
}

export function makeScore(overrides: Partial<Score> = {}): Score {
  return {
    skills_match_score: 50,
    experience_match_score: 100,
    education_match_score: 100,
    certification_score: 0,
    project_score: 20,
    ats_score: 60,
    resume_quality_score: 40,
    semantic_similarity_score: 70,
    overall_score: 71.5,
    explanation: EXPLANATION,
    ...overrides,
  }
}

export function makeApplication(overrides: Partial<Application> = {}): Application {
  return {
    id: 'app-1',
    job_id: 'job-1',
    resume_id: 'resume-1',
    status: 'applied',
    created_at: '2026-03-03T10:00:00Z',
    score: makeScore(),
    ...overrides,
  }
}

export function page<T>(items: T[]) {
  return { items, total: items.length, limit: 100, offset: 0 }
}
