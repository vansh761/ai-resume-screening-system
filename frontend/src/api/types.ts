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
