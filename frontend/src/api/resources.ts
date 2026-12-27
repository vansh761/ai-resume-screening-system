import { request } from './client'
import {
  parseApplication,
  parseJob,
  parsePage,
  parseResume,
  parseResumeDetail,
} from './parse'
import type { Application, Job, Page, Resume, ResumeDetail } from './types'

/** The server's largest allowed page. */
export const MAX_PAGE = 100

function pageQuery(limit: number): string {
  return `?limit=${limit}&offset=0`
}

export async function listMyResumes(limit = MAX_PAGE, signal?: AbortSignal): Promise<Page<Resume>> {
  return parsePage(await request<unknown>(`/resumes/${pageQuery(limit)}`, { signal }), parseResume)
}

export async function getResume(id: string, signal?: AbortSignal): Promise<ResumeDetail> {
  return parseResumeDetail(await request<unknown>(`/resumes/${encodeURIComponent(id)}`, { signal }))
}

export async function uploadResume(file: File, signal?: AbortSignal): Promise<ResumeDetail> {
  const form = new FormData()
  form.append('file', file)
  return parseResumeDetail(await request<unknown>('/resumes/upload', { method: 'POST', body: form, signal }))
}

export async function listJobs(limit = MAX_PAGE, signal?: AbortSignal): Promise<Page<Job>> {
  return parsePage(await request<unknown>(`/jobs/${pageQuery(limit)}`, { signal }), parseJob)
}

export async function getJob(id: string, signal?: AbortSignal): Promise<Job> {
  return parseJob(await request<unknown>(`/jobs/${encodeURIComponent(id)}`, { signal }))
}

export async function listMyApplications(limit = MAX_PAGE, signal?: AbortSignal): Promise<Page<Application>> {
  return parsePage(await request<unknown>(`/applications/mine${pageQuery(limit)}`, { signal }), parseApplication)
}

export async function applyToJob(jobId: string, resumeId: string): Promise<Application> {
  return parseApplication(
    await request<unknown>('/applications/', { method: 'POST', body: { job_id: jobId, resume_id: resumeId } }),
  )
}
