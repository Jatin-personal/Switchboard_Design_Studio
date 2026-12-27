import { FullPayload } from '../api'
import { Badge, CheckMark, fmt, fmtDateTime, StatusBadge } from '../components/ui'

export function Overview({ data, go }: { data: FullPayload; go: (s: any) => void }) {
  const { project, view } = data
  const meta = project.meta
  const r = view.readiness
  const basis = view.designBasis
  const openQs = view.questions.filter((q: any) => q.status === 'open')
  const blockers = openQs.filter((q: any) => q.blocking)
  const failed = view.checks.filter((c: any) => c.status === 'fail')
  const signed = project.signoff.status === 'signed'
  const issued = !!meta.issued && signed

  let next: { title: string; text: string; cta: string; section: string; tone: string }
  if (blockers.length) {
    next = {
      title: `${blockers.length} blocking question${blockers.length > 1 ? 's' : ''} need${blockers.length > 1 ? '' : 's'} an engineer's answer`,
      text: 'These are conflicts or missing inputs that stop the design basis from being confirmed. The studio only asks about missing or conflicting items — everything else is already extracted with its source.',
      cta: 'Answer blocking questions', section: 'questions', tone: 'blocked',
    }
  } else if (!basis.confirmed) {
    next = {
      title: 'All blocking questions are answered — confirm the one-page design basis',
      text: `Review the ${basis.sections.reduce((n: number, s: any) => n + s.items.length, 0)} basis items with their sources and confirm as the responsible engineer. Confirmation unlocks the document set for review.`,
      cta: 'Review & confirm design basis', section: 'basis', tone: 'ready',
    }
  } else if (failed.length && !signed) {
    next = {
      title: `${failed.length} failed check${failed.length > 1 ? 's' : ''} must be resolved or acknowledged before sign-off`,
      text: failed.map((c: any) => `${c.id} ${c.title} (${c.result})`).join('; ') + '. Open the design emulator to test alternatives, or record a deviation at sign-off.',
      cta: 'Inspect the design', section: 'design', tone: 'blocked',
    }
  } else if (!signed) {
    next = {
      title: 'Design basis confirmed — ready for engineer sign-off',
      text: 'Inspect the drawings, 3D emulator, BOM and compliance matrix, then sign off. Client issue stays locked until sign-off and release.',
      cta: 'Go to review & release', section: 'release', tone: 'ready',
    }
  } else if (!issued) {
    next = {
      title: `Rev ${meta.revision} is signed off by ${project.signoff.by}`,
      text: 'The client issue is unlocked. Export with the ISSUED banner, or change the design — any change withdraws the sign-off and opens a new draft revision.',
      cta: 'Open release & export', section: 'release', tone: 'ready',
    }
  } else {
    next = {
      title: `Rev ${meta.revision} is issued for client use`,
      text: 'All documents carry the ISSUED banner. Any further change invalidates the sign-off, withdraws the issue and opens a new draft revision.',
      cta: 'Open release & export', section: 'release', tone: 'ready',
    }
  }

  const circ = 2 * Math.PI * 62

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Overview</h2>
          <p>
            One project, one source of truth: requirements with their sources, engineer answers, a versioned design model, rule-based checks and
            generated drawings. Nothing is issued to the client until the engineer signs off.
          </p>
        </div>
        <div className="row">
          <button className="btn" onClick={() => go('requirements')}>Requirements</button>
          <button className="btn primary" onClick={() => go('design')}>Open design &amp; 3D emulator</button>
        </div>
      </div>

      <div className="card hero" style={{ marginBottom: 16 }}>
        <div className="hero-left">
          <div className="ring">
            <svg width="150" height="150" viewBox="0 0 150 150">
              <circle cx="75" cy="75" r="62" fill="none" stroke="rgba(255,255,255,.13)" strokeWidth="11" />
              <circle cx="75" cy="75" r="62" fill="none" stroke="#2bb3dd" strokeWidth="11" strokeLinecap="round"
                strokeDasharray={`${(circ * r.pct) / 100} ${circ}`} />
            </svg>
            <div className="val"><b>{r.pct}%</b><span>ready</span></div>
          </div>
          <div className="stage">{r.stage}</div>
          <div className="meta">{meta.provisional ? 'Provisional arrangement — verify with factory' : 'Model generated from the approved document set'}</div>
        </div>
        <div className="hero-right">
          <div className="stats">
            <div className="stat">
              <div className="k">Questions answered</div>
              <div className="v">{r.answered}<span className="faint" style={{ fontSize: 15, fontWeight: 600 }}> / {r.totalQuestions}</span></div>
              <div className="s">{r.blockingOpen > 0 ? `${r.blockingOpen} blocking still open` : 'No blocking questions open'}</div>
            </div>
            <div className="stat">
              <div className="k">Checks</div>
              <div className="v">{r.passChecks}<span className="faint" style={{ fontSize: 15, fontWeight: 600 }}> pass</span></div>
              <div className="s">{r.failChecks} fail · {r.openChecks} open · {view.checks.length - r.passChecks - r.failChecks - r.openChecks} warning</div>
            </div>
            <div className="stat">
              <div className="k">Spare feeders</div>
              <div className="v">{view.spares.sparePct.toFixed(0)}%</div>
              <div className="s">{view.spares.spares} of {view.spares.outgoing} outgoing (spec ≥ 20%)</div>
            </div>
            <div className="stat">
              <div className="k">Connected load</div>
              <div className="v">{fmt(view.connectedKva, 0)}<span className="faint" style={{ fontSize: 15, fontWeight: 600 }}> kVA</span></div>
              <div className="s">{view.loadingPct.toFixed(1)}% of {view.faultBase.kva ? `${fmt(view.faultBase.kva)} kVA` : 'TBC'}</div>
            </div>
          </div>
          <div className="pipeline">
            {(view.stages || []).map((s: any, i: number) => (
              <div key={s.id} className={`step ${s.state}`}>
                <div className="n">Step {i + 1}</div>
                <div className="t"><span className={`dot ${s.state}`} />{s.label}</div>
                <div className="d">{s.detail}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className={`card card-pad next-card ${next.tone}`} style={{ marginBottom: 16, borderLeft: `4px solid ${next.tone === 'blocked' ? 'var(--red)' : 'var(--green)'}` }}>
        <div className="spread" style={{ alignItems: 'flex-start', flexWrap: 'wrap' }}>
          <div style={{ maxWidth: 900 }}>
            <div className="tiny muted" style={{ fontWeight: 800, letterSpacing: '.08em', textTransform: 'uppercase' }}>Next step</div>
            <div style={{ fontWeight: 750, fontSize: 16, margin: '3px 0 4px' }}>{next.title}</div>
            <div className="muted" style={{ fontSize: 13 }}>{next.text}</div>
          </div>
          <button className="btn primary" onClick={() => go(next.section)}>{next.cta} →</button>
        </div>
      </div>

      <div className="grid g-side">
        <div className="col" style={{ gap: 16 }}>
          <div className="card">
            <div className="card-head"><div className="t">Design checks</div><div className="s">Checks evaluated against the live design model. Every change reruns them.</div></div>
            <div className="card-pad" style={{ paddingTop: 8 }}>
              {view.checks.map((c: any) => (
                <div key={c.id} className="check-row">
                  <CheckMark status={c.status} />
                  <div style={{ minWidth: 0 }}>
                    <div className="check-t">{c.title} <span className="faint mono tiny">{c.id}</span></div>
                    <div className="check-d">{c.detail}</div>
                  </div>
                  <div className="check-r">
                    {c.result}
                    <div>{c.questionId && <Badge kind="neutral">{c.questionId}</Badge>}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <div className="card-head"><div className="t">Open questions</div><div className="s">Only missing or conflicting inputs are raised. Blocking items stop design-basis confirmation.</div></div>
            <div className="card-pad" style={{ paddingTop: 8 }}>
              {openQs.length === 0 && <div className="muted">No open questions. All {view.questions.length} items have an engineer answer.</div>}
              {openQs.map((q: any) => (
                <div key={q.id} className="check-row">
                  <span className={`check-ico ${q.blocking ? 'fail' : 'warn'}`}>{q.blocking ? '!' : '?'}</span>
                  <div style={{ minWidth: 0 }}>
                    <div className="check-t"><span className="mono tiny muted">{q.id}</span> {q.title || q.question}</div>
                    <div className="check-d">{q.why}</div>
                  </div>
                  <div className="check-r">{q.blocking ? <Badge kind="blocker">BLOCKING</Badge> : <Badge kind="warn">NON-BLOCKING</Badge>}</div>
                </div>
              ))}
              {view.questions.some((q: any) => q.status === 'resolved') && (
                <div className="muted small" style={{ marginTop: 10 }}>
                  Answered: {view.questions.filter((q: any) => q.status === 'resolved').map((q: any) => q.id).join(', ')}
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="col" style={{ gap: 16 }}>
          <div className="card">
            <div className="card-head"><div className="t">Project record</div></div>
            <div className="card-pad">
              <dl className="kv" style={{ gridTemplateColumns: '112px minmax(0,1fr)' }}>
                <dt>Project</dt><dd>{meta.project}</dd>
                <dt>Client</dt><dd>{meta.client}</dd>
                <dt>P.O. / item</dt><dd>{meta.po} · Item {meta.item}</dd>
                <dt>Instruction</dt><dd>{meta.instructionItem}</dd>
                <dt>Quantity</dt><dd>{meta.qty}</dd>
                <dt>Release date</dt><dd>{meta.releaseDate}</dd>
                <dt>Revision</dt><dd><Badge kind="neutral">Rev {meta.revision}</Badge> {meta.provisional && <Badge kind="violet">provisional</Badge>}</dd>
                <dt>Sign-off</dt><dd>{signed ? <Badge kind="pass">Signed by {project.signoff.by}</Badge> : <Badge kind="warn">Pending</Badge>}</dd>
                <dt>Client issue</dt><dd>{issued ? <Badge kind="pass">Released {fmtDateTime(meta.issuedAt)}</Badge> : <Badge kind="neutral">Locked</Badge>}</dd>
                <dt>Updated</dt><dd className="small muted">{fmtDateTime(meta.updatedAt)}</dd>
              </dl>
            </div>
          </div>

          <div className="card">
            <div className="card-head"><div className="t">Requirement</div></div>
            <div className="card-pad">
              <div style={{ fontSize: 13, color: '#33475a', whiteSpace: 'pre-wrap' }}>{meta.requirement || '—'}</div>
            </div>
          </div>

          {!meta.provisional && (
            <div className="card">
              <div className="card-head">
                <div className="t">Compliance snapshot</div>
                <div className="s">Specification clauses vs the design basis overlay</div>
              </div>
              <div className="card-pad">
                <div className="row wrap gap-6">
                  {['MET', 'PARTIAL', 'NOT MET', 'CONFLICT', 'EVIDENCE', 'N/A'].map((k) => (
                    <span key={k} style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                      <StatusBadge status={k} /> <b className="mono">{view.compliance.summary[k] ?? 0}</b>
                    </span>
                  ))}
                </div>
                <div className="small muted" style={{ marginTop: 10 }}>
                  {view.compliance.summary.total} clauses · {view.compliance.summary.resolved} resolved by answers / confirmation
                </div>
                <button className="btn sm" style={{ marginTop: 10 }} onClick={() => go('documents')}>Open documents &amp; compliance →</button>
              </div>
            </div>
          )}

          <div className="card">
            <div className="card-head"><div className="t">Recent activity</div></div>
            <div className="card-pad" style={{ paddingTop: 6 }}>
              <div className="timeline">
                {project.audit.slice(0, 6).map((a: any) => (
                  <div key={a.id} className="tl-item">
                    <div className={`tl-dot ${a.kind}`} />
                    <div>
                      <div className="tl-a">{a.action}</div>
                      <div className="tl-d">{a.detail}</div>
                      <div className="tl-m">{a.actor} · {fmtDateTime(a.at)}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
