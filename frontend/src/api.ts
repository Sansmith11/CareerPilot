import type { Application, InterviewPreparation, Job, Match, Resume, User } from './types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')
const TOKEN_KEY = 'careerpilot.access_token'

export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const saveToken = (token: string) => localStorage.setItem(TOKEN_KEY, token)
export const clearToken = () => localStorage.removeItem(TOKEN_KEY)

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (response.status === 401) {
    clearToken()
    window.dispatchEvent(new Event('careerpilot:unauthorized'))
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === 'string' ? body.detail : `Request failed (${response.status})`
    throw new Error(detail)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) })

export const api = {
  me: () => request<User>('/auth/me'),
  register: (email: string, password: string) => request<User>('/auth/register', json('POST', { email, password })),
  login: async (email: string, password: string) => {
    const form = new URLSearchParams({ username: email, password })
    const response = await fetch(`${API_BASE}/auth/token`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: form })
    const body = await response.json().catch(() => null)
    if (!response.ok) throw new Error(body?.detail || 'Could not sign in')
    saveToken(body.access_token as string)
  },
  resumes: () => request<Resume[]>('/resume'),
  uploadResume: async (file: File) => {
    const data = new FormData(); data.append('file', file)
    return request<Resume>('/resume/upload', { method: 'POST', body: data })
  },
  deleteResume: (id: number) => request<void>(`/resume/${id}`, { method: 'DELETE' }),
  jobs: () => request<Job[]>('/jobs'),
  createJob: (job: { title: string; company: string; location: string; description: string }) => request<Job & { job_id?: number }>('/analysis/job-description', json('POST', job)),
  updateJob: (id: number, patch: Partial<Job>) => request<Job>(`/jobs/${id}`, json('PATCH', patch)),
  deleteJob: (id: number) => request<void>(`/jobs/${id}`, { method: 'DELETE' }),
  match: (resume_id: number, job_id: number) => request<Match>('/analysis/match', json('POST', { resume_id, job_id })),
  applications: () => request<Application[]>('/applications'),
  createApplication: (job_id: number) => request<Application>('/applications', json('POST', { job_id, status: 'Saved' })),
  updateApplication: (id: number, patch: Partial<Application>) => request<Application>(`/applications/${id}`, json('PATCH', patch)),
  deleteApplication: (id: number) => request<void>(`/applications/${id}`, { method: 'DELETE' }),
  generateDocument: (kind: 'resume' | 'cover-letter', resume_id: number, job_id: number, format: 'pdf' | 'docx') =>
    request<{ document_id: number; filename: string; download_url: string; provider: string; source_policy: string }>(`/ai/generate-${kind}`, json('POST', { resume_id, job_id, format })),
  interview: (resume_id: number, job_id: number, count = 8) => request<InterviewPreparation>('/ai/interview-preparation', json('POST', { resume_id, job_id, count })),
  download: async (url: string, filename: string) => {
    const normalizedPath = url.startsWith('/api/') ? url.slice(4) : url
    const response = await fetch(`${API_BASE}${normalizedPath}`, { headers: { Authorization: `Bearer ${getToken()}` } })
    if (!response.ok) throw new Error(`Download failed (${response.status})`)
    const blob = await response.blob(); const objectUrl = URL.createObjectURL(blob)
    const anchor = document.createElement('a'); anchor.href = objectUrl; anchor.download = filename; anchor.click()
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
  },
  runAgent: (payload: { request: string; resume_id?: number; job_id?: number }) =>
    request<{ thread_id: string; status: string; intent?: string; errors: string[]; history: { agent: string; status: string; detail: string }[]; result: Record<string, unknown> }>('/agents/run', json('POST', payload)),
}
