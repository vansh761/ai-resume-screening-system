export type Role = 'candidate' | 'recruiter'

export interface User {
  id: string
  email: string
  full_name: string
  role: Role
}

export interface SignupInput {
  email: string
  password: string
  full_name: string
  role: Role
}

export type ProcessingStatus = 'pending' | 'completed' | 'failed'
export type JobStatus = 'draft' | 'open' | 'closed' | 'archived'
export type ApplicationStatus = 'applied' | 'under_review' | 'shortlisted' | 'rejected' | 'hired'

/** Every list endpoint answers with this envelope. */
export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export interface Resume {
  id: string
  original_filename: string
  file_type: string
  processing_status: ProcessingStatus
  created_at: string
}

export interface ResumeDetail extends Resume {
  extracted_skills: string[]
  years_experience: number | null
  education_level: string | null
}

export interface Job {
  id: string
  title: string
  description: string
  department: string | null
  location: string | null
  min_experience_years: number
  min_education_level: string | null
  status: JobStatus
  created_at: string
  required_skills: string[]
  preferred_skills: string[]
}

export interface Score {
  skills_match_score: number
  experience_match_score: number
  education_match_score: number
  certification_score: number
  project_score: number
  ats_score: number
  resume_quality_score: number
  semantic_similarity_score: number
  overall_score: number
  /** Free-form JSON written by the scoring engine; read it through the helpers in lib/scoring.ts. */
  explanation: unknown
}

export interface Application {
  id: string
  job_id: string
  resume_id: string
  status: ApplicationStatus
  created_at: string
  score: Score | null
}
