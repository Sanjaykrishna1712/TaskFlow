import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, readableError } from '../services/api'
import type { Task } from '../types/task'

export function TaskDetailsPage() {
  const { taskId } = useParams()
  const navigate = useNavigate()
  const [task, setTask] = useState<Task | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { let live = true; api.get<Task>(`/api/v1/tasks/${taskId}`).then(r => { if (live) setTask(r.data) }).catch(e => { if (live) setError(readableError(e)) }); return () => { live = false } }, [taskId])
  if (error) return <main className="main-content"><Link className="back-link" to="/tasks">← Back to tasks</Link><div className="alert page-alert" role="alert">{error}</div></main>
  if (!task) return <main className="main-content"><div className="loading-state"><span className="spinner" />Loading task…</div></main>
  return <main className="main-content details-page"><Link className="back-link" to="/tasks">← All tasks</Link><section className="detail-card"><span className="eyebrow">TASK DETAILS</span><div className="detail-title-row"><h1>{task.title}</h1><span className={`priority priority-${task.priority.toLowerCase()}`}><i />{task.priority.toLowerCase()} priority</span></div>{task.description && <p className="detail-description">{task.description}</p>}<dl className="detail-grid"><div><dt>Status</dt><dd>{task.status.replace('_', ' ').toLowerCase()}</dd></div><div><dt>Due date</dt><dd>{task.due_date ?? 'Not set'}</dd></div><div><dt>Created</dt><dd>{new Date(task.created_at).toLocaleString()}</dd></div><div><dt>Last updated</dt><dd>{new Date(task.updated_at).toLocaleString()}</dd></div></dl><button className="secondary-button" onClick={() => navigate('/tasks')}>Back to your list</button></section></main>
}
