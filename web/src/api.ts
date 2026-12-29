// Thin API client. Every mutation returns the refreshed { project, view, drawings }
// payload (or an error with a human-readable message), so the UI never works from
// stale derived data.

export interface FullPayload {
  project: any
  view: any
  drawings: any
  drawingGroups?: any
  detail?: string
  id?: string
}

export class ApiError extends Error {
  status: number
  kind: string
  constructor(status: number, message: string, kind = 'error') {
    super(message)
    this.status = status
    this.kind = kind
  }
}

async function handle(res: Response): Promise<any> {
  const text = await res.text()
  let body: any = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = null
  }
  if (!res.ok) {
    throw new ApiError(res.status, body?.error || `Request failed (${res.status})`, body?.kind || 'error')
  }
  return body
}

async function get(path: string) {
  return handle(await fetch(path))
}

async function post(path: string, body?: any) {
  return handle(
    await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body ?? {}),
    }),
  )
}

export const api = {
  listProjects: () => get('/api/projects'),
  getProject: (pid: string): Promise<FullPayload> => get(`/api/projects/${pid}`),
  scene: (pid: string) => get(`/api/projects/${pid}/scene`),
  reset: (pid: string): Promise<FullPayload> => post(`/api/projects/${pid}/reset`),
  answer: (pid: string, qid: string, value: any, by: string, note: string): Promise<FullPayload> =>
    post(`/api/projects/${pid}/questions/${qid}/answer`, { value, by, note }),
  clearAnswer: (pid: string, qid: string): Promise<FullPayload> => post(`/api/projects/${pid}/questions/${qid}/clear`),
  confirmBasis: (pid: string, by: string, role: string): Promise<FullPayload> =>
    post(`/api/projects/${pid}/basis/confirm`, { by, role }),
  reopenBasis: (pid: string, by: string, reason: string): Promise<FullPayload> =>
    post(`/api/projects/${pid}/basis/reopen`, { by, reason }),
  signoff: (pid: string, payload: { name: string; role: string; note: string; acknowledge: boolean }): Promise<FullPayload> =>
    post(`/api/projects/${pid}/signoff`, payload),
  withdraw: (pid: string, by: string, reason: string): Promise<FullPayload> =>
    post(`/api/projects/${pid}/signoff/withdraw`, { by, reason }),
  issue: (pid: string, by: string): Promise<FullPayload> => post(`/api/projects/${pid}/issue`, { by }),
  withdrawIssue: (pid: string): Promise<FullPayload> => post(`/api/projects/${pid}/withdraw-issue`),
  setLevers: (pid: string, levers: Record<string, number>, by: string): Promise<FullPayload> =>
    post(`/api/projects/${pid}/levers`, { levers, by }),
  modelAction: (pid: string, action: any, by: string): Promise<FullPayload> =>
    post(`/api/projects/${pid}/model/action`, { ...action, by }),
  createProject: async (name: string, requirement: string, files: File[]): Promise<FullPayload> => {
    const fd = new FormData()
    fd.append('name', name)
    fd.append('requirement', requirement)
    for (const f of files) fd.append('files', f, f.name)
    return handle(await fetch('/api/projects', { method: 'POST', body: fd }))
  },
  specText: async (pid: string, issued: boolean): Promise<string> => {
    const res = await fetch(`/api/projects/${pid}/documents/spec?issued=${issued ? 'true' : 'false'}`)
    if (!res.ok) throw new ApiError(res.status, 'Could not load the technical specification')
    return res.text()
  },
  feedback: (pid: string, payload: { scope?: string; target?: string; note: string; engineer?: string; severity?: string }): Promise<FullPayload & { feedback?: any; memory?: any }> =>
    post(`/api/projects/${pid}/feedback`, payload),
  memory: () => get('/api/memory'),
  exportUrl: (pid: string, kind: string, mode: 'draft' | 'issue') => `/api/projects/${pid}/export/${kind}?mode=${mode}`,
  drawingUrl: (pid: string, kind: 'sld' | 'ga' | 'door' | 'dl' | 'np' | 'nplist', key: string | number, bust: string) =>
    kind === 'ga' && key === 'front'
      ? `/api/projects/${pid}/drawings/ga?v=${encodeURIComponent(bust)}`
      : `/api/projects/${pid}/drawings/${kind}/${key}?v=${encodeURIComponent(bust)}`,
  assistant: (pid: string, question: string) => post(`/api/projects/${pid}/assistant`, { question }),
}
