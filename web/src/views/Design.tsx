import { useEffect, useState } from 'react'
import { api, FullPayload } from '../api'
import { Act } from '../App'
import { Badge } from '../components/ui'
import { Emulator } from '../components/Emulator'

type Tab = 'emulator' | 'sld' | 'ga' | 'doors'

export function Design({ data, act, go }: { data: FullPayload; act: Act; go: (s: any) => void }) {
  const { project, view, drawings } = data
  const pid = project.meta.id
  const panels = project.model.panels
  const [tab, setTab] = useState<Tab>('emulator')
  const [sheet, setSheet] = useState(1)
  const [panelId, setPanelId] = useState('1F')
  const stamp = `${project.meta.revision}:${project.meta.updatedAt}`
  const sheets = drawings || []

  useEffect(() => {
    if (sheets.length && !sheets.some((s: any) => s.id === sheet)) setSheet(sheets[0].id)
  }, [sheets, sheet])
  useEffect(() => {
    if (panels.length && !panels.some((p: any) => p.id === panelId)) setPanelId(panels[0].id)
  }, [panels.length, panelId])

  const curPanel = panels.find((p: any) => p.id === panelId)

  return (
    <div>
      <div className="page-head">
        <div>
          <h2>Design &amp; 3D emulator</h2>
          <p>
            The single line diagram, general arrangement and door layouts are drawn from the same versioned design model as the 3D emulator. Change a rating, add a spare or
            move a feeder — everything below, the checks and the documents are regenerated.
          </p>
        </div>
        <div className="row">
          <Badge kind="neutral">Model Rev {project.meta.revision}</Badge>
          {project.meta.provisional && <Badge kind="violet">PROVISIONAL ARRANGEMENT</Badge>}
        </div>
      </div>

      <div className="tabs">
        <button className={`tab ${tab === 'emulator' ? 'on' : ''}`} onClick={() => setTab('emulator')}>3D emulator &amp; test levers</button>
        <button className={`tab ${tab === 'sld' ? 'on' : ''}`} onClick={() => setTab('sld')}>Single line diagram <span className="n ok">{sheets.length}</span></button>
        <button className={`tab ${tab === 'ga' ? 'on' : ''}`} onClick={() => setTab('ga')}>General arrangement</button>
        <button className={`tab ${tab === 'doors' ? 'on' : ''}`} onClick={() => setTab('doors')}>Door layouts <span className="n ok">{panels.length}</span></button>
      </div>

      {tab === 'emulator' && <Emulator data={data} act={act} go={go} />}

      {tab === 'sld' && (
        <div>
          <div className="toolbar">
            <div className="seg">
              {sheets.map((s: any) => (
                <button key={s.id} className={sheet === s.id ? 'on' : ''} onClick={() => setSheet(s.id)}>{s.label} · {s.title}</button>
              ))}
            </div>
            <span className="grow" />
            <a className="btn sm" href={api.drawingUrl(pid, 'sld', sheet, stamp)} target="_blank" rel="noreferrer">Open SVG in new tab</a>
          </div>
          <div className="sheet">
            <img src={api.drawingUrl(pid, 'sld', sheet, stamp)} alt={`Single line diagram sheet ${sheet}`} />
            <div className="sheet-cap">
              <span>
                {(sheets.find((s: any) => s.id === sheet) || {}).title} · generated from the design model (Rev {project.meta.revision}) — busbar, breakers, CTs, relays, cables and labels read from the model, not the source drawing.
              </span>
              <span className="nowrap">Sheet {sheet} of {sheets.length}</span>
            </div>
          </div>
        </div>
      )}

      {tab === 'ga' && (
        <div>
          <div className="sheet">
            <img src={api.drawingUrl(pid, 'ga', 'front', stamp)} alt="General arrangement front view" />
            <div className="sheet-cap">
              <span>
                Front elevation · {panels.length} panels · {panels.reduce((n: number, p: any) => n + p.widthMm, 0)} mm overall · heights, zones, depth groups and shipping sections
                derived from the model.
              </span>
              <a className="btn sm" href={api.drawingUrl(pid, 'ga', 'front', stamp)} target="_blank" rel="noreferrer">Open SVG in new tab</a>
            </div>
          </div>
        </div>
      )}

      {tab === 'doors' && (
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
                  <b>{curPanel.id} — {curPanel.name}</b> · {curPanel.widthMm} × {curPanel.depthMm} × {curPanel.heightMm} mm · {curPanel.type} · door {curPanel.doorType} ·{' '}
                  {(project.model.feeders || []).filter((f: any) => f.panelId === curPanel.id).length} compartments · operating-height limit in force {view.levers ? '' : ''}
                  {view.checks?.find((c: any) => /height/i.test(c.title))?.result || '—'}
                </span>
                <span className="nowrap">Same layout data as the 3D emulator</span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
