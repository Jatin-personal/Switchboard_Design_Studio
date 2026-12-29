import { useEffect, useMemo, useState } from 'react'
import { api, FullPayload } from '../api'
import { Act } from '../App'
import { Badge, Banner, fmtDateTime, sourceShort } from '../components/ui'

type Filter = 'blocking' | 'open' | 'resolved' | 'all'

export function Questions({ data, act, go }: { data: FullPayload; act: Act; go: (s: any) => void }) {
  const { project, view } = data
  const pid = project.meta.id
  const [filter, setFilter] = useState<Filter>('blocking')
  const [by, setBy] = useState(() => localStorage.getItem('sds_engineer') || '')
  const [drafts, setDrafts] = useState<Record<string, { value: any; note: string }>>({})
  const [saving, setSaving] = useState<string | null>(null)

  useEffect(() => {
    localStorage.setItem('sds_engineer', by)
  }, [by])

  const qs = view.questions || []
  const blockingOpen = qs.filter((q: any) => q.status === 'open' && q.blocking)
  const openAll = qs.filter((q: any) => q.status === 'open')
  const resolved = qs.filter((q: any) => q.status !== 'open')

  useEffect(() => {
    // when the last blocking question is answered, widen the view automatically
    if (filter === 'blocking' && blockingOpen.length === 0 && resolved.length > 0 && openAll.length === 0) setFilter('resolved')
  }, [filter, blockingOpen.length, resolved.length, openAll.length])

  const shown = useMemo(() => {
    if (filter === 'blocking') return blockingOpen
    if (filter === 'open') return openAll
    if (filter === 'resolved') return resolved
    return qs
  }, [filter, qs, blockingOpen, openAll, resolved])

  const draftFor = (q: any) => {
    if (drafts[q.id]) return drafts[q.id]
    if (q.answer !== null && q.answer !== undefined) return { value: q.answer, note: q.note || '' }
    return { value: q.type === 'choice' ? null : q.recommended ?? (q.type === 'number' ? '' : ''), note: '' }
  }
  const setDraft = (q: any, patch: Partial<{ value: any; note: string }>) => {
    setDrafts((d) => ({ ...d, [q.id]: { ...draftFor(q), ...patch } }))
  }

  const submit = async (q: any) => {
    const d = draftFor(q)
    if (d.value === null || d.value === undefined || d.value === '') {
      window.alert('Choose an option or enter a value first.')
      return
    }
    setSaving(q.id)
    const ok = await act(() => api.answer(pid, q.id, d.value, by.trim() || 'Design Engineer', d.note || ''), `${q.id} answered — checks and documents updated`)
    setSaving(null)
    if (ok) setDrafts((x) => { const n = { ...x }; delete n[q.id]; return n })
  }

  const clear = async (q: any) => {
    setSaving(q.id)
    await act(() => api.clearAnswer(pid, q.id), `${q.id} answer cleared`)
    setSaving(null)
  }

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Questions</h2>
          <p>
            The studio asks only about <b>missing or conflicting</b> inputs. Every question shows why it matters, the source values, and a recommended answer with its
            reasoning. Answers are recorded against the engineer's name and feed straight into the calculations, checks and documents.
          </p>
        </div>
        <div className="row">
          <div className="field" style={{ width: 230 }}>
            <label>Answering as (recorded in audit log)</label>
            <input className="input" placeholder="Engineer name" value={by} onChange={(e) => setBy(e.target.value)} />
          </div>
        </div>
      </div>

      {blockingOpen.length > 0 ? (
        <Banner kind="warn">
          <b>{blockingOpen.length} blocking question{blockingOpen.length > 1 ? 's' : ''}</b> still open. The design basis cannot be confirmed until{' '}
          {blockingOpen.map((q: any) => q.id).join(', ')} {blockingOpen.length > 1 ? 'are' : 'is'} answered.
        </Banner>
      ) : view.designBasis.confirmed ? (
        <Banner kind="ok">
          All blocking questions are answered and the design basis is confirmed. Changing any answer below invalidates the sign-off and opens a new draft revision.
        </Banner>
      ) : (
        <Banner kind="ok">
          No blocking questions remain. Review the answers below, then{' '}
          <button className="btn link sm" style={{ padding: 0, fontWeight: 700 }} onClick={() => go('basis')}>confirm the one-page design basis →</button>
        </Banner>
      )}

      <div className="toolbar">
        <div className="seg">
          <button className={filter === 'blocking' ? 'on' : ''} onClick={() => setFilter('blocking')}>Blocking open <span className="n">{blockingOpen.length}</span></button>
          <button className={filter === 'open' ? 'on' : ''} onClick={() => setFilter('open')}>All open <span className="n">{openAll.length}</span></button>
          <button className={filter === 'resolved' ? 'on' : ''} onClick={() => setFilter('resolved')}>Answered <span className="n">{resolved.length}</span></button>
          <button className={filter === 'all' ? 'on' : ''} onClick={() => setFilter('all')}>All <span className="n">{qs.length}</span></button>
        </div>
        <span className="small muted">{qs.length - resolved.length} of {qs.length} open · non-blocking questions are optional assumptions that still carry a recommendation</span>
      </div>

      <div className="col" style={{ gap: 14 }}>
        {shown.length === 0 && (
          <div className="card empty">
            {filter === 'blocking' ? 'No blocking questions are open.' : filter === 'open' ? 'No open questions — everything extracted is consistent or answered.' : 'Nothing here yet.'}
          </div>
        )}
        {shown.map((q: any) => {
          const d = draftFor(q)
          const isResolved = q.status !== 'open'
          const dirty = isResolved && (String(d.value) !== String(q.answer))
          return (
            <div key={q.id} className={`card q-card ${isResolved ? 'resolved' : ''} ${!q.blocking ? 'nonblocking' : ''}`} style={{ padding: 0 }}>
              <div style={{ padding: '18px 20px' }}>
                <div className="q-head">
                  <span className="q-id">{q.id}</span>
                  {q.blocking ? <Badge kind={isResolved ? 'pass' : 'blocker'}>{isResolved ? 'BLOCKING · ANSWERED' : 'BLOCKING'}</Badge> : <Badge kind={isResolved ? 'pass' : 'warn'}>{isResolved ? 'ANSWERED' : 'NON-BLOCKING'}</Badge>}
                  {q.learned && <Badge kind="violet">CARRIED FORWARD</Badge>}
                  {q.conflictId && <Badge kind="neutral">Conflict {q.conflictId}</Badge>}
                  <Badge kind="neutral">{q.type === 'choice' ? 'Choose one' : q.type === 'number' ? `Number${q.unit ? ' · ' + q.unit : ''}` : 'Free text'}</Badge>
                  <span className="grow" />
                  {isResolved && (
                    <span className="small muted">
                      Answered by <b>{q.answeredBy}</b> · {fmtDateTime(q.answeredAt)}
                    </span>
                  )}
                </div>
                <div className="q-title">{q.title}</div>
                <div className="q-text">{q.question}</div>
                {q.learned && (
                  <div className="small muted" style={{ marginBottom: 10 }}>
                    Carried forward from studio memory — learned from {q.learnedFrom}. It stays editable and does not confirm the design basis for this project.
                  </div>
                )}
                <div className="q-why">
                  <b>Why it matters:</b> {q.why}
                </div>

                {(q.sourceRefs || []).length > 0 && (
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 8, marginBottom: 12 }}>
                    {(q.sourceRefs || []).map((s: any, i: number) => (
                      <div key={i} className="quote" style={{ marginTop: 0 }}>
                        <div className="tiny faint mono" style={{ marginBottom: 2 }}>{sourceShort(s)}</div>
                        <div>“{s.quote}”</div>
                      </div>
                    ))}
                  </div>
                )}

                {q.type === 'choice' && (
                  <div className="options">
                    {(q.options || []).map((o: any) => {
                      const sel = String(d.value) === String(o.value)
                      const isRec = String(o.value) === String(q.recommended)
                      return (
                        <button key={String(o.value)} type="button" className={`opt ${sel ? 'sel' : ''}`} onClick={() => setDraft(q, { value: o.value })}>
                          <span className="radio" />
                          <span>
                            <span className="ol">
                              {o.label}
                              {isRec && <span className="rec">Recommended</span>}
                            </span>
                            {o.hint && <div className="oh">{o.hint}</div>}
                          </span>
                        </button>
                      )
                    })}
                  </div>
                )}

                {q.type === 'number' && (
                  <div className="row wrap" style={{ alignItems: 'flex-end', marginTop: 8 }}>
                    {(q.options || []).map((o: any) => {
                      const sel = String(d.value) === String(o.value)
                      const isRec = String(o.value) === String(q.recommended)
                      return (
                        <button key={String(o.value)} type="button" className={`opt ${sel ? 'sel' : ''}`} style={{ width: 'auto', padding: '8px 12px' }} onClick={() => setDraft(q, { value: o.value })}>
                          <span className="radio" />
                          <span>
                            <span className="ol" style={{ fontSize: 13 }}>
                              {o.label}
                              {isRec && <span className="rec">Recommended</span>}
                            </span>
                          </span>
                        </button>
                      )
                    })}
                    <div className="field" style={{ width: 190 }}>
                      <label>Or enter {q.unit || 'a value'}{q.min !== undefined ? ` (${q.min}–${q.max})` : ''}</label>
                      <input
                        className="input mono"
                        type="number"
                        step={q.step || 'any'}
                        value={d.value === null || d.value === undefined ? '' : String(d.value)}
                        onChange={(e) => setDraft(q, { value: e.target.value === '' ? '' : Number(e.target.value) })}
                      />
                    </div>
                  </div>
                )}

                {q.type !== 'choice' && q.type !== 'number' && (
                  <textarea className="input" style={{ marginTop: 8 }} placeholder="Type the confirmed value or decision" value={d.value ?? ''} onChange={(e) => setDraft(q, { value: e.target.value })} />
                )}

                <div className="row wrap" style={{ marginTop: 12, alignItems: 'flex-end' }}>
                  <div className="field grow" style={{ minWidth: 260 }}>
                    <label>Engineer note (optional — shown in the audit log and design basis)</label>
                    <input className="input" placeholder="e.g. Confirmed by client email dated …" value={d.note} onChange={(e) => setDraft(q, { note: e.target.value })} />
                  </div>
                  <button className="btn primary" disabled={saving === q.id} onClick={() => submit(q)}>
                    {saving === q.id ? 'Saving…' : isResolved ? (dirty ? 'Update answer & re-run checks' : 'Save note') : 'Record answer & re-run checks'}
                  </button>
                  {isResolved && (
                    <button className="btn danger" disabled={saving === q.id} onClick={() => clear(q)}>Clear answer</button>
                  )}
                </div>

                {isResolved && !dirty && (
                  <div className="answer-box" style={{ marginTop: 12 }}>
                    <Badge kind="pass">ANSWERED</Badge> <b>{q.answerLabel || `${q.answer}${q.unit ? ' ' + q.unit : ''}`}</b>
                    {q.note && <span className="muted"> — {q.note}</span>}
                    <span className="muted small"> · {q.answeredBy}, {fmtDateTime(q.answeredAt)}. Pick another option and press update to revise.</span>
                  </div>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
