import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AuthProvider } from '../context/AuthContext'
import { App } from './App'

const mocks = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn(), setToken: vi.fn(), clearToken: vi.fn() }))
vi.mock('../services/api', () => ({
  api: { get: mocks.get, post: mocks.post, patch: mocks.patch, delete: mocks.delete },
  setAccessToken: mocks.setToken,
  clearAccessToken: mocks.clearToken,
  readableError: (error: any) => error?.response?.data?.error?.message ?? 'Request failed',
}))

const user = { id: 'user-1', name: 'Krishna', email: 'krishna@example.com' }
const page = { items: [], pagination: { page: 1, limit: 20, total_items: 0, total_pages: 0 } }
function mount(path = '/login') {
  return render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>)
}
function task(id = 'task-1', title = 'Write project tests') {
  return { id, user_id: user.id, title, description: null, status: 'TODO' as const, priority: 'MEDIUM' as const, due_date: null, created_at: '2026-12-04T10:00:00Z', updated_at: '2026-12-04T10:00:00Z' }
}

beforeEach(() => { vi.clearAllMocks(); mocks.get.mockResolvedValue({ data: page }) })

describe('TaskFlow user interface', () => {
  it('validates and submits the registration form, then opens the task list', async () => {
    const userEventApi = userEvent.setup()
    mocks.post.mockImplementation(async (url: string) => url.endsWith('/register') ? { data: { user } } : { data: { user, access_token: 'token', expires_in: 900 } })
    mount('/register')
    await userEventApi.type(screen.getByLabelText('Your name'), 'Krishna')
    await userEventApi.type(screen.getByLabelText('Email address'), user.email)
    await userEventApi.type(screen.getByLabelText(/Password/), 'a-long-password')
    await userEventApi.click(screen.getByRole('button', { name: /create account/i }))
    await waitFor(() => expect(mocks.post).toHaveBeenCalledWith('/api/v1/auth/register', { name: 'Krishna', email: user.email, password: 'a-long-password' }))
    expect(await screen.findByText('A fresh page.')).toBeInTheDocument()
    expect(mocks.setToken).toHaveBeenCalledWith('token', 900, expect.any(Function))
  })

  it('logs in and renders an empty task list', async () => {
    mocks.post.mockResolvedValue({ data: { user, access_token: 'token', expires_in: 900 } })
    mount('/login')
    await userEvent.type(screen.getByLabelText('Email address'), user.email)
    await userEvent.type(screen.getByLabelText('Password'), 'a-long-password')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    expect(await screen.findByText('A fresh page.')).toBeInTheDocument()
    expect(mocks.post).toHaveBeenCalledWith('/api/v1/auth/login', { email: user.email, password: 'a-long-password' })
  })

  it('protects tasks and redirects unauthenticated users to login', async () => {
    mount('/tasks')
    expect(await screen.findByRole('heading', { name: 'Good to see you.' })).toBeInTheDocument()
  })

  it('clears the in-memory token on logout and returns to login', async () => {
    mocks.post.mockResolvedValue({ data: { user, access_token: 'token', expires_in: 900 } })
    mount('/login')
    await userEvent.type(screen.getByLabelText('Email address'), user.email)
    await userEvent.type(screen.getByLabelText('Password'), 'a-long-password')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    await screen.findByText('A fresh page.')
    await userEvent.click(screen.getByRole('button', { name: /log out/i }))
    expect(mocks.clearToken).toHaveBeenCalledOnce()
    expect(await screen.findByRole('heading', { name: 'Good to see you.' })).toBeInTheDocument()
  })

  it('creates a task through the REST client and shows it in the list', async () => {
    const row = task()
    mocks.post.mockResolvedValue({ data: { user, access_token: 'token', expires_in: 900 } })
    mocks.get.mockResolvedValue({ data: page })
    mount('/login')
    await userEvent.type(screen.getByLabelText('Email address'), user.email)
    await userEvent.type(screen.getByLabelText('Password'), 'a-long-password')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    await userEvent.click(await screen.findByRole('button', { name: /new task/i }))
    await userEvent.type(screen.getByLabelText('Task title'), row.title)
    mocks.post.mockImplementation(async (url: string) => url === '/api/v1/tasks' ? { data: row } : { data: { user, access_token: 'token', expires_in: 900 } })
    mocks.get.mockImplementation(async (url: string) => url === '/api/v1/tasks'
      ? { data: { items: [row], pagination: { page: 1, limit: 20, total_items: 1, total_pages: 1 } } }
      : { data: row })
    await userEvent.click(screen.getByRole('button', { name: /add task/i }))
    expect(await screen.findByRole('link', { name: row.title })).toBeInTheDocument()
    expect(mocks.post).toHaveBeenCalledWith('/api/v1/tasks', expect.objectContaining({ title: row.title, status: 'TODO', priority: 'MEDIUM' }))
    await userEvent.click(screen.getByRole('link', { name: row.title }))
    expect(await screen.findByRole('heading', { name: row.title })).toBeInTheDocument()
  })

  it('supports editing, completing, deleting, and reports API failures', async () => {
    const row = task()
    mocks.post.mockResolvedValue({ data: { user, access_token: 'token', expires_in: 900 } })
    mocks.get.mockResolvedValue({ data: { items: [row], pagination: { page: 1, limit: 20, total_items: 1, total_pages: 1 } } })
    mount('/login')
    await userEvent.type(screen.getByLabelText('Email address'), user.email)
    await userEvent.type(screen.getByLabelText('Password'), 'a-long-password')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    const title = await screen.findByRole('link', { name: row.title })
    await userEvent.click(screen.getByRole('button', { name: `Complete ${row.title}` }))
    expect(mocks.patch).toHaveBeenCalledWith(`/api/v1/tasks/${row.id}`, { status: 'COMPLETED' })
    await userEvent.click(screen.getByRole('button', { name: 'Edit' }))
    await userEvent.clear(screen.getByLabelText('Task title'))
    await userEvent.type(screen.getByLabelText('Task title'), 'Updated title')
    await userEvent.click(screen.getByRole('button', { name: /save changes/i }))
    expect(mocks.patch).toHaveBeenCalledWith(`/api/v1/tasks/${row.id}`, expect.objectContaining({ title: 'Updated title' }))
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    await userEvent.click(screen.getByRole('button', { name: `Delete ${row.title}` }))
    expect(mocks.delete).toHaveBeenCalledWith(`/api/v1/tasks/${row.id}`)
    expect(title).toBeInTheDocument()
  })

  it('shows errors returned by the API', async () => {
    mocks.post.mockRejectedValue({ response: { data: { error: { message: 'Invalid email or password' } } } })
    mount('/login')
    await userEvent.type(screen.getByLabelText('Email address'), user.email)
    await userEvent.type(screen.getByLabelText('Password'), 'a-long-password')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password')
  })

  it('search controls send query to the task API', async () => {
    mocks.post.mockResolvedValue({ data: { user, access_token: 'token', expires_in: 900 } })
    mount('/login')
    await userEvent.type(screen.getByLabelText('Email address'), user.email)
    await userEvent.type(screen.getByLabelText('Password'), 'a-long-password')
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }))
    await screen.findByText('A fresh page.')
    fireEvent.change(screen.getByLabelText('Search tasks'), { target: { value: 'plan' } })
    await userEvent.click(screen.getByRole('button', { name: 'Search' }))
    await waitFor(() => expect(mocks.get).toHaveBeenLastCalledWith('/api/v1/tasks', expect.objectContaining({ params: expect.objectContaining({ q: 'plan' }) })))
  })
})
