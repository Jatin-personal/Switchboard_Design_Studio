import { useEffect, useState } from 'react'
import { api, FullPayload } from '../api'
import { Act } from '../App'
import { Badge, Banner, fmtDateTime } from '../components/ui'

export function Basis({ data, act, go }: { data: FullPayload; act: Act; go: (s: any) => void }) {
  const { project, view } = data
  const pid = project.meta.id
  const basis = view.designBasis
  const confirmed = !!basis.confirmed
  const savedName = typeof localStorage !== 'undefined' ? localStorage.getItem('sds_engineer') || '' : ''
  const [by, setBy] = useState(savedName)
  const [role, setRole] = useState('Design Engineer')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [showOpenQs, setShowOpenQs] = useState(false)

  useEffect(() => {
    if (confirmed && basis.confirmedBy && !by) setBy(basis.confirmedBy)
  }, [confirmed])

  const confirm = async () => {
    if (!by.trim() || !role.trim()) {
      window.alert('Enter your name and role to confirm the design basis.')
      return
    }
    setBusy(true)
    localStorage.setItem('sds_engineer', by.trim())
    await act(() => api.confirmBasis(pid, by.trim(), role.trim()), 'Design basis confirmed')
    setBusy(false)
  }
  const reopen = async () => {
    setBusy(true)
    await act(() => api.reopenBasis(pid, by.trim() || 'Design Engineer', reason.trim()), 'Design basis reopened — revise answers or the design, then confirm again')
    setBusy(false)
    setReason('')
  }

  const totalItems = (basis.sections || []).reduce((n: number, s: any) => n + s.items.length, 0)
  const openQs = view.questions.filter((q: any) => q.status === 'open')

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Design basis</h2>
          <p>
            A single page that fixes what is being designed, from which source, and what assumptions remain. The engineer confirms it before any document is prepared;{' '}
            {totalItems} items below are generated from the extracted requirements and the recorded answers.
          </p>
        </div>
        <div className="row">
          {!confirmed && (
            <button className="btn" onClick={() => go('questions')} disabled={basis.blockersOpen > 0}>
              Questions ({basis.blockersOpen} blocking open)
            </button>
          )}
          <button className="btn" onClick={() => window.open(`/api/projects/${pid}/documents/review?issued=false`, '_blank')}>Print preview</button>
        </div>
      </div>

      {basis.blockersOpen > 0 && (
        <Banner kind="danger">
          <b>{basis.blockersOpen} blocking question{basis.blockersOpen > 1 ? 's' : ''} open:</b> {basis.blockerIds.join(', ')}. The design basis can be reviewed but not
          confirmed until these are answered.{' '}
          <button className="btn link sm" style={{ padding: 0, fontWeight: 700 }} onClick={() => go('questions')}>Answer them →</button>
        </Banner>
      )}
      {basis.blockersOpen === 0 && !confirmed && (
        <Banner kind="info">
          All blocking questions are answered. Read the basis below and confirm as the responsible engineer. {basis.nonBlockingOpen > 0 && `${basis.nonBlockingOpen} non-blocking question(s) are still open as recorded assumptions (see the bottom of this page).`}
        </Banner>
      )}

      <div className="grid g-side" style={{ alignItems: 'start' }}>
        <div className="basis-doc">
          <div className="spread" style={{ alignItems: 'flex-start', marginBottom: 8 }}>
            <div>
              <div className="tiny muted" style={{ fontWeight: 800, letterSpacing: '.08em', textTransform: 'uppercase' }}>Design basis · one page</div>
              <h2 style={{ fontSize: 21, marginTop: 3 }}>{project.meta.name}</h2>
              <div className="small muted">
                {project.meta.project} · Client: {project.meta.client} · P.O. {project.meta.po} · Rev {project.meta.revision}
              </div>
            </div>
            {confirmed ? (
              <div className="stamp">
                <span style={{ fontSize: 11, letterSpacing: '.1em' }}>CONFIRMED</span>
                <span style={{ fontSize: 13 }}>{basis.confirmedBy}</span>
                <span style={{ fontSize: 11, fontWeight: 600 }}>{basis.confirmedRole} · {fmtDateTime(basis.confirmedAt)}</span>
                <span style={{ fontSize: 10.5, fontWeight: 600 }}>Rev {basis.revision || project.meta.revision}</span>
              </div>
            ) : (
              <Badge kind={basis.canConfirm ? 'warn' : 'neutral'} lg>{basis.canConfirm ? 'AWAITING CONFIRMATION' : 'CANNOT CONFIRM YET'}</Badge>
            )}
          </div>

          {(basis.sections || []).map((sec: any) => (
            <div key={sec.title}>
              <h3>{sec.title}</h3>
              {sec.items.map((it: any, i: number) => (
                <div key={i} className="basis-row">
                  <div className="bl">{it.label}</div>
                  <div>
                    <Badge kind={it.status === 'confirmed' ? 'pass' : it.status === 'open' ? 'fail' : it.status === 'assumption' ? 'warn' : 'neutral'}>
                      {it.status === 'confirmed' ? 'CONFIRMED' : it.status === 'open' ? 'OPEN' : String(it.status || 'info').toUpperCase()}
                    </Badge>
                  </div>
                  <div>
                    <div className="bv">{it.value}</div>
                    {it.source && <div className="bs">{Array.isArray(it.source) ? it.source.join(' · ') : it.source}</div>}
                  </div>
                </div>
              ))}
            </div>
          ))}

          <div style={{ marginTop: 22, paddingTop: 12, borderTop: '1px solid var(--line)', display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }} className="small muted">
            <span>Generated by Switchboard Design Studio from {project.documents.length} source document(s), {project.parameters.length} extracted parameters and {view.questions.length} questions.</span>
            <span>DRAFT unless signed off and released — not for construction.</span>
          </div>
        </div>

        <div className="col" style={{ gap: 14 }}>
          {!confirmed ? (
            <div className="card card-pad">
              <div className="card-head" style={{ padding: 0, marginBottom: 10 }}>
                <div className="t">Confirm the design basis</div>
                <div className="s">Confirmation records your name, role, time and revision in the audit log.</div>
              </div>
              <div className="col" style={{ gap: 10 }}>
                <div className="field">
                  <label>Engineer name</label>
                  <input className="input" placeholder="e.g. A. Engineer" value={by} onChange={(e) => setBy(e.target.value)} />
                </div>
                <div className="field">
                  <label>Role</label>
                  <input className="input" value={role} onChange={(e) => setRole(e.target.value)} placeholder="Design Engineer" />
                </div>
                <button className="btn primary block" disabled={!basis.canConfirm || busy} onClick={confirm}>
                  {busy ? 'Confirming…' : 'Confirm design basis'}
                </button>
                {!basis.canConfirm && <div className="small muted">Answer the remaining blocking questions first. Non-blocking questions stay as recorded assumptions.</div>}
                <div className="small muted">
                  By confirming you accept the basis above as the input to design. Any later answer change, model edit or basis reopening invalidates a sign-off and opens a new draft revision.
                </div>
              </div>
            </div>
          ) : (
            <div className="card card-pad">
              <div className="card-head" style={{ padding: 0, marginBottom: 10 }}>
                <div className="t">Basis confirmed</div>
                <div className="s">Locked for editing until reopened. Reopening does not erase answers.</div>
              </div>
              <dl className="kv" style={{ gridTemplateColumns: '90px 1fr', marginBottom: 12 }}>
                <dt>By</dt><dd>{basis.confirmedBy}</dd>
                <dt>Role</dt><dd>{basis.confirmedRole}</dd>
                <dt>When</dt><dd>{fmtDateTime(basis.confirmedAt)}</dd>
                <dt>Revision</dt><dd>Rev {basis.revision || project.meta.revision}</dd>
              </dl>
              <div className="field" style={{ marginBottom: 8 }}>
                <label>Reason to reopen (recorded in the audit log)</label>
                <input className="input" placeholder="e.g. Client revised the load list" value={reason} onChange={(e) => setReason(e.target.value)} />
              </div>
              <button className="btn danger block" disabled={busy} onClick={reopen}>Reopen design basis</button>
              <div className="small muted" style={{ marginTop: 8 }}>
                Reopening after sign-off invalidates the sign-off, withdraws any client issue and opens a new draft revision.
              </div>
            </div>
          )}

          <div className="card card-pad">
            <div className="spread" style={{ marginBottom: 6 }}>
              <div className="t" style={{ fontWeight: 700 }}>Open assumptions ({openQs.length})</div>
              <button className="btn link sm" onClick={() => setShowOpenQs((x) => !x)}>{showOpenQs ? 'Hide' : 'Show'}</button>
            </div>
            <div className="small muted" style={{ marginBottom: showOpenQs ? 8 : 0 }}>
              Non-blocking questions that are still unanswered remain explicit assumptions — they are listed in documents as <b>TBC / to confirm</b>.
            </div>
            {showOpenQs && (
              <div className="col gap-6">
                {openQs.length === 0 && <div className="small muted">None — all questions answered.</div>}
                {openQs.map((q: any) => (
                  <div key={q.id} className="small" style={{ borderTop: '1px dashed var(--line-2)', paddingTop: 6 }}>
                    <b className="mono">{q.id}</b> {q.title}
                    <div className="muted">{q.question}</div>
                  </div>
                ))}
              </div>
            )}
            {openQs.length > 0 && (
              <button className="btn sm" style={{ marginTop: 10 }} onClick={() => go('questions')}>Answer remaining questions →</button>
            )}
          </div>

          <div className="card card-pad">
            <div className="t" style={{ fontWeight: 700, marginBottom: 8 }}>After confirmation</div>
            <div className="col small" style={{ gap: 6 }}>
              <div>1. Review the generated SLD, GA, door layouts and 3D model in <button className="btn link sm" style={{ padding: 0 }} onClick={() => go('design')}>Design</button>.</div>
              <div>2. Check calculations, BOM and compliance in <button className="btn link sm" style={{ padding: 0 }} onClick={() => go('documents')}>Documents &amp; checks</button>.</div>
              <div>3. Sign off and release the client issue in <button className="btn link sm" style={{ padding: 0 }} onClick={() => go('release')}>Review &amp; release</button>.</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
