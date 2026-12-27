import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, ApiError, FullPayload } from './api'
import { Badge, Spinner } from './components/ui'
import { Overview } from './views/Overview'
import { Requirements } from './views/Requirements'
import { Questions } from './views/Questions'
import { Basis } from './views/Basis'
import { Design } from './views/Design'
import { Documents } from './views/Documents'
import { Release } from './views/Release'
import { NewProject } from './views/NewProject'

type Section = 'overview' | 'requirements' | 'questions' | 'basis' | 'design' | 'documents' | 'release'

const SECTIONS: { id: Section; label: string; ico: string }[] = [
  { id: 'overview', label: 'Overview', ico: '◉' },
  { id: 'requirements', label: 'Requirements & sources', ico: '▤' },
  { id: 'questions', label: 'Questions', ico: '?' },
  { id: 'basis', label: 'Design basis', ico: '▦' },
  { id: 'design', label: 'Design & 3D emulator', ico: '◫' },
  { id: 'documents', label: 'Documents & checks', ico: '▥' },
  { id: 'release', label: 'Review & release', ico: '✓' },
]

export type Act = (fn: () => Promise<FullPayload>, okMsg?: string) => Promise<boolean>

interface Route { pid: string | null; section: Section; isNew: boolean }

function parseHash(): Route {
  const h = window.location.hash.replace(/^#\/?/, '')
  if (h === 'new') return { pid: null, section: 'overview', isNew: true }
  const m = h.match(/^p\/([^/]+)(?:\/([^/]+))?/)
  if (m) {
    const sec = (m[2] || 'overview') as Section
    return { pid: decodeURIComponent(m[1]), section: SECTIONS.some((s) => s.id === sec) ? sec : 'overview', isNew: false }
  }
  return { pid: null, section: 'overview', isNew: false }
}

export default function App() {
  const [route, setRoute] = useState<Route>(parseHash())
  const [projects, setProjects] = useState<any[]>([])
  const [data, setData] = useState<FullPayload | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [toast, setToast] = useState<{ msg: string; kind: 'ok' | 'refused' | 'info' } | null>(null)
  const [busy, setBusy] = useState(false)
  const toastTimer = useRef<number | null>(null)
  const contentRef = useRef<HTMLDivElement>(null)

  const showToast = useCallback((msg: string, kind: 'ok' | 'refused' | 'info' = 'ok') => {
    setToast({ msg, kind })
    if (toastTimer.current) window.clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast(null), 6500)
  }, [])

  const refreshProjects = useCallback(async () => {
    try {
      const r = await api.listProjects()
      setProjects(r.projects)
    } catch {
      /* sidebar list is non-critical */
    }
  }, [])

  useEffect(() => {
    const onHash = () => setRoute(parseHash())
    window.addEventListener('hashchange', onHash)
    refreshProjects()
    return () => window.removeEventListener('hashchange', onHash)
  }, [refreshProjects])

  // resolve default project
  useEffect(() => {
    if (route.isNew) {
      setLoading(false)
      return
    }
    if (!route.pid) {
      if (projects.length) {
        const first = projects.find((p) => p.id === 'pcc2') || projects[0]
        window.location.hash = `#/p/${encodeURIComponent(first.id)}/overview`
      }
      return
    }
    let cancelled = false
    setLoading(true)
    setLoadError(null)
    api
      .getProject(route.pid)
      .then((d) => {
        if (cancelled) return
        setData(d)
        setLoading(false)
      })
      .catch((e) => {
        if (cancelled) return
        setLoadError(e instanceof Error ? e.message : 'Could not load the project')
        setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [route.pid, route.isNew, projects.length])

  // scroll content to top on section change
  useEffect(() => {
    if (contentRef.current) contentRef.current.scrollTop = 0
  }, [route.section, route.pid])

  const go = useCallback((section: Section, pid?: string) => {
    const target = pid || route.pid
    window.location.hash = `#/p/${encodeURIComponent(target || 'pcc2')}/${section}`
  }, [route.pid])

  const act: Act = useCallback(
    async (fn, okMsg) => {
      setBusy(true)
      try {
        const res = await fn()
        if (res && res.project) setData(res)
        showToast(res?.detail || okMsg || 'Done', 'ok')
        refreshProjects()
        return true
      } catch (e) {
        const msg = e instanceof ApiError ? e.message : e instanceof Error ? e.message : 'Something went wrong'
        const kind = e instanceof ApiError && (e.kind === 'refused' || e.kind === 'gated') ? 'refused' : 'refused'
        showToast(msg, kind)
        return false
      } finally {
        setBusy(false)
      }
    },
    [showToast, refreshProjects],
  )

  const view = data?.view
  const project = data?.project
  const meta = project?.meta
  const signed = project?.signoff?.status === 'signed'
  const issued = !!meta?.issued && signed

  const navCounts = useMemo(() => {
    if (!view) return {} as Record<string, { n?: number; cls?: string; dot?: string }>
    const openBlock = view.questions.filter((q: any) => q.status === 'open' && q.blocking).length
    const openAll = view.questions.filter((q: any) => q.status === 'open').length
    const basis = view.designBasis
    const dotFor: Record<string, string> = {}
    for (const s of view.stages || []) dotFor[s.id] = s.state
    return {
      questions: openBlock ? { n: openBlock, cls: 'blocker' } : openAll ? { n: openAll, cls: '' } : { n: 0, cls: 'ok' },
      basis: { dot: basis.confirmed ? 'done' : basis.canConfirm ? 'ready' : 'waiting' },
      design: { dot: basis.confirmed ? 'done' : 'waiting' },
      documents: { dot: dotFor['checks'] || 'waiting' },
      release: { dot: signed ? 'done' : basis.canConfirm ? 'ready' : 'waiting' },
      requirements: { dot: 'done' },
      overview: {},
    } as any
  }, [view])

  if (route.isNew) {
    return (
      <div className="app">
        <aside className="sidebar">
          <Brand />
        </aside>
        <NewProject
          onCreated={(pid) => {
            refreshProjects()
            window.location.hash = `#/p/${encodeURIComponent(pid)}/overview`
          }}
          onCancel={() => {
            window.location.hash = route.pid ? `#/p/${route.pid}/overview` : ''
          }}
        />
      </div>
    )
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <Brand />
        <div className="proj-switch">
          <label>Project</label>
          <select
            value={route.pid || ''}
            onChange={(e) => {
              if (e.target.value === '__new') window.location.hash = '#/new'
              else window.location.hash = `#/p/${encodeURIComponent(e.target.value)}/${route.section}`
            }}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.id === 'pcc2' ? 'PCC#2 — Utility + PCT02' : p.name}
                {p.provisional ? ' (provisional)' : ''}
              </option>
            ))}
            <option value="__new">＋ New project from documents…</option>
          </select>
        </div>
        <nav className="nav">
          <div className="nav-label">Workflow</div>
          {SECTIONS.map((s) => {
            const c: any = navCounts[s.id] || {}
            return (
              <button key={s.id} className={`nav-item${route.section === s.id ? ' active' : ''}`} onClick={() => go(s.id)}>
                <span className="ico">{s.ico}</span>
                <span>{s.label}</span>
                {c.n !== undefined && c.n > 0 && <span className={`count ${c.cls || ''}`}>{c.n}</span>}
                {c.n === 0 && <span className="count ok">0</span>}
                {c.dot && <span className={`dot ${c.dot}`} />}
              </button>
            )
          })}
          <div className="nav-label">Project</div>
          <button className={`nav-item${route.isNew ? ' active' : ''}`} onClick={() => (window.location.hash = '#/new')}>
            <span className="ico">＋</span>
            <span>New project</span>
          </button>
        </nav>
        <div className="side-foot">
          {view ? (
            <div className="side-meter">
              <div style={{ flex: 1 }}>
                <div className="spread" style={{ alignItems: 'baseline' }}>
                  <span className="lbl">Design readiness</span>
                  <span className="pct">{view.readiness.pct}%</span>
                </div>
                <div className="bar"><i style={{ width: `${view.readiness.pct}%` }} /></div>
                <div className="lbl" style={{ marginTop: 6 }}>{view.readiness.stage}</div>
              </div>
            </div>
          ) : (
            <div className="lbl">Switchboard Design Studio · prototype</div>
          )}
          <div className="tiny" style={{ color: '#6f8fa6', marginTop: 10 }}>
            Reads &amp; asks · calculates &amp; draws · engineer approves
          </div>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          {meta ? (
            <>
              <div>
                <div className="title">{meta.name}</div>
                <div className="sub">
                  {[meta.client !== '—' ? `Client: ${meta.client}` : null, meta.po !== '—' ? `P.O. ${meta.po}` : null, `Item ${meta.item}`]
                    .filter(Boolean)
                    .join(' · ')}
                </div>
              </div>
              <div className="spacer" />
              {meta.provisional && <Badge kind="violet">PROVISIONAL ARRANGEMENT</Badge>}
              <Badge kind="neutral">Rev {meta.revision}</Badge>
              {issued ? (
                <Badge kind="solid-green">ISSUED FOR CLIENT</Badge>
              ) : signed ? (
                <Badge kind="pass">SIGNED OFF · NOT RELEASED</Badge>
              ) : meta.designBasis?.confirmed ? (
                <Badge kind="accent">BASIS CONFIRMED · DRAFT</Badge>
              ) : (
                <Badge kind="warn">DRAFT — NOT FOR CONSTRUCTION</Badge>
              )}
              {busy && <Spinner />}
            </>
          ) : (
            <div className="title">Switchboard Design Studio</div>
          )}
        </header>
        <div className="content" ref={contentRef}>
          <div className="content-inner">
            {loading ? (
              <div className="empty"><Spinner /><div style={{ marginTop: 10 }}>Loading project…</div></div>
            ) : loadError ? (
              <div className="card card-pad">
                <h3>Could not load this project</h3>
                <p className="muted">{loadError}</p>
                <button className="btn" onClick={() => (window.location.hash = '')}>Back to the demo project</button>
              </div>
            ) : data && view ? (
              <>
                {route.section === 'overview' && <Overview data={data} go={go} />}
                {route.section === 'requirements' && <Requirements data={data} go={go} />}
                {route.section === 'questions' && <Questions data={data} act={act} go={go} />}
                {route.section === 'basis' && <Basis data={data} act={act} go={go} />}
                {route.section === 'design' && <Design data={data} act={act} go={go} />}
                {route.section === 'documents' && <Documents data={data} act={act} go={go} />}
                {route.section === 'release' && <Release data={data} act={act} go={go} />}
              </>
            ) : null}
          </div>
        </div>
      </div>

      {toast && (
        <div className={`toast ${toast.kind}`} onClick={() => setToast(null)} title="Click to dismiss">
          {toast.msg}
        </div>
      )}
    </div>
  )
}

function Brand() {
  return (
    <div className="brand">
      <div className="brand-mark">SD</div>
      <div>
        <div className="brand-name">Switchboard Design Studio</div>
        <div className="brand-sub">Switchboard design workspace · prototype</div>
      </div>
    </div>
  )
}
