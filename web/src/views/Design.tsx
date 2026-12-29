import { useEffect, useState } from 'react'
import { api, FullPayload } from '../api'
import { Act } from '../App'
import { Badge } from '../components/ui'
import { Emulator } from '../components/Emulator'

type Tab = 'emulator' | 'ga' | 'dl' | 'np' | 'sld'

const SERIES_ORDER: { key: string; tab: Tab; label: string }[] = [
  { key: 'ga', tab: 'ga', label: 'General arrangement' },
  { key: 'dl', tab: 'dl', label: 'Door layouts' },
  { key: 'np', tab: 'np', label: 'Nameplates' },
  { key: 'sld', tab: 'sld', label: 'Single line diagram' },
]

export function Design({ data, act, go }: { data: FullPayload; act: Act; go: (s: any) => void }) {
  const { project, view, drawings, drawingGroups } = data
  const pid = project.meta.id
  const panels = project.model.panels
  const [tab, setTab] = useState<Tab>('emulator')
  const [sel, setSel] = useState<Record<string, number>>({ ga: 2, dl: 4, np: 1, nplist: 1, sld: 1 })
  const [panelId, setPanelId] = useState('1F')
  const [note, setNote] = useState('')
  const [severity, setSeverity] = useState<'major' | 'minor'>('major')
  const [fbBusy, setFbBusy] = useState(false)
  const feedback = project.feedback || []
  const stamp = `${project.meta.revision}:${project.meta.updatedAt}`
  const groups = (drawingGroups && drawingGroups.length ? drawingGroups : null) || [{ series: 'sld', seriesLabel: 'SLD', seriesName: 'Single line diagram', sheets: drawings || [] }]
  const golden = groups.length > 1 && groups.some((g: any) => g.series === 'ga')
  const groupOf = (k: string) => (groups.find((g: any) => g.series === k) as any) || null
  const count = (k: string) => (groupOf(k)?.sheets || []).length
  const npGroup = groupOf('np')
  const nplistGroup = groupOf('nplist')

  useEffect(() => {
    if (panels.length && !panels.some((p: any) => p.id === panelId)) setPanelId(panels[0].id)
  }, [panels.length, panelId])

  // clamp selected sheet when the sheet list changes (e.g. panels added/removed)
  useEffect(() => {
    for (const g of groups) {
      const max = (g.sheets || []).length
      if (max && (sel[g.series] || 1) > max) setSel((s) => ({ ...s, [g.series]: max }))
    }
  })

  const curPanel = panels.find((p: any) => p.id === panelId)

  const target = tab === 'emulator' ? '3d-emulator' : tab === 'np' ? `np-${sel.np || 1}` : `${tab}-${sel[tab] || 1}`
  const sendFeedback = async () => {
    if (!note.trim()) return
    setFbBusy(true)
    const ok = await act(
      () => api.feedback(pid, { scope: tab === 'emulator' ? 'general' : 'drawing', target, note: note.trim(), engineer: localStorage.getItem('sds_engineer') || 'Design Engineer', severity }),
      'Review comment recorded — studio memory updated',
    )
    setFbBusy(false)
    if (ok) setNote('')
  }

  /** sheet viewer for a golden series group */
  const GroupViewer = ({ seriesKey, caption }: { seriesKey: string; caption: string }) => {
    const g = groupOf(seriesKey)
    if (!g) return null
    const sheets = g.sheets || []
    const n = Math.min(sel[seriesKey] || 1, Math.max(1, sheets.length))
    const cur = sheets.find((s: any) => s.n === n) || sheets[0] || {}
    const url = api.drawingUrl(pid, seriesKey as any, n, stamp)
    return (
      <div>
        <div className="toolbar">
          <div className="seg">
            {sheets.map((s: any) => (
              <button key={s.n} className={n === s.n ? 'on' : ''} onClick={() => setSel((v) => ({ ...v, [seriesKey]: s.n }))} title={s.title}>
                {s.label}{seriesKey === 'np' || seriesKey === 'nplist' ? '' : ` · ${s.title.replace(/^(Index — summary of amendments|Legend sheet.*)$/, (m: string) => (m.startsWith('Index') ? 'Index' : m.startsWith('Legend sheet — ') ? m.replace('Legend sheet — ', 'Legend: ') : 'Legend'))}`}
              </button>
            ))}
          </div>
          <span className="grow" />
          <span className="mono tiny muted nowrap">{cur.drawingNo} · {cur.paper}</span>
          <a className="btn sm" href={url} target="_blank" rel="noreferrer">Open SVG in new tab</a>
        </div>
        <div className="sheet">
          <img src={url} alt={`${g.seriesName} ${cur.label || ''}`} />
          <div className="sheet-cap">
            <span>{cur.title} · {caption}</span>
            <span className="nowrap">Sheet {n} of {sheets.length}</span>
          </div>
        </div>
      </div>
    )
  }

  const goldCaption = `generated from the design model (Rev ${project.meta.revision}) — geometry, labels and tables read from the model`

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Design drawings &amp; 3D emulator</h2>
          <p>
            The general arrangement, door layouts, nameplates and single line diagram are drawn from the same versioned design model as the 3D emulator. Change a rating,
            add a spare or move a feeder — everything below, the checks and the documents are regenerated in the issued sheet format.
          </p>
        </div>
        <div className="row">
          <Badge kind="neutral">Model Rev {project.meta.revision}</Badge>
          {project.meta.provisional && <Badge kind="violet">PROVISIONAL ARRANGEMENT</Badge>}
        </div>
      </div>

      <div className="tabs">
        <button className={`tab ${tab === 'emulator' ? 'on' : ''}`} onClick={() => setTab('emulator')}>3D emulator &amp; test levers</button>
        {golden && (
          <button className={`tab ${tab === 'ga' ? 'on' : ''}`} onClick={() => setTab('ga')}>
            General arrangement <span className="n ok">{count('ga')}</span>
          </button>
        )}
        {golden ? (
          <button className={`tab ${tab === 'dl' ? 'on' : ''}`} onClick={() => setTab('dl')}>
            Door layouts <span className="n ok">{count('dl')}</span>
          </button>
        ) : (
          <button className={`tab ${tab === 'ga' ? 'on' : ''}`} onClick={() => setTab('ga')}>General arrangement</button>
        )}
        {!golden && (
          <button className={`tab ${tab === 'dl' ? 'on' : ''}`} onClick={() => setTab('dl')}>Door layouts <span className="n ok">{panels.length}</span></button>
        )}
        {golden && count('np') > 0 && (
          <button className={`tab ${tab === 'np' ? 'on' : ''}`} onClick={() => setTab('np')}>
            Nameplates <span className="n ok">{count('np') + count('nplist')}</span>
          </button>
        )}
        <button className={`tab ${tab === 'sld' ? 'on' : ''}`} onClick={() => setTab('sld')}>
          Single line diagram <span className="n ok">{count('sld')}</span>
        </button>
      </div>

      {tab === 'emulator' && <Emulator data={data} act={act} go={go} />}

      {tab === 'sld' && (
        golden ? <GroupViewer seriesKey="sld" caption={goldCaption} /> : (
          <div>
            <div className="toolbar">
              <div className="seg">
                {(groups[0].sheets || []).map((s: any) => (
                  <button key={s.id} className={sel.sld === s.id ? 'on' : ''} onClick={() => setSel((v) => ({ ...v, sld: s.id }))}>{s.label} · {s.title}</button>
                ))}
              </div>
              <span className="grow" />
              <a className="btn sm" href={api.drawingUrl(pid, 'sld', sel.sld, stamp)} target="_blank" rel="noreferrer">Open SVG in new tab</a>
            </div>
            <div className="sheet">
              <img src={api.drawingUrl(pid, 'sld', sel.sld, stamp)} alt={`Single line diagram sheet ${sel.sld}`} />
              <div className="sheet-cap">
                <span>
                  {((groups[0].sheets || []).find((s: any) => s.id === sel.sld) || {}).title} · generated from the design model (Rev {project.meta.revision}).
                </span>
                <span className="nowrap">Sheet {sel.sld} of {(groups[0].sheets || []).length}</span>
              </div>
            </div>
          </div>
        )
      )}

      {tab === 'ga' && (
        golden ? <GroupViewer seriesKey="ga" caption={goldCaption} /> : (
          <div className="sheet">
            <img src={api.drawingUrl(pid, 'ga', 'front', stamp)} alt="General arrangement front view" />
            <div className="sheet-cap">
              <span>
                Front elevation · {panels.length} panels · {panels.reduce((n: number, p: any) => n + p.widthMm, 0)} mm overall · heights, zones, depth groups and shipping sections derived
                from the model.
              </span>
              <a className="btn sm" href={api.drawingUrl(pid, 'ga', 'front', stamp)} target="_blank" rel="noreferrer">Open SVG in new tab</a>
            </div>
          </div>
        )
      )}

      {tab === 'dl' && (
        golden ? <GroupViewer seriesKey="dl" caption={goldCaption + ' · doors D21–D29 and D1/D2 mapped to panels ' + panels.map((p: any) => p.id).join(', ')} /> : (
          <div>
            <div className="toolbar">
              <div className="row wrap gap-6">
                {panels.map((p: any) => (
                  <button key={p.id} className={`chipbtn ${panelId === p.id ? 'on' : ''}`} onClick={() => setPanelId(p.id)} title={`${p.name} · ${p.widthMm} mm`}>{p.id}</button>
                ))}
              </div>
              <span className="grow" />
              <a className="btn sm" href={api.drawingUrl(pid, 'door', panelId, stamp)} target="_blank" rel="noreferrer">Open SVG in new tab</a>
            </div>
            {curPanel && (
              <div className="sheet">
                <img src={api.drawingUrl(pid, 'door', panelId, stamp)} alt={`Door layout ${panelId}`} />
                <div className="sheet-cap">
                  <span>
                    <b>{curPanel.id} — {curPanel.name}</b> · {curPanel.widthMm} × {curPanel.depthMm} × {curPanel.heightMm} mm · {curPanel.type} · door {curPanel.doorType}
                  </span>
                  <span className="nowrap">Same layout data as the 3D emulator</span>
                </div>
              </div>
            )}
          </div>
        )
      )}

      {tab === 'np' && golden && (
        <div>
          <GroupViewer seriesKey="np" caption={`${npGroup?.area || ''} · engraved nameplate details, sizes, holes, letter heights and the board nameplate register`} />
          {count('nplist') > 0 && (
            <div style={{ marginTop: 18 }}>
              <GroupViewer seriesKey="nplist" caption={`${nplistGroup?.area || ''} · one row per feeder: type, rating, description, nameplate type, wiring scheme and cable size`} />
            </div>
          )}
        </div>
      )}

      <div className="card card-pad" style={{ marginTop: 18 }}>
        <div className="row wrap" style={{ gap: 10, alignItems: 'baseline' }}>
          <b>Review comment</b>
          <span className="small muted">Tell the studio what to improve on this sheet or output. Comments are kept with the project and counted in studio memory, so the next iteration applies them.</span>
        </div>
        <div className="row wrap" style={{ gap: 8, marginTop: 10 }}>
          <input
            className="input"
            style={{ flex: 1, minWidth: 260 }}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !fbBusy) sendFeedback() }}
            placeholder={`e.g. on ${target}: show the cable gland plate on the GA floor plan`}
            disabled={fbBusy}
          />
          <select className="input" style={{ width: 110 }} value={severity} onChange={(e) => setSeverity(e.target.value === 'minor' ? 'minor' : 'major')} disabled={fbBusy}>
            <option value="major">Major</option>
            <option value="minor">Minor</option>
          </select>
          <button className="btn primary" disabled={fbBusy || !note.trim()} onClick={sendFeedback}>{fbBusy ? 'Recording…' : 'Record comment'}</button>
        </div>
        {feedback.length > 0 && (
          <div style={{ marginTop: 12, display: 'grid', gap: 6 }}>
            {feedback.slice().reverse().slice(0, 6).map((f: any) => (
              <div key={f.id} className="small">
                <span className="mono tiny muted">{f.id} · {String(f.at || '').slice(0, 10)} · {f.scope}{f.target ? ' ' + f.target : ''}{f.recurrence > 1 ? ` · seen ${f.recurrence}×` : ''}</span>{' '}
                <span>{f.note}</span> <span className="muted">— {f.by}</span>
              </div>
            ))}
            {feedback.length > 6 && <div className="tiny muted">+ {feedback.length - 6} earlier comment(s)</div>}
          </div>
        )}
      </div>
    </div>
  )
}