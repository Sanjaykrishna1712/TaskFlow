import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { useAuth } from '../context/AuthContext'
import { readableError } from '../services/api'
import { TasksPage } from '../pages/TasksPage'
import { TaskDetailsPage } from '../pages/TaskDetailsPage'

function AuthShell({ children, eyebrow, title, subtitle }: { children: ReactNode; eyebrow: string; title: string; subtitle: string }) {
  return <main className="auth-layout"><section className="auth-visual"><Link to="/" className="brand"><span className="brand-mark">t</span> taskflow</Link><div className="visual-copy"><span className="eyebrow">A little more clarity</span><h1>Make room for<br /><em>what matters.</em></h1><p>A calm place to collect your tasks, keep your focus, and move forward one step at a time.</p></div><div className="visual-foot"><span className="orbit orbit-one" /><span className="orbit orbit-two" /><span className="visual-note">Your day, in good hands.</span></div></section><section className="auth-panel"><div className="auth-card"><div className="mobile-brand"><span className="brand-mark">t</span> taskflow</div><span className="eyebrow">{eyebrow}</span><h2>{title}</h2><p className="auth-subtitle">{subtitle}</p>{children}</div><p className="auth-legal">A more thoughtful way to get things done.</p></section></main>
}

function LoginPage() {
  const { login, user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  if (user) return <Navigate to="/tasks" replace />
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setBusy(true)
    try { await login(email, password); navigate((location.state as { from?: string } | null)?.from ?? '/tasks', { replace: true }) }
    catch (reason) { setError(readableError(reason)) }
    finally { setBusy(false) }
  }
  return <AuthShell eyebrow="Welcome back" title="Good to see you." subtitle="Sign in to pick up right where you left off."><form className="auth-form" onSubmit={submit}>
    {error && <div role="alert" className="alert"><span>!</span>{error}</div>}
    <label>Email address<input type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" /></label>
    <label>Password<input type="password" autoComplete="current-password" required minLength={12} value={password} onChange={e => setPassword(e.target.value)} placeholder="At least 12 characters" /></label>
    <button className="primary-button full-button" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'} <span>→</span></button>
  </form><p className="auth-switch">New to TaskFlow? <Link to="/register">Create an account</Link></p></AuthShell>
}

function RegisterPage() {
  const { register, user } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  if (user) return <Navigate to="/tasks" replace />
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setBusy(true)
    try { await register(name, email, password); navigate('/tasks', { replace: true }) }
    catch (reason) { setError(readableError(reason)) }
    finally { setBusy(false) }
  }
  return <AuthShell eyebrow="Start fresh" title="Your next step starts here." subtitle="Create your account and make space for the work ahead."><form className="auth-form" onSubmit={submit}>
    {error && <div role="alert" className="alert"><span>!</span>{error}</div>}
    <label>Your name<input autoComplete="name" required minLength={1} maxLength={100} value={name} onChange={e => setName(e.target.value)} placeholder="Krishna" /></label>
    <label>Email address<input type="email" autoComplete="email" required maxLength={254} value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" /></label>
    <label>Password<input type="password" autoComplete="new-password" required minLength={12} maxLength={128} value={password} onChange={e => setPassword(e.target.value)} placeholder="At least 12 characters" /><small>Use at least 12 characters.</small></label>
    <button className="primary-button full-button" disabled={busy}>{busy ? 'Creating account…' : 'Create account'} <span>→</span></button>
  </form><p className="auth-switch">Already have an account? <Link to="/login">Sign in</Link></p></AuthShell>
}

function SiteHeader() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  return <header className="topbar"><Link to="/tasks" className="brand"><span className="brand-mark">t</span> taskflow</Link><div className="topbar-right"><span className="welcome">A good day to make progress.</span><span className="avatar" aria-label={user?.name}>{user?.name?.slice(0, 1).toUpperCase()}</span><button className="quiet-button" onClick={() => { logout(); navigate('/login', { replace: true }) }}>Log out</button></div></header>
}

function Workspace() {
  return <div className="workspace"><SiteHeader /><Routes><Route path="tasks" element={<TasksPage />} /><Route path="tasks/:taskId" element={<TaskDetailsPage />} /><Route path="*" element={<Navigate to="/tasks" replace />} /></Routes><footer className="workspace-footer">One thing at a time. You’re doing just fine.</footer></div>
}

export function App() {
  const { user } = useAuth()
  return <Routes><Route path="/login" element={<LoginPage />} /><Route path="/register" element={<RegisterPage />} /><Route path="/" element={user ? <Navigate to="/tasks" replace /> : <Navigate to="/login" replace />} /><Route path="/*" element={user ? <Workspace /> : <Navigate to="/login" replace />} /></Routes>
}
