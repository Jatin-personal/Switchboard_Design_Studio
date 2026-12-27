import React from 'react'

export function Badge({ kind, children, lg, solid }: { kind?: string; children: React.ReactNode; lg?: boolean; solid?: boolean }) {
  const k = (kind || 'neutral').replace(/\s+/g, '-')
  return <span className={`badge ${k}${lg ? ' lg' : ''}${solid ? ' solid' : ''}`}>{children}</span>
}

const STATUS_LABEL: Record<string, string> = {
  pass: 'PASS', fail: 'FAIL', warn: 'WARN', open: 'OPEN',
  MET: 'MET', PARTIAL: 'PARTIAL', 'NOT MET': 'NOT MET', CONFLICT: 'CONFLICT', EVIDENCE: 'EVIDENCE', 'N/A': 'N/A',
  found: 'FOUND', conflict: 'CONFLICT', missing: 'MISSING', answered: 'ANSWERED', assumption: 'ASSUMPTION', derived: 'DERIVED', ai: 'UNVERIFIED PROPOSAL',
}

export function StatusBadge({ status, lg }: { status: string; lg?: boolean }) {
  return <Badge kind={status} lg={lg}>{STATUS_LABEL[status] || String(status).toUpperCase()}</Badge>
}

export function ClaimLabel({ claim }: { claim: string }) {
  const c = (claim || '').toLowerCase()
  const cls = c.includes('design estimate') ? 'estimate' : c.includes('safety') ? 'safety' : c.includes('derating') ? 'derating' : ''
  return <span className={`claim ${cls}`} title="Honest label of what kind of number this is">{claim}</span>
}

export function CheckMark({ status }: { status: string }) {
  const glyph = status === 'pass' ? '✓' : status === 'fail' ? '✕' : status === 'warn' ? '!' : '?'
  return <span className={`check-ico ${status}`}>{glyph}</span>
}

export function fmt(n: any, digits = 0): string {
  if (n === null || n === undefined || n === '') return '—'
  const x = Number(n)
  if (!isFinite(x)) return String(n)
  return x.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
}

export function fmtDateTime(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (isNaN(d.getTime())) return String(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function sourceShort(src: any): string {
  if (!src || !src.file) return '—'
  const bits = [src.file]
  if (src.page) bits.push(`p.${src.page}`)
  if (src.clause) bits.push(src.clause)
  return bits.join(' · ')
}

export function answerLabel(q: any): string {
  if (q.answer === null || q.answer === undefined) return '—'
  if (q.answerLabel) return q.answerLabel
  return `${q.answer}${q.unit ? ' ' + q.unit : ''}`
}

export function Spinner() {
  return <div className="spinner" />
}

export function Banner({ kind = 'info', children }: { kind?: 'info' | 'warn' | 'danger' | 'ok'; children: React.ReactNode }) {
  const ico = kind === 'danger' ? '⛔' : kind === 'warn' ? '⚠' : kind === 'ok' ? '✓' : 'ℹ'
  return <div className={`banner ${kind}`}><span>{ico}</span><div>{children}</div></div>
}

export function LockIcon() {
  return (
    <svg width="12" height="14" viewBox="0 0 12 14" fill="none" aria-hidden="true">
      <rect x="1" y="6" width="10" height="7" rx="1.6" stroke="currentColor" strokeWidth="1.4" />
      <path d="M3.2 6V4.2a2.8 2.8 0 0 1 5.6 0V6" stroke="currentColor" strokeWidth="1.4" />
    </svg>
  )
}
