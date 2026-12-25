import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import type { User } from '../api/types'
import type { AuthContextValue } from '../auth/auth-context'
import { authValue } from '../test/auth-value'
import { WithAuth } from '../test/WithAuth'
import { Login } from './Login'

type LoginFn = AuthContextValue['login']

const cara: User = { id: '1', email: 'cara@example.com', full_name: 'Cara', role: 'candidate' }

function setup(login: LoginFn) {
  render(
    <MemoryRouter>
      <WithAuth value={authValue({ status: 'signedOut' }, { login })}>
        <Login />
      </WithAuth>
    </MemoryRouter>,
  )
  return userEvent.setup()
}

async function fillAndSubmit(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('Email'), '  cara@example.com ')
  await user.type(screen.getByLabelText('Password'), 'hunter2hunter2')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
}

describe('Login page', () => {
  it('submits the trimmed email and the password', async () => {
    const login = vi.fn<LoginFn>().mockResolvedValue(cara)
    const user = setup(login)

    await fillAndSubmit(user)

    expect(login).toHaveBeenCalledWith('cara@example.com', 'hunter2hunter2')
  })

  it('shows the server message when the password is wrong, and lets the user try again', async () => {
    const login = vi.fn<LoginFn>().mockRejectedValue(new ApiError(401, 'Incorrect email or password.'))
    const user = setup(login)

    await fillAndSubmit(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect email or password.')
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled()
  })

  it('shows validation messages next to the field they belong to', async () => {
    const login = vi.fn<LoginFn>().mockRejectedValue(
      new ApiError(422, 'Please check the highlighted fields.', {
        fieldErrors: { email: 'value is not a valid email address' },
      }),
    )
    const user = setup(login)

    await fillAndSubmit(user)

    expect(await screen.findByText('value is not a valid email address')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true')
  })

  it('shows a rate-limit message as it came from the server', async () => {
    const login = vi
      .fn<LoginFn>()
      .mockRejectedValue(new ApiError(429, 'Too many requests. Try again in 30 seconds.', { retryAfterSeconds: 30 }))
    const user = setup(login)

    await fillAndSubmit(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('Try again in 30 seconds')
  })
})
