export interface TaskEvent {
  type: 'task_status' | 'final'
  task_id: string
  session_id: string
  status: string
  message?: string
  node?: string
  action?: string
  detail?: string
  answer?: string
  intent?: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  time: string
}
