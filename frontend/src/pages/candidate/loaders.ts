import { MAX_PAGE, listJobs, listMyApplications, listMyResumes } from '../../api/resources'

// Module-level, so each has a stable identity for useLoad.
export const loadResumes = (signal: AbortSignal) => listMyResumes(MAX_PAGE, signal)
export const loadJobs = (signal: AbortSignal) => listJobs(MAX_PAGE, signal)
export const loadApplications = (signal: AbortSignal) => listMyApplications(MAX_PAGE, signal)
