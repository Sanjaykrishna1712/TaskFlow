import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, readableError } from '../services/api'
import type { Task, TaskFilters, TaskPage, TaskPriority, TaskStatus } from '../types/task'

const emptyFilters: TaskFilters = { page: 1, limit: 20, sort: 'created_at', order: 'desc' }

function TaskDialog({ initial, onClose, onSaved }: { initial?: Task; onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState(initial?.title ?? '')
  const [description, setDescription] = useState(initial?.description ?? '')
  const [status, setStatus] = useState<TaskStatus>(initial?.status ?? 'TODO')
  const [priority, setPriority] = useState<TaskPriority>(initial?.priority ?? 'MEDIUM')
  const [dueDate, setDueDate] = useState(initial?.due_date ?? '')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setBusy(true)
    const payload = { title: title.trim(), description: description.trim() || null, status, priority, due_date: dueDate || null }
    try {
      if (initial) await api.patch(`/api/v1/tasks/${initial.id}`, payload)
      else await api.post('/api/v1/tasks', payload)
      onSaved(); onClose()
    } catch (reason) { setError(readableError(reason)) }
    finally { setBusy(false) }
  }
  return <div className="modal-backdrop" role="presentation" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}><section className="task-modal" role="dialog" aria-modal="true" aria-labelledby="task-dialog-title"><div className="modal-heading"><div><span className="eyebrow">{initial ? 'A little adjustment' : 'Get it out of your head'}</span><h2 id="task-dialog-title">{initial ? 'Edit task' : 'Create a task'}</h2></div><button className="icon-button" aria-label="Close" onClick={onClose}>×</button></div><form onSubmit={submit} className="task-form">
    {error && <div role="alert" className="alert"><span>!</span>{error}</div>}
    <label>Task title<input autoFocus required maxLength={120} value={title} onChange={e => setTitle(e.target.value)} placeholder="What needs doing?" /></label>
    <label>Description <span className="optional">Optional</span><textarea rows={3} value={description} onChange={e => setDescription(e.target.value)} placeholder="Add a few helpful details…" /></label>
    <div className="form-row"><label>Priority<select value={priority} onChange={e => setPriority(e.target.value as TaskPriority)}><option value="LOW">Low</option><option value="MEDIUM">Medium</option><option value="HIGH">High</option></select></label><label>Status<select value={status} onChange={e => setStatus(e.target.value as TaskStatus)}><option value="TODO">To do</option><option value="IN_PROGRESS">In progress</option><option value="COMPLETED">Completed</option></select></label></div>
    <label>Due date <span className="optional">Optional</span><input type="date" value={dueDate} onChange={e => setDueDate(e.target.value)} /></label>
    <div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button" disabled={busy || !title.trim()}>{busy ? 'Saving…' : initial ? 'Save changes' : 'Add task'}</button></div>
  </form></section></div>
}

function priorityClass(priority: TaskPriority) { return `priority priority-${priority.toLowerCase()}` }
function statusLabel(status: TaskStatus) { return status === 'TODO' ? 'To do' : status === 'IN_PROGRESS' ? 'In progress' : 'Completed' }
function formatDate(value: string | null) { return value ? new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(new Date(`${value}T12:00:00`)) : 'No due date' }

export function TasksPage() {
  const [data, setData] = useState<TaskPage | null>(null)
  const [filters, setFilters] = useState<TaskFilters>(emptyFilters)
  const [searchDraft, setSearchDraft] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [dialog, setDialog] = useState<Task | 'new' | null>(null)
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try { const response = await api.get<TaskPage>('/api/v1/tasks', { params: filters }); setData(response.data) }
    catch (reason) { setError(readableError(reason)) }
    finally { setLoading(false) }
  }, [filters])
  useEffect(() => { void load() }, [load])
  const setFilter = (key: keyof TaskFilters, value: string) => setFilters(current => ({ ...current, [key]: value || undefined, page: 1 }))
  const counts = useMemo(() => ({ total: data?.pagination.total_items ?? 0, complete: data?.items.filter(t => t.status === 'COMPLETED').length ?? 0 }), [data])
  async function changeStatus(task: Task) {
    const status = task.status === 'COMPLETED' ? 'TODO' : 'COMPLETED'
    try { await api.patch(`/api/v1/tasks/${task.id}`, { status }); setNotice(status === 'COMPLETED' ? 'Task marked complete.' : 'Task moved back to To do.'); await load() }
    catch (reason) { setError(readableError(reason)) }
  }
  async function deleteTask(task: Task) {
    if (!window.confirm(`Delete “${task.title}”? This cannot be undone.`)) return
    try { await api.delete(`/api/v1/tasks/${task.id}`); setNotice('Task deleted.'); await load() }
    catch (reason) { setError(readableError(reason)) }
  }
  return <main className="main-content"><div className="page-intro"><div><span className="eyebrow">YOUR SPACE</span><h1>Tasks, <em>in flow.</em></h1><p>A clear list is a kind thing to give your future self.</p></div><button className="primary-button add-button" onClick={() => setDialog('new')}><span className="plus">+</span> New task</button></div>
    <div className="summary-row"><div className="summary-card"><span className="summary-icon lavender">◷</span><div><strong>{counts.total}</strong><span>tasks in view</span></div></div><div className="summary-card"><span className="summary-icon mint">✓</span><div><strong>{counts.complete}</strong><span>completed on this page</span></div></div><div className="soft-note"><span>✦</span> Small steps still move you forward.</div></div>
    <section className="tasks-panel"><div className="panel-heading"><div><h2>Your tasks</h2><span className="result-count">{data?.pagination.total_items ?? '—'} {data?.pagination.total_items === 1 ? 'item' : 'items'}</span></div><label className="search-box"><span aria-hidden="true">⌕</span><input aria-label="Search tasks" placeholder="Find a task…" value={searchDraft} onChange={e => setSearchDraft(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') setFilter('q', searchDraft) }} /><button aria-label="Search" onClick={() => setFilter('q', searchDraft)}>↵</button></label></div>
      <div className="filter-row"><label><span>Status</span><select aria-label="Filter by status" value={filters.status ?? ''} onChange={e => setFilter('status', e.target.value)}><option value="">All status</option><option value="TODO">To do</option><option value="IN_PROGRESS">In progress</option><option value="COMPLETED">Completed</option></select></label><label><span>Priority</span><select aria-label="Filter by priority" value={filters.priority ?? ''} onChange={e => setFilter('priority', e.target.value)}><option value="">All priority</option><option value="LOW">Low</option><option value="MEDIUM">Medium</option><option value="HIGH">High</option></select></label><label><span>Due after</span><input aria-label="Due after" type="date" value={filters.due_after ?? ''} onChange={e => setFilter('due_after', e.target.value)} /></label><label><span>Due before</span><input aria-label="Due before" type="date" value={filters.due_before ?? ''} onChange={e => setFilter('due_before', e.target.value)} /></label><label className="sort-label"><span>Sort</span><select aria-label="Sort tasks" value={`${filters.sort}:${filters.order}`} onChange={e => { const [sort, order] = e.target.value.split(':'); setFilters(current => ({ ...current, sort, order: order as 'asc' | 'desc', page: 1 })) }}><option value="created_at:desc">Newest first</option><option value="created_at:asc">Oldest first</option><option value="due_date:asc">Due date</option><option value="title:asc">Title A–Z</option></select></label></div>
      {notice && <div className="success-note" role="status">{notice}<button aria-label="Dismiss" onClick={() => setNotice('')}>×</button></div>}{error && <div className="alert page-alert" role="alert"><span>!</span>{error}<button onClick={() => void load()}>Try again</button></div>}
      {loading ? <div className="loading-state"><span className="spinner" />Loading your tasks…</div> : !error && data?.items.length === 0 ? <div className="empty-state"><div className="empty-art"><span>✓</span><i>✦</i></div><h3>{filters.q || filters.status || filters.priority ? 'Nothing matches just yet.' : 'A fresh page.'}</h3><p>{filters.q || filters.status || filters.priority ? 'Try changing your search or filters.' : 'Add your first task and give your day a gentle direction.'}</p>{!filters.q && !filters.status && !filters.priority && <button className="primary-button" onClick={() => setDialog('new')}>Create a task</button>}</div> : !error && <div className="task-list">{data?.items.map(task => <article className={`task-row ${task.status === 'COMPLETED' ? 'task-complete' : ''}`} key={task.id}><button className={`task-check ${task.status === 'COMPLETED' ? 'checked' : ''}`} aria-label={task.status === 'COMPLETED' ? `Reopen ${task.title}` : `Complete ${task.title}`} onClick={() => void changeStatus(task)}>{task.status === 'COMPLETED' ? '✓' : ''}</button><div className="task-copy"><Link to={`/tasks/${task.id}`} className="task-title">{task.title}</Link>{task.description && <p>{task.description}</p>}<div className="task-meta"><span className={priorityClass(task.priority)}><i />{task.priority.toLowerCase()}</span><span className={`status-text status-${task.status.toLowerCase()}`}>{statusLabel(task.status)}</span>{task.due_date && <span className="due-date">◷ {formatDate(task.due_date)}</span>}</div></div><div className="task-actions"><button className="quiet-button" onClick={() => setDialog(task)}>Edit</button><button className="icon-button delete-button" aria-label={`Delete ${task.title}`} onClick={() => void deleteTask(task)}>×</button></div></article>)}</div>}
      {data && data.pagination.total_pages > 1 && <div className="pagination"><span>Page {data.pagination.page} of {data.pagination.total_pages}</span><div><button className="secondary-button" disabled={filters.page === 1} onClick={() => setFilters(f => ({ ...f, page: (f.page ?? 1) - 1 }))}>← Previous</button><button className="secondary-button" disabled={(filters.page ?? 1) >= data.pagination.total_pages} onClick={() => setFilters(f => ({ ...f, page: (f.page ?? 1) + 1 }))}>Next →</button></div></div>}
    </section>
    {dialog && <TaskDialog initial={dialog === 'new' ? undefined : dialog} onClose={() => setDialog(null)} onSaved={() => { setNotice(dialog === 'new' ? 'Task added to your list.' : 'Your changes have been saved.'); void load() }} />}
  </main>
}
