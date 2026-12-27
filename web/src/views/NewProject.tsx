import { useRef, useState } from 'react'
import { api, ApiError } from '../api'
import { Badge } from '../components/ui'

const ACCEPT = '.pdf,.xlsx,.xlsm,.txt,.md,.csv,.json'

function humanSize(n: number) {
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / 1024 / 1024).toFixed(2)} MB`
}

export function NewProject({ onCreated, onCancel }: { onCreated: (pid: string) => void; onCancel: () => void }) {
  const [name, setName] = useState('')
  const [requirement, setRequirement] = useState('')
  const [files, setFiles] = useState<File[]>([])
  const [over, setOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const addFiles = (list: FileList | File[]) => {
    const incoming = Array.from(list)
    setFiles((cur) => {
      const merged = [...cur]
      for (const f of incoming) {
        if (!merged.some((x) => x.name === f.name && x.size === f.size)) merged.push(f)
      }
      return merged
    })
  }

  const submit = async () => {
    if (!requirement.trim() && files.length === 0) {
      setError('Type or paste a requirement, attach at least one document, or both. The studio cannot ask questions about an empty brief.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const res = await api.createProject(name.trim() || 'Untitled switchboard project', requirement.trim(), files)
      if (res?.id) onCreated(res.id)
      else setError('The project was created but no id was returned.')
    } catch (e) {
      setError(e instanceof ApiError ? e.message : e instanceof Error ? e.message : 'Could not create the project')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="main">
      <header className="topbar">
        <div>
          <div className="title">New project from documents</div>
          <div className="sub">First proof of the studio: upload a specification, get back a parameter list with sources and the questions that matter.</div>
        </div>
        <div className="spacer" />
        <button className="btn" onClick={onCancel}>Cancel</button>
      </header>
      <div className="content">
        <div className="content-inner" style={{ maxWidth: 1040 }}>
          <div className="grid g-side" style={{ alignItems: 'start' }}>
            <div className="col" style={{ gap: 16 }}>
              <div className="card card-pad">
                <div className="card-head" style={{ padding: 0, marginBottom: 12 }}>
                  <div className="t">1 · What is being built?</div>
                  <div className="s">Type the requirement or paste the client's brief. The studio looks for ratings, fault level, transformer, ambient, IP, form of separation, board type, busbar and incomer, and shows where each value came from.</div>
                </div>
                <div className="col" style={{ gap: 12 }}>
                  <div className="field">
                    <label>Project name</label>
                    <input className="input" placeholder="e.g. Water treatment plant MCC — Package 3" value={name} onChange={(e) => setName(e.target.value)} disabled={busy} />
                  </div>
                  <div className="field">
                    <label>Requirement / brief</label>
                    <textarea
                      className="input"
                      style={{ minHeight: 150 }}
                      placeholder={'Example:\nProvide a 415 V, 50 Hz switchboard for a 1600 kVA transformer. Fault level 50 kA for 1 s, ambient 45 C, IP42, Form 4b, busbar 2 x 80 x 10 mm Al. Incomer 2500 A.'}
                      value={requirement}
                      onChange={(e) => setRequirement(e.target.value)}
                      disabled={busy}
                    />
                  </div>
                </div>
              </div>

              <div className="card card-pad">
                <div className="card-head" style={{ padding: 0, marginBottom: 12 }}>
                  <div className="t">2 · Attach the documents you have</div>
                  <div className="s">PDF, XLSX, TXT, MD, CSV or JSON, up to 25 MB each. PDFs must contain selectable text — image-only pages are not read and will leave values marked TBC. An XLSX sheet with a load list is turned into feeders plus a “which feeder list governs?” question.</div>
                </div>
                <div
                  className={`dropzone ${over ? 'over' : ''}`}
                  onDragOver={(e) => { e.preventDefault(); setOver(true) }}
                  onDragLeave={() => setOver(false)}
                  onDrop={(e) => { e.preventDefault(); setOver(false); if (e.dataTransfer.files?.length) addFiles(e.dataTransfer.files) }}
                  onClick={() => inputRef.current?.click()}
                  style={{ cursor: 'pointer' }}
                >
                  <input ref={inputRef} type="file" multiple accept={ACCEPT} onChange={(e) => { if (e.target.files) addFiles(e.target.files); e.target.value = '' }} />
                  <div style={{ fontWeight: 700, fontSize: 14.5 }}>Drop files here or click to browse</div>
                  <div className="small muted" style={{ marginTop: 4 }}>Typical: customer technical specification · SLD · load list · design instruction sheet</div>
                </div>
                {files.length > 0 && (
                  <div className="row wrap gap-6" style={{ marginTop: 12 }}>
                    {files.map((f, i) => (
                      <span key={i} className="file-pill">
                        <span>{f.name} <span className="muted">· {humanSize(f.size)}</span></span>
                        <button type="button" aria-label={`Remove ${f.name}`} onClick={() => setFiles((cur) => cur.filter((_, j) => j !== i))}>×</button>
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {error && <div className="banner danger"><span>⛔</span><div>{error}</div></div>}

              <div className="row">
                <button className="btn primary" disabled={busy} onClick={submit}>{busy ? 'Reading documents…' : 'Create project & read documents'}</button>
                <button className="btn" disabled={busy} onClick={onCancel}>Cancel</button>
                {busy && <span className="small muted">Reading the documents, listing parameters with sources, raising questions and building a provisional starter model…</span>}
              </div>
            </div>

            <div className="col" style={{ gap: 14 }}>
              <div className="card card-pad">
                <div className="t" style={{ fontWeight: 750, marginBottom: 8 }}>What happens next</div>
                <div className="col small" style={{ gap: 9 }}>
                  <div><b>1. Sources are recorded.</b> Every extracted value carries the file name, page or cell and the matching quote. If you typed it, the source is “Requirement (typed)”.</div>
                  <div><b>2. Conflicts become questions.</b> If two documents disagree (e.g. ambient 45 °C vs 50 °C), both are shown and a blocking or non-blocking question is raised — the studio never picks one silently.</div>
                  <div><b>3. Missing inputs stay TBC.</b> Missing transformer impedance, auxiliary busbar or shipping sections become questions with a recommendation and the reasoning behind it.</div>
                  <div><b>4. A provisional starter model is built.</b> Panels, an incomer, breaker groups and shipping sections are laid out provisionally and clearly labelled PROVISIONAL — it is a starting point for the emulator, not a verified factory arrangement.</div>
                  <div><b>5. You answer, confirm, review, sign off.</b> Client issue stays locked until an engineer signs off and releases the revision.</div>
                </div>
              </div>
              <div className="card card-pad">
                <div className="row" style={{ marginBottom: 6 }}><Badge kind="warn">HONEST LIMITS</Badge></div>
                <div className="small muted">
                  Documents are read as text only: the studio does not interpret drawings, and values it cannot find stay marked TBC and become questions. Indicative factors are for screening only. Nothing here is a type-test certificate or a substitute for an engineer's review.
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
