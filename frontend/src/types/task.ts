export type TaskStatus = 'TODO' | 'IN_PROGRESS' | 'COMPLETED'
export type TaskPriority = 'LOW' | 'MEDIUM' | 'HIGH'

export interface Task {
  id: string
  user_id: string
  title: string
  description: string | null
  status: TaskStatus
  priority: TaskPriority
  due_date: string | null
  created_at: string
  updated_at: string
}

export interface TaskPage {
  items: Task[]
  pagination: { page: number; limit: number; total_items: number; total_pages: number }
}

export interface TaskFilters {
  q?: string
  status?: TaskStatus | ''
  priority?: TaskPriority | ''
  due_after?: string
  due_before?: string
  page?: number
  limit?: number
  sort?: string
  order?: 'asc' | 'desc'
}
