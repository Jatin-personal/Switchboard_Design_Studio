import { useEffect, useState } from 'react'
import { api, FullPayload } from '../api'
import { Act } from '../App'
import { Badge, Banner, CheckMark, fmtDateTime, LockIcon } from '../components/ui'

const EXPORTS: { kind: string; name: string; ext: string; desc: string }[] = [
  { kind: 'spec', name: 'Technical specification', ext: 'TXT', desc: 'Generated specification: ratings, construction, busbars, feeders, compliance & open items.' },
  { kind: 'review', name: 'Design basis — review sheet', ext: 'HTML', desc: 'One-page print-ready design basis with sources, answers, checks and open-item register.' },
  { kind: 'compliance', name: 'Compliance matrix', ext: 'CSV', desc: 'Every specification clause with the studio response and status.' },
  { kind: 'bom', name: 'Bill of materials', ext: 'CSV', desc: 'Quantities re-derived from the live design model; accessories from the package BOM.' },
  { kind: 'nameplates', name: 'Nameplate schedule', ext: 'CSV', desc: 'Feeder tag, device, cable, wiring and door reference per feeder.' },
  { kind: 'parameters', name: 'Parameter register', ext: 'CSV', desc: 'All extracted parameters with status, source file, page, clause and quote.' },
  { kind: 'questions', name: 'Questions & answers', ext: 'CSV', desc: 'Raised questions, recommended answers, engineer decisions and reasoning.' },
  { kind: 'drawings-pdf', name: 'Drawing set', ext: 'PDF', desc: 'Complete 19-sheet drawing set: GA (3), door layouts (7), nameplates (2) and SLD (7) at A3 / A4 paper size.' },
  { kind: 'ga-dxf', name: 'General arrangement', ext: 'DXF', desc: 'Editable DXF front elevation with panels, zones, devices, dimensions and title block.' },
  { kind: 'sld-dxf', name: 'Single line diagram', ext: 'DXF', desc: 'Single line diagram sheets as editable DXF layers.' },
  { kind: 'json', name: 'Design package (JSON)', ext: 'JSON', desc: 'Complete versioned design model, answers, sources and computed view.' },
]

export function Release({ data, act, go }: { data: FullPayload; act: Act; go: (s: any) => void }) {
  const { project, view } = data
  const pid = project.meta.id
  const meta = project.meta
  const signoff = project.signoff || { status: 'pending' }
  const signed = signoff.status === 'signed'
  const issued = !!meta.issued && signed
  const basis = view.designBasis
  const failed = (view.checks || []).filter((c: any) => c.status === 'fail')
  const openBlockers = (view.questions || []).filter((q: any) => q.status === 'open' && q.blocking)
  const unresolvedComp = (view.compliance?.items || []).filter((it: any) => ['CONFLICT', 'NOT MET'].includes(it.status) && !it.resolved)

  const [name, setName] = useState(() => localStorage.getItem('sds_engineer') || signoff.by || '')
  const [role, setRole] = useState(signoff.role || 'Design Engineer')
  const [note, setNote] = useState('')
  const [ack, setAck] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState<string | null>(null)

  useEffect(() => {
    if (signoff.by) setName((n) => n || signoff.by)
  }, [signoff.by])

  const run = async (key: string, fn: () => Promise<any>, okMsg: string) => {
    setBusy(key)
    const ok = await act(fn, okMsg)
    setBusy(null)
    return ok
  }

  const doSignoff = async () => {
    if (!name.trim() || !role.trim()) {
      window.alert('Enter your name and role to sign off.')
      return
    }
    if (failed.length && !ack) {
      window.alert('Failed checks must be resolved or explicitly acknowledged before sign-off.')
      return
    }
    localStorage.setItem('sds_engineer', name.trim())
    const ok = await run('signoff', () => api.signoff(pid, { name: name.trim(), role: role.trim(), note: note.trim(), acknowledge: ack }), `Signed off by ${name.trim()} — client issue can now be released`)
    if (ok) { setNote(''); setAck(false) }
  }
  const doWithdraw = async () => {
    await run('withdraw', () => api.withdraw(pid, name.trim() || 'Design Engineer', reason.trim() || 'Withdrawn by engineer.'), 'Sign-off withdrawn — revision returned to draft')
    setReason('')
  }
  const doIssue = async () => {
    await run('issue', () => api.issue(pid, name.trim() || signoff.by), `Rev ${meta.revision} released for client issue`)
  }
  const doWithdrawIssue = async () => {
    if (!window.confirm('Withdraw the client issue? Documents return to draft pending re-release.')) return
    await run('withdrawIssue', () => api.withdrawIssue(pid), 'Client issue withdrawn — document set returned to draft')
  }

  // ---- gating reasons
  const blockers: { label: string; ok: boolean; section?: string }[] = [
    { label: 'All blocking questions answered', ok: openBlockers.length === 0, section: 'questions' },
    { label: 'One-page design basis confirmed', ok: !!basis.confirmed, section: 'basis' },
    { label: 'Engineer sign-off recorded', ok: signed, section: 'release' },
    { label: 'Revision released for client issue', ok: issued, section: 'release' },
  ]
  const nextGate = blockers.find((b) => !b.ok)

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Review &amp; release</h2>
          <p>
            The engineer is the only one who can approve. Sign-off records the responsible person against the revision and acknowledges any failed checks; client issue
            stays locked until the revision is signed off and explicitly released. Any later change withdraws both and opens a new draft revision.
          </p>
        </div>
        <div className="row">
          <button className="btn" onClick={() => go('documents')}>Documents &amp; checks</button>
        </div>
      </div>

      {/* gate strip */}
      <div className="card card-pad" style={{ marginBottom: 16 }}>
        <div className="row wrap" style={{ gap: 18 }}>
          {blockers.map((b, i) => (
            <div key={i} className="row" style={{ gap: 8 }}>
              <span className={`check-ico ${b.ok ? 'pass' : 'open'}`}>{b.ok ? '✓' : i + 1}</span>
              <div>
                <div style={{ fontWeight: 700, fontSize: 13 }}>{b.label}</div>
                <div className="tiny muted">{b.ok ? 'done' : b.section === 'release' ? 'pending below' : 'pending'}</div>
              </div>
              {i < blockers.length - 1 && <span className="faint" style={{ marginLeft: 8 }}>→</span>}
            </div>
          ))}
          <span className="grow" />
          {issued ? <Badge kind="solid-green" lg>ISSUED TO CLIENT · Rev {meta.revision}</Badge> : signed ? <Badge kind="pass" lg>SIGNED OFF · NOT RELEASED</Badge> : <Badge kind="warn" lg>NOT SIGNED OFF</Badge>}
        </div>
      </div>

      <div className="grid g-side" style={{ alignItems: 'start', marginBottom: 16 }}>
        {/* left: sign-off + exports */}
        <div className="col" style={{ gap: 16 }}>
          <div className="card">
            <div className="card-head"><div className="t">Engineer sign-off</div><div className="s">Rev {meta.revision} · {signed ? `signed by ${signoff.by} on ${fmtDateTime(signoff.at)}` : 'not yet signed'}</div></div>
            <div className="card-pad">
              {!basis.confirmed && (
                <Banner kind="warn">
                  Confirm the <button className="btn link sm" style={{ padding: 0, fontWeight: 700 }} onClick={() => go('basis')}>one-page design basis</button> before signing off.
                </Banner>
              )}
              {failed.length > 0 && (
                <Banner kind="danger">
                  <b>{failed.length} failed check{failed.length > 1 ? 's' : ''}:</b>{' '}
                  {failed.map((c: any) => `${c.id} ${c.title} (${c.result})`).join('; ')}. Resolve them in the <button className="btn link sm" style={{ padding: 0, fontWeight: 700 }} onClick={() => go('design')}>design emulator</button> or acknowledge them as a recorded deviation below.
                </Banner>
              )}
              {unresolvedComp.length > 0 && (
                <Banner kind="info">
                  {unresolvedComp.length} unresolved compliance clause{unresolvedComp.length > 1 ? 's' : ''} (CONFLICT / NOT MET) will be listed as an open-item register in the issued documents.
                </Banner>
              )}
              {!signed ? (
                <div className="col" style={{ gap: 12 }}>
                  <div className="grid g2" style={{ gap: 12 }}>
                    <div className="field">
                      <label>Engineer name</label>
                      <input className="input" placeholder="e.g. A. Engineer" value={name} onChange={(e) => setName(e.target.value)} />
                    </div>
                    <div className="field">
                      <label>Role</label>
                      <input className="input" value={role} onChange={(e) => setRole(e.target.value)} placeholder="Design Engineer" />
                    </div>
                  </div>
                  <div className="field">
                    <label>Sign-off note</label>
                    <textarea className="input" placeholder="e.g. Reviewed against SLD REV3 and client clarifications; deviations noted." value={note} onChange={(e) => setNote(e.target.value)} />
                  </div>
                  {failed.length > 0 && (
                    <label className="row top" style={{ gap: 8, cursor: 'pointer', background: 'var(--red-soft)', border: '1px solid #f0c4c0', borderRadius: 9, padding: '10px 12px' }}>
                      <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} style={{ marginTop: 3 }} />
                      <span className="small">
                        <b>I acknowledge the failed checks</b> ({failed.map((c: any) => c.id).join(', ')}) and accept them as recorded deviations of Rev {meta.revision}. They remain visible in the issued documents.
                      </span>
                    </label>
                  )}
                  <div className="row">
                    <button className="btn green" disabled={!basis.confirmed || busy === 'signoff' || (failed.length > 0 && !ack)} onClick={doSignoff}>
                      {busy === 'signoff' ? 'Signing…' : `Sign off Rev ${meta.revision}`}
                    </button>
                    <span className="small muted">Records name, role, time, revision and acknowledged deviations in the audit log.</span>
                  </div>
                </div>
              ) : (
                <div className="col" style={{ gap: 12 }}>
                  <div className="stamp" style={{ alignSelf: 'flex-start' }}>
                    <span style={{ fontSize: 11, letterSpacing: '.1em' }}>SIGNED OFF</span>
                    <span style={{ fontSize: 13.5 }}>{signoff.by} · {signoff.role}</span>
                    <span style={{ fontSize: 11, fontWeight: 600 }}>{fmtDateTime(signoff.at)} · Rev {signoff.revision || meta.revision}</span>
                  </div>
                  {signoff.note && <div className="quote">“{signoff.note}”</div>}
                  {(signoff.acknowledgedFailures || []).length > 0 && (
                    <div className="small">
                      <b>Acknowledged failed checks:</b>{' '}
                      {signoff.acknowledgedFailures.map((c: any) => `${c.id} ${c.title} (${c.result})`).join('; ')}
                    </div>
                  )}
                  {typeof signoff.openComplianceCount === 'number' && (
                    <div className="small muted">{signoff.openComplianceCount} unresolved compliance clauses carried as open items.</div>
                  )}
                  {!issued ? (
                    <div className="row wrap">
                      <button className="btn primary" disabled={busy === 'issue'} onClick={doIssue}>{busy === 'issue' ? 'Releasing…' : `Release Rev ${meta.revision} for client issue`}</button>
                      <span className="small muted">Unlocks ISSUED exports below. Does not change the design.</span>
                    </div>
                  ) : (
                    <Banner kind="ok">
                      <b>Rev {meta.revision} is issued for client use</b> — released by {meta.issuedBy || signoff.by} on {fmtDateTime(meta.issuedAt)}. Documents exported in “Client issue” mode carry the ISSUED banner.
                    </Banner>
                  )}
                  <div className="row wrap" style={{ borderTop: '1px dashed var(--line-2)', paddingTop: 10 }}>
                    <input className="input" style={{ flex: 1, minWidth: 200 }} placeholder="Reason to withdraw sign-off" value={reason} onChange={(e) => setReason(e.target.value)} />
                    <button className="btn danger" disabled={busy === 'withdraw'} onClick={doWithdraw}>Withdraw sign-off</button>
                    {issued && <button className="btn" disabled={busy === 'withdrawIssue'} onClick={doWithdrawIssue}>Withdraw client issue</button>}
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-head">
              <div className="spread" style={{ flexWrap: 'wrap' }}>
                <div>
                  <div className="t">Exports</div>
                  <div className="s">
                    {issued
                      ? 'Client issue is unlocked: both DRAFT and ISSUED exports are available.'
                      : 'Drafts are always available with a DRAFT banner. Client issue exports are locked until the revision is signed off and released.'}
                  </div>
                </div>
                {issued ? <Badge kind="pass">ISSUE MODE UNLOCKED</Badge> : <Badge kind="warn"><LockIcon /> ISSUE MODE LOCKED</Badge>}
              </div>
            </div>
            <div style={{ marginTop: 10 }}>
              {EXPORTS.map((e) => (
                <div key={e.kind} className="export-row">
                  <div>
                    <div className="en">{e.name} <span className="faint mono tiny">.{e.ext.toLowerCase()}</span></div>
                    <div className="ed">{e.desc}</div>
                  </div>
                  <a className="btn sm" href={api.exportUrl(pid, e.kind, 'draft')} download>Draft</a>
                  {issued ? (
                    <a className="btn sm primary" href={api.exportUrl(pid, e.kind, 'issue')} download>Client issue</a>
                  ) : (
                    <button className="btn sm" disabled title="Sign off and release the revision to unlock client-issue exports">
                      <LockIcon /> Client issue
                    </button>
                  )}
                </div>
              ))}
            </div>
            <div className="card-pad small muted" style={{ borderTop: '1px solid var(--line-2)' }}>
              {nextGate
                ? `Next gate: ${nextGate.label}.`
                : 'All gates cleared — this revision is issued for client use.'}{' '}
              The drawing set PDF merges every sheet at A3 / A4 size; DXF exports are editable in CAD layers.
            </div>
          </div>
        </div>

        {/* right: revisions + audit */}
        <div className="col" style={{ gap: 16 }}>
          <div className="card">
            <div className="card-head"><div className="t">Revisions</div><div className="s">Every accepted answer change or model edit opens a new revision.</div></div>
            <div className="card-pad" style={{ paddingTop: 8 }}>
              {(project.revisions || []).slice().reverse().map((r: any) => (
                <div key={r.rev} className="check-row">
                  <span className={`check-ico ${r.rev === meta.revision ? 'warn' : 'open'}`}>{r.rev}</span>
                  <div>
                    <div className="check-t">{r.note}</div>
                    <div className="check-d">{r.actor} · {fmtDateTime(r.at)}</div>
                  </div>
                  {r.rev === meta.revision && <div className="check-r"><Badge kind="accent">CURRENT</Badge></div>}
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <div className="card-head"><div className="t">Audit log</div><div className="s">Who did what, when and why — {project.audit.length} entries, newest first.</div></div>
            <div className="card-pad" style={{ paddingTop: 10, maxHeight: 640, overflowY: 'auto' }}>
              <div className="timeline">
                {(project.audit || []).map((a: any) => (
                  <div key={a.id} className="tl-item">
                    <div className={`tl-dot ${a.kind}`} />
                    <div>
                      <div className="tl-a">{a.action}</div>
                      {a.detail && <div className="tl-d">» {a.detail}</div>}
                      <div className="tl-m">{a.actor} · {fmtDateTime(a.at)}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {failed.length > 0 && (
            <div className="card card-pad">
              <div className="t" style={{ fontWeight: 750, marginBottom: 8 }}>Failed checks ({failed.length})</div>
              {failed.map((c: any) => (
                <div key={c.id} className="row top" style={{ gap: 9, marginBottom: 8 }}>
                  <CheckMark status="fail" />
                  <div>
                    <div style={{ fontWeight: 650, fontSize: 13 }}>{c.title} <span className="faint mono tiny">{c.id}</span></div>
                    <div className="small muted">{c.detail}</div>
                    <div className="small" style={{ color: 'var(--red)', fontWeight: 600 }}>{c.result}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
