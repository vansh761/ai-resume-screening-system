import { describe, expect, it } from 'vitest'
import { destinationAfterSignIn, homePathFor } from './paths'

describe('homePathFor', () => {
  it('gives each role its own area', () => {
    expect(homePathFor('candidate')).toBe('/candidate')
    expect(homePathFor('recruiter')).toBe('/recruiter')
  })
})

describe('destinationAfterSignIn', () => {
  it('returns to the page the user was sent away from, with its query string', () => {
    const state = { from: { pathname: '/candidate/jobs', search: '?page=2' } }
    expect(destinationAfterSignIn(state, 'candidate')).toBe('/candidate/jobs?page=2')
  })

  it('goes home when there is nothing to return to', () => {
    expect(destinationAfterSignIn(null, 'recruiter')).toBe('/recruiter')
    expect(destinationAfterSignIn({}, 'recruiter')).toBe('/recruiter')
  })

  it("ignores a page from the other role's area", () => {
    expect(destinationAfterSignIn({ from: { pathname: '/recruiter' } }, 'candidate')).toBe('/candidate')
  })

  it.each(['//evil.example', 'https://evil.example/candidate', '/candidates-secret', '/'])(
    'refuses %s',
    (pathname) => {
      expect(destinationAfterSignIn({ from: { pathname } }, 'candidate')).toBe('/candidate')
    },
  )
})
