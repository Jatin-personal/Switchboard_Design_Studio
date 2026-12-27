import { useEffect, useMemo, useState } from 'react'
import { api, FullPayload } from '../api'
import { Act } from '../App'
import { Badge, CheckMark, ClaimLabel, StatusBadge, fmtDateTime, sourceShort } from '../components/ui'

type Tab = 'calculations' | 'compliance' | 'bom' | 'nameplates' | 'spec' | 'parameters' | 'questions' | 'review'

const COMP_STATUSES = ['ALL', 'MET', 'PARTIAL', 'NOT MET', 'CONFLICT', 'EVIDENCE', 'N/A']

export function Documents({ data, act, go }: { data: FullPayload; act: Act; go: (s: any) => void }) {
  const { project, view } = data
  const pid = project.meta.id
  const [tab, setTab] = useState<Tab>('calculations')
  const [group, setGroup] = useState('All')
  const [compStatus, setCompStatus] = useState('ALL')
  const [compQuery, setCompQuery] = useState('')
  const [onlyOpen, setOnlyOpen] = useState(false)
  const [spec, setSpec] = useState<string | null>(null)
  const [specErr, setSpecErr] = useState<string | null>(null)

  const stamp = `${project.meta.revision}:${project.meta.updatedAt}`
  const comp = view.compliance
  const calcs = view.calculations || []
  const groups = useMemo(() => Array.from(new Set(calcs.map((c: any) => c.group))), [calcs])

  useEffect(() => {
    if (tab !== 'spec') return
    let cancelled = false
    setSpec(null)
    setSpecErr(null)
    api
      .specText(pid, false)
      .then((t) => { if (!cancelled) setSpec(t) })
      .catch((e) => { if (!cancelled) setSpecErr(e instanceof Error ? e.message : 'Could not load the specification') })
    return () => { cancelled = true }
  }, [tab, pid, stamp])

  const shownCalcs = group === 'All' ? calcs : calcs.filter((c: any) => c.group === group)
  const compItems = (comp.items || []).filter((it: any) => {
    if (compStatus !== 'ALL' && it.status !== compStatus) return false
    if (onlyOpen && (it.resolved || !['CONFLICT', 'NOT MET', 'PARTIAL', 'EVIDENCE'].includes(it.status))) return false
    if (compQuery.trim()) {
      const q = compQuery.toLowerCase()
      if (!(`${it.clause} ${it.requirement} ${it.response} ${it.action}`.toLowerCase().includes(q))) return false
    }
    return true
  })

  const openCount = (comp.items || []).filter((it: any) => !it.resolved && ['CONFLICT', 'NOT MET'].includes(it.status)).length

  const tabs: { id: Tab; label: string; n?: number }[] = [
    { id: 'calculations', label: 'Calculations', n: calcs.length },
    { id: 'compliance', label: project.meta.provisional ? 'Compliance & checks' : 'Compliance matrix', n: comp.summary.total },
    { id: 'bom', label: 'Bill of materials', n: (view.bom || []).filter((r: any) => !r.isHeader).length },
    { id: 'nameplates', label: 'Nameplate schedule', n: (view.nameplates || []).length },
    { id: 'spec', label: 'Technical specification' },
    { id: 'parameters', label: 'Parameters CSV', n: (project.parameters || []).length },
    { id: 'questions', label: 'Questions & answers', n: view.questions.length },
    { id: 'review', label: 'Design basis (print)' },
  ]

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Documents &amp; checks</h2>
          <p>
            Everything on this page is generated live from the design model and labelled with what kind of number it is — calculated value, derating check, design estimate
            only, safety estimate — never presented as a certified result. Draft exports carry a DRAFT banner; client issue is gated in Review &amp; release.
          </p>
        </div>
      </div>

      <div className="tabs">
        {tabs.map((t) => (
          <button key={t.id} className={`tab ${tab === t.id ? 'on' : ''}`} onClick={() => setTab(t.id)}>
            {t.label}
            {t.n !== undefined && <span className="n ok">{t.n}</span>}
          </button>
        ))}
      </div>

      {/* ------------------------------------------------------------ calc */}
      {tab === 'calculations' && (
        <div>
          <div className="toolbar">
            <div className="seg">
              <button className={group === 'All' ? 'on' : ''} onClick={() => setGroup('All')}>All <span className="n">{calcs.length}</span></button>
              {groups.map((g: any) => (
                <button key={g} className={group === g ? 'on' : ''} onClick={() => setGroup(g)}>{g}</button>
              ))}
            </div>
            <span className="grow" />
            <span className="small muted">Fixed, auditable formulas applied to the recorded design basis and assumptions.</span>
          </div>
          <div className="grid g2">
            {shownCalcs.map((c: any) => (
              <div key={c.id} className={`card calc-card${c.status === 'fail' ? ' fail' : ''}`} style={c.status === 'fail' ? { borderColor: '#f0c4c0' } : undefined}>
                <div className="spread" style={{ alignItems: 'flex-start' }}>
                  <div>
                    <div className="tiny muted mono" style={{ fontWeight: 700, letterSpacing: '.05em' }}>{String(c.group).toUpperCase()} · {c.id}</div>
                    <div className="ct">{c.title}</div>
                  </div>
                  <ClaimLabel claim={c.claim} />
                </div>
                <div className="cm">
                  <b>{c.method}</b>{c.standard ? ` · ${c.standard}` : ''}
                </div>
                {c.inputs && c.inputs.length > 0 && (
                  <div className="calc-inputs">
                    {c.inputs.map((pair: any, i: number) => (
                      <div key={i}><span>{pair[0]}</span><b>{pair[1]}</b></div>
                    ))}
                  </div>
                )}
                <div className="calc-result">
                  <div>
                    <div className="tiny muted" style={{ fontWeight: 700, textTransform: 'uppercase', letterSpacing: '.05em' }}>Result</div>
                    <div className="cr">{c.result}</div>
                  </div>
                  <StatusBadge status={c.status} />
                </div>
                {c.note && <div className="calc-note">{c.note}</div>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ------------------------------------------------------ compliance */}
      {tab === 'compliance' && (
        <div className="card">
          <div className="card-pad" style={{ paddingBottom: 12 }}>
            <div className="row wrap gap-6">
              {COMP_STATUSES.map((s) => {
                const n = s === 'ALL' ? comp.summary.total : comp.summary[s] ?? 0
                return (
                  <button key={s} className={`chipbtn ${compStatus === s ? 'on' : ''}`} onClick={() => setCompStatus(s)}>
                    {s === 'ALL' ? 'All' : <StatusBadge status={s} />} <b className="mono" style={{ marginLeft: 5 }}>{n}</b>
                  </button>
                )
              })}
              <span className="grow" />
              <input className="input" style={{ width: 260 }} placeholder="Search clause, requirement, response…" value={compQuery} onChange={(e) => setCompQuery(e.target.value)} />
              <label className="row small" style={{ gap: 5, cursor: 'pointer' }}>
                <input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} /> Open items only
              </label>
            </div>
            <div className="small muted" style={{ marginTop: 8 }}>
              {project.meta.provisional
                ? 'For a provisional project the compliance matrix is replaced by the design checks — each check is one row.'
                : `Supplier compliance matrix from the client document package, with responses overlaid from recorded engineer answers. ${comp.summary.resolved} of ${comp.summary.total} clauses resolved; ${openCount} unresolved CONFLICT / NOT MET clauses are carried into the issue as an open-item register.`}
            </div>
          </div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th style={{ width: 78 }}>Clause</th>
                  <th style={{ width: '30%' }}>Requirement</th>
                  <th>Studio response</th>
                  <th style={{ width: 110 }}>Status</th>
                  <th style={{ width: '22%' }}>Action / open item</th>
                  <th className="num" style={{ width: 52 }}>Page</th>
                </tr>
              </thead>
              <tbody>
                {compItems.map((it: any, i: number) => (
                  <tr key={it.id || i}>
                    <td className="mono" style={{ fontWeight: 700 }}>{it.clause}</td>
                    <td>{it.requirement}</td>
                    <td>
                      {it.response}
                      {it.resolved && <div style={{ marginTop: 4 }}><Badge kind="pass">RESOLVED BY ANSWER</Badge> <span className="small muted">{it.resolution || ''}</span></div>}
                    </td>
                    <td><StatusBadge status={it.status} /></td>
                    <td className="small">{it.action}</td>
                    <td className="num muted">{it.page ?? '—'}</td>
                  </tr>
                ))}
                {compItems.length === 0 && <tr><td colSpan={6} className="empty">No clauses match this filter.</td></tr>}
              </tbody>
            </table>
          </div>
          <div className="card-pad row" style={{ borderTop: '1px solid var(--line-2)' }}>
            <a className="btn sm" href={api.exportUrl(pid, 'compliance', 'draft')}>Download draft CSV</a>
            <span className="small muted">Reflects Rev {project.meta.revision} at the time of download.</span>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------- bom */}
      {tab === 'bom' && (
        <div className="card">
          <div className="card-pad" style={{ paddingBottom: 10 }}>
            <div className="row wrap" style={{ justifyContent: 'space-between' }}>
              <div>
                <div className="t" style={{ fontWeight: 750 }}>Bill of materials · {view.bomHeader?.generatedFrom || `Rev ${project.meta.revision}`}</div>
                <div className="small muted" style={{ marginTop: 3, maxWidth: 860 }}>{view.bomHeader?.note}</div>
              </div>
              <a className="btn sm" href={api.exportUrl(pid, 'bom', 'draft')}>Download draft CSV</a>
            </div>
          </div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th className="num" style={{ width: 44 }}>#</th>
                  <th>Description</th>
                  <th>Rating / size</th>
                  <th>Make</th>
                  <th className="num">Qty</th>
                  <th>Location / tag</th>
                  <th style={{ width: 110 }}>Basis</th>
                </tr>
              </thead>
              <tbody>
                {(view.bom || []).map((r: any, i: number) =>
                  r.isHeader ? (
                    <tr key={i} className="group"><td colSpan={7}>{r.category ? `${r.category} — ` : ''}{r.title}</td></tr>
                  ) : (
                    <tr key={i}>
                      <td className="num mono muted">{r.sl ?? '—'}</td>
                      <td>{r.description}</td>
                      <td>{r.rating}</td>
                      <td>{r.make}</td>
                      <td className="num mono" style={{ fontWeight: 700 }}>{r.qty}</td>
                      <td className="small">{r.location}</td>
                      <td>{r.status ? <Badge kind={/confirm|tbc/i.test(String(r.status)) ? 'warn' : /deriv/i.test(String(r.status)) ? 'answered' : 'neutral'}>{r.status}</Badge> : '—'}</td>
                    </tr>
                  ),
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------ nameplates */}
      {tab === 'nameplates' && (
        <div className="card">
          <div className="card-pad" style={{ paddingBottom: 10 }}>
            <div className="row wrap" style={{ justifyContent: 'space-between' }}>
              <div>
                <div className="t" style={{ fontWeight: 750 }}>Feeder nameplate schedule</div>
                <div className="small muted">Generated from the feeder list in the live model. Type-B nameplates engrave the feeder tag, device, cable size and door reference.</div>
              </div>
              <a className="btn sm" href={api.exportUrl(pid, 'nameplates', 'draft')}>Download draft CSV</a>
            </div>
          </div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th className="num">SL</th>
                  <th>Feeder</th>
                  <th>Comp</th>
                  <th>Device / type</th>
                  <th>Description</th>
                  <th>NP type</th>
                  <th>Wiring</th>
                  <th>Cable</th>
                  <th>Door</th>
                </tr>
              </thead>
              <tbody>
                {(view.nameplates || []).map((n: any, i: number) => (
                  <tr key={i}>
                    <td className="num mono muted">{n.sl}</td>
                    <td><b>{n.feeder}</b></td>
                    <td className="mono">{n.compCode}</td>
                    <td>{n.type}</td>
                    <td className="small">{n.description}</td>
                    <td><Badge kind="neutral">{n.npType}</Badge></td>
                    <td className="mono small">{n.wiring}</td>
                    <td className="small">{n.cable}</td>
                    <td>{n.door}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------------ spec */}
      {tab === 'spec' && (
        <div>
          <div className="toolbar">
            <Badge kind="warn">DRAFT FOR REVIEW</Badge>
            <span className="small muted">Generated text specification for the current model revision. The client issue version is only available after sign-off and release.</span>
            <span className="grow" />
            <a className="btn sm" href={api.exportUrl(pid, 'spec', 'draft')}>Download draft (.txt)</a>
            <button className="btn sm" onClick={() => window.open(`/api/projects/${pid}/documents/spec`, '_blank')}>Open in new tab</button>
          </div>
          {specErr ? (
            <div className="card empty">{specErr}</div>
          ) : spec === null ? (
            <div className="card empty">Generating specification…</div>
          ) : (
            <div className="spec-view">{spec}</div>
          )}
        </div>
      )}

      {/* ------------------------------------------------------ parameters */}
      {tab === 'parameters' && (
        <div className="card">
          <div className="card-pad row wrap" style={{ justifyContent: 'space-between' }}>
            <div className="small muted">Complete parameter register with provenance. Same content as the CSV export.</div>
            <a className="btn sm" href={api.exportUrl(pid, 'parameters', 'draft')}>Download draft CSV</a>
          </div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead>
                <tr><th>ID</th><th>Category</th><th>Parameter</th><th>Value</th><th>Status</th><th>Source</th><th>Quote</th></tr>
              </thead>
              <tbody>
                {(project.parameters || []).map((p: any) => (
                  <tr key={p.id}>
                    <td className="mono tiny muted">{p.id}</td>
                    <td className="small">{p.category}</td>
                    <td style={{ fontWeight: 600 }}>{p.label}</td>
                    <td>{p.status === 'missing' ? <i className="muted">TBC</i> : <>{p.value}{p.unit ? ` ${p.unit}` : ''}</>}</td>
                    <td><StatusBadge status={p.status} /></td>
                    <td className="small">{p.source?.file ? <>{p.source.file}{p.source.page ? ` · p.${p.source.page}` : ''}{p.source.clause ? ` · ${p.source.clause}` : ''}</> : '—'}</td>
                    <td className="small muted" style={{ maxWidth: 320 }}>{p.source?.quote || ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ------------------------------------------------------- questions */}
      {tab === 'questions' && (
        <div className="card">
          <div className="card-pad row wrap" style={{ justifyContent: 'space-between' }}>
            <div className="small muted">Questions raised by the studio, the engineer's recorded answer and the reasoning behind each recommendation.</div>
            <a className="btn sm" href={api.exportUrl(pid, 'questions', 'draft')}>Download draft CSV</a>
          </div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead>
                <tr><th>ID</th><th>Question</th><th>Type</th><th>Blocking</th><th>Recommended</th><th>Answer</th><th>Answered by</th><th>Why it matters</th></tr>
              </thead>
              <tbody>
                {view.questions.map((q: any) => (
                  <tr key={q.id}>
                    <td className="mono" style={{ fontWeight: 700 }}>{q.id}</td>
                    <td style={{ fontWeight: 600 }}>{q.title}<div className="small muted">{q.question}</div></td>
                    <td className="small">{q.type}</td>
                    <td>{q.blocking ? <Badge kind="blocker">BLOCKING</Badge> : <Badge kind="neutral">optional</Badge>}</td>
                    <td className="small">{q.options?.find((o: any) => String(o.value) === String(q.recommended))?.label ?? (q.recommended ?? '—')}</td>
                    <td>
                      {q.status === 'resolved' ? (
                        <><Badge kind="pass">ANSWERED</Badge> <b>{q.answerLabel || `${q.answer}${q.unit ? ' ' + q.unit : ''}`}</b>{q.note && <div className="small muted">{q.note}</div>}</>
                      ) : (
                        <Badge kind="warn">OPEN</Badge>
                      )}
                    </td>
                    <td className="small">{q.status === 'resolved' ? <>{q.answeredBy}<div className="tiny muted">{fmtDateTime(q.answeredAt)}</div></> : '—'}</td>
                    <td className="small muted" style={{ maxWidth: 360 }}>{q.why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* ---------------------------------------------------------- review */}
      {tab === 'review' && (
        <div>
          <div className="toolbar">
            <Badge kind="warn">DRAFT FOR REVIEW</Badge>
            <span className="small muted">Print-ready one-page design basis with sources, answers and the open-item register. Use the browser print dialog to save as PDF.</span>
            <span className="grow" />
            <a className="btn sm" href={api.exportUrl(pid, 'review', 'draft')}>Download draft HTML</a>
            <a className="btn sm" href={`/api/projects/${pid}/documents/review?issued=false`} target="_blank" rel="noreferrer">Open in new tab</a>
          </div>
          <div className="iframe-wrap">
            <iframe key={stamp} title="Design basis review sheet" src={`/api/projects/${pid}/documents/review?issued=false&v=${encodeURIComponent(stamp)}`} />
          </div>
        </div>
      )}
    </div>
  )
}
