import { useMemo, useState } from 'react'
import { FullPayload } from '../api'
import { Badge, StatusBadge, fmtDateTime, sourceShort } from '../components/ui'

const STATUS_FILTERS = ['all', 'conflict', 'missing', 'answered', 'found', 'derived'] as const

export function Requirements({ data, go }: { data: FullPayload; go: (s: any) => void }) {
  const { project, view } = data
  const [cat, setCat] = useState<string>('all')
  const [status, setStatus] = useState<string>('all')
  const [openQuote, setOpenQuote] = useState<string | null>(null)
  const [conflictFilter, setConflictFilter] = useState<string>('all')

  const params = project.parameters || []
  const categories = useMemo(() => Array.from(new Set(params.map((p: any) => p.category))), [params])

  // overlay engineer answers on top of the extracted parameter list
  const answeredByKey: Record<string, any> = {}
  const answeredByConflict: Record<string, any> = {}
  for (const q of view.questions) {
    if (q.status === 'resolved') {
      answeredByKey[q.key] = q
      if (q.conflictId) answeredByConflict[q.conflictId] = q
    }
  }
  const answerFor = (p: any) => {
    if (p.conflictId && answeredByConflict[p.conflictId]) return answeredByConflict[p.conflictId]
    if (answeredByKey[p.key]) return answeredByKey[p.key]
    if (p.key === 'transformerImpedance' && answeredByKey['transformerImpedancePct']) return answeredByKey['transformerImpedancePct']
    return null
  }

  const shown = params.filter((p: any) => {
    if (cat !== 'all' && p.category !== cat) return false
    if (status === 'all') return true
    if (status === 'answered') return !!answerFor(p) && (p.status === 'conflict' || p.status === 'missing')
    if (status === 'found') return p.status === 'found' || p.status === 'answered' || p.status === 'assumption'
    return p.status === status
  })

  const counts = {
    all: params.length,
    conflict: params.filter((p: any) => p.status === 'conflict').length,
    missing: params.filter((p: any) => p.status === 'missing').length,
    answered: params.filter((p: any) => answerFor(p) && (p.status === 'conflict' || p.status === 'missing')).length,
    derived: params.filter((p: any) => p.status === 'derived').length,
    found: params.filter((p: any) => p.status === 'found' || p.status === 'answered' || p.status === 'assumption').length,
  }

  const conflicts = project.conflicts || []
  const shownConflicts = conflicts.filter((c: any) => conflictFilter === 'all' || c.questionId === conflictFilter)
  const docs = project.documents || []

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Requirements &amp; sources</h2>
          <p>
            Every value the studio captured is listed with its source file, page and clause. Values that are missing stay marked{' '}
            <b>MISSING</b> / <b>TBC</b>; conflicting sources are raised as questions for the engineer — never silently resolved.
          </p>
        </div>
        <div className="row">
          <button className="btn" onClick={() => go('questions')}>Open questions ({view.questions.filter((q: any) => q.status === 'open').length})</button>
        </div>
      </div>

      {project.meta.provisional && (
        <div className="banner info">
          <span>ℹ</span>
          <div>
            This project was created from a typed requirement and uploaded files. Values were read directly from the text of those documents (not from an approved
            drawing set), and the arrangement is a <b>provisional starter model</b> — verify every parameter before relying on it.
          </div>
        </div>
      )}

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-head">
          <div className="t">Source documents</div>
          <div className="s">{docs.length} files attached to this project · parsed for parameters, conflicts and the governing feeder list</div>
        </div>
        <div className="tbl-wrap" style={{ marginTop: 8 }}>
          <table className="tbl">
            <thead>
              <tr>
                <th>Document</th>
                <th>Kind</th>
                <th>Role</th>
                <th className="num">Pages</th>
                <th>Rev / date</th>
                <th>Status</th>
                <th>Note</th>
              </tr>
            </thead>
            <tbody>
              {docs.map((d: any) => (
                <tr key={d.id}>
                  <td>
                    <b>{d.name}</b>
                  </td>
                  <td>{d.kind}</td>
                  <td>{d.role || '—'}</td>
                  <td className="num">{d.pages}</td>
                  <td className="nowrap">{d.rev}{d.date ? ` · ${d.date}` : ''}</td>
                  <td><Badge kind={d.status === 'parsed' ? 'pass' : 'neutral'}>{d.status}</Badge></td>
                  <td className="small muted">{d.note}</td>
                </tr>
              ))}
              {docs.length === 0 && (
                <tr><td colSpan={7} className="muted">No documents on file — values come from the typed requirement only.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {conflicts.length > 0 && (
        <div className="card" style={{ marginBottom: 16 }}>
          <div className="card-head">
            <div className="spread" style={{ flexWrap: 'wrap' }}>
              <div>
                <div className="t">Conflicts between sources ({conflicts.length})</div>
                <div className="s">Two documents disagree. The studio shows both sides verbatim and asks the engineer which governs.</div>
              </div>
              <div className="seg">
                <button className={conflictFilter === 'all' ? 'on' : ''} onClick={() => setConflictFilter('all')}>All <span className="n">{conflicts.length}</span></button>
                {conflicts.map((c: any) => {
                  const q = view.questions.find((x: any) => x.id === c.questionId)
                  return (
                    <button key={c.id} className={conflictFilter === c.questionId ? 'on' : ''} onClick={() => setConflictFilter(c.questionId)}>
                      {c.questionId} {q?.status === 'resolved' ? '✓' : ''}
                    </button>
                  )
                })}
              </div>
            </div>
          </div>
          <div className="card-pad" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(430px, 1fr))', gap: 14 }}>
            {shownConflicts.map((c: any) => {
              const q = view.questions.find((x: any) => x.id === c.questionId)
              const resolved = q?.status === 'resolved'
              return (
                <div key={c.id} className="card card-pad" style={{ boxShadow: 'none', borderLeft: `4px solid ${resolved ? 'var(--green)' : c.severity === 'high' ? 'var(--red)' : 'var(--amber)'}` }}>
                  <div className="q-head">
                    <span className="q-id">{c.id}</span>
                    <Badge kind={resolved ? 'pass' : c.severity === 'high' ? 'fail' : 'warn'}>{resolved ? 'RESOLVED' : c.severity === 'high' ? 'HIGH' : 'MEDIUM'}</Badge>
                    {c.questionId && <Badge kind="neutral">{c.questionId}</Badge>}
                    <span className="grow" />
                    <button className="btn link sm" onClick={() => go('questions')}>{resolved ? 'View answer' : 'Answer'} →</button>
                  </div>
                  <div style={{ fontWeight: 750, fontSize: 14.5 }}>{c.title}</div>
                  <div className="small muted" style={{ marginBottom: 8 }}>{c.summary}</div>
                  {(c.sides || []).map((s: any, i: number) => (
                    <div key={i} className="quote">
                      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 2 }}>
                        <b style={{ fontSize: 12.5 }}>{s.label}</b>
                        <span className="mono" style={{ fontWeight: 700, fontSize: 12.5 }}>{s.value}</span>
                      </div>
                      <div>{s.source?.quote}</div>
                      <div className="tiny faint" style={{ marginTop: 3 }}>{sourceShort(s.source)}</div>
                    </div>
                  ))}
                  {resolved && (
                    <div className="answer-box" style={{ marginTop: 8 }}>
                      <b>Engineer decision:</b> {q.answerLabel || q.answer} <span className="muted">— {q.answeredBy}, {fmtDateTime(q.answeredAt)}</span>
                      {q.note && <div className="small muted">Note: {q.note}</div>}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-head">
          <div className="spread" style={{ flexWrap: 'wrap' }}>
            <div>
              <div className="t">Extracted parameters ({params.length})</div>
              <div className="s">
                {counts.conflict} conflicts · {counts.missing} missing · {counts.derived} derived by calculation · {counts.answered} resolved by engineer answer
              </div>
            </div>
            <div className="seg">
              {STATUS_FILTERS.map((s) => (
                <button key={s} className={status === s ? 'on' : ''} onClick={() => setStatus(s)}>
                  {s === 'all' ? 'All' : s === 'conflict' ? 'Conflicts' : s === 'missing' ? 'Missing' : s === 'answered' ? 'Answered' : s === 'found' ? 'Found' : 'Derived'}
                  <span className="n">{(counts as any)[s]}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
        <div className="tabs" style={{ padding: '10px 20px 0', marginBottom: 0 }}>
          <button className={`tab ${cat === 'all' ? 'on' : ''}`} onClick={() => setCat('all')}>All categories<span className="n ok">{params.length}</span></button>
          {categories.map((c: any) => (
            <button key={c} className={`tab ${cat === c ? 'on' : ''}`} onClick={() => setCat(c)}>{c}</button>
          ))}
        </div>
        <div className="tbl-wrap">
          <table className="tbl">
            <thead>
              <tr>
                <th style={{ width: 56 }}>ID</th>
                <th style={{ width: 260 }}>Parameter</th>
                <th>Value</th>
                <th style={{ width: 120 }}>Status</th>
                <th style={{ width: 300 }}>Source</th>
                <th style={{ width: 190 }}>Question</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((p: any) => {
                const q = answerFor(p)
                const open = openQuote === p.id
                return (
                  <tr key={p.id}>
                    <td className="mono tiny muted">{p.id}</td>
                    <td>
                      <div style={{ fontWeight: 650 }}>{p.label}</div>
                      <div className="tiny faint mono">{p.key}</div>
                    </td>
                    <td>
                      {p.status === 'missing' && !q ? (
                        <span className="muted" style={{ fontStyle: 'italic' }}>TBC — not stated in any source</span>
                      ) : (
                        <span style={{ fontWeight: 600 }}>{p.value}{p.unit ? ` ${p.unit}` : ''}</span>
                      )}
                      {q && (p.status === 'conflict' || p.status === 'missing') && (
                        <div className="small" style={{ marginTop: 4 }}>
                          <Badge kind="answered">ENGINEER ANSWER</Badge>{' '}
                          <b>{q.answerLabel || `${q.answer}${q.unit ? ' ' + q.unit : ''}`}</b>
                          <span className="muted"> · {q.answeredBy}</span>
                        </div>
                      )}
                      {(p.alternatives || []).map((a: any, i: number) => (
                        <div key={i} className="quote" style={{ marginTop: 5 }}>
                          <div className="row" style={{ gap: 6 }}><Badge kind="warn">ALT</Badge><b>{a.value}</b></div>
                          <div>{a.source?.quote}</div>
                          <div className="tiny faint">{sourceShort(a.source)}</div>
                        </div>
                      ))}
                      {p.note && <div className="tiny muted" style={{ marginTop: 4 }}>{p.note}</div>}
                    </td>
                    <td><StatusBadge status={p.status} /></td>
                    <td>
                      {p.source?.file ? (
                        <>
                          <div style={{ fontWeight: 600, fontSize: 12.5, wordBreak: 'break-word' }}>{p.source.file}</div>
                          <div className="tiny muted mono">
                            {p.source.page ? `page ${p.source.page}` : ''}
                            {p.source.clause ? ` · clause ${p.source.clause}` : ''}
                          </div>
                          {p.source.quote && (
                            <>
                              <button className="btn link sm" style={{ padding: 0 }} onClick={() => setOpenQuote(open ? null : p.id)}>
                                {open ? 'Hide quote' : 'Show quote'}
                              </button>
                              {open && <div className="quote">{p.source.quote}</div>}
                            </>
                          )}
                        </>
                      ) : (
                        <span className="muted small">{p.status === 'derived' ? 'Derived from other parameters' : p.status === 'missing' ? '—' : '—'}</span>
                      )}
                    </td>
                    <td>
                      {q ? (
                        <div className="small">
                          <Badge kind={q.status === 'resolved' ? 'pass' : q.blocking ? 'fail' : 'warn'}>
                            {q.id} {q.status === 'resolved' ? 'answered' : q.blocking ? 'blocking' : 'open'}
                          </Badge>
                        </div>
                      ) : p.conflictId ? (
                        <button className="btn link sm" style={{ padding: 0 }} onClick={() => go('questions')}>{p.conflictId} →</button>
                      ) : (
                        <span className="faint">—</span>
                      )}
                    </td>
                  </tr>
                )
              })}
              {shown.length === 0 && (
                <tr><td colSpan={6} className="empty">No parameters match this filter.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
