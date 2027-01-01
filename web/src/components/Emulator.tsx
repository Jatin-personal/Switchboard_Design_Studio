import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { api, FullPayload } from '../api'
import { Act } from '../App'
import { Badge, ClaimLabel, fmt, sourceShort } from './ui'

const M = 0.001

function shade(hex: string, f: number): string {
  try {
    const c = new THREE.Color(hex || '#c9ced4')
    if (f >= 0) c.lerp(new THREE.Color('#ffffff'), f)
    else c.lerp(new THREE.Color('#000000'), -f)
    return `#${c.getHexString()}`
  } catch {
    return hex || '#c9ced4'
  }
}

function makeLabel(text: string, bg: string, fg: string, w = 0.46, h = 0.17) {
  const canvas = document.createElement('canvas')
  canvas.width = 256
  canvas.height = 96
  const ctx = canvas.getContext('2d')!
  const r = 16
  ctx.beginPath()
  ctx.moveTo(r, 2); ctx.lineTo(256 - r, 2); ctx.quadraticCurveTo(254, 2, 254, 2 + r)
  ctx.lineTo(254, 94 - r); ctx.quadraticCurveTo(254, 94, 254 - r, 94); ctx.lineTo(r, 94)
  ctx.quadraticCurveTo(2, 94, 2, 94 - r); ctx.lineTo(2, 2 + r); ctx.quadraticCurveTo(2, 2, r, 2); ctx.closePath()
  ctx.fillStyle = bg
  ctx.fill()
  ctx.fillStyle = fg
  ctx.font = '700 46px -apple-system, Helvetica, Arial, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(text, 128, 50)
  const tex = new THREE.CanvasTexture(canvas)
  tex.colorSpace = THREE.SRGBColorSpace
  const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false })
  const sp = new THREE.Sprite(mat)
  sp.scale.set(w, h, 1)
  return sp
}

export function Emulator({ data, act, go }: { data: FullPayload; act: Act; go: (s: any) => void }) {
  const { project, view } = data
  const pid = project.meta.id
  const [scene, setScene] = useState<any | null>(null)
  const [sceneErr, setSceneErr] = useState<string | null>(null)
  const [selected, setSelected] = useState<{ panelId: string; feederTag: string | null } | null>({ panelId: '1F', feederTag: '1F1' })
  const [tooltip, setTooltip] = useState<{ x: number; y: number; device: any; panelId: string } | null>(null)
  const [by, setBy] = useState(() => localStorage.getItem('sds_engineer') || 'Design Engineer')
  const [addPanel, setAddPanel] = useState('7F')
  const [moveTarget, setMoveTarget] = useState('')
  const [busy, setBusy] = useState(false)
  const [, forceRender] = useState(0)

  const wrapRef = useRef<HTMLDivElement>(null)
  const highlightRef = useRef<THREE.LineSegments | null>(null)

  const stamp = `${project.meta.revision}:${project.meta.updatedAt}`

  // fetch the 3D scene (door-layout device coordinates) whenever the model changes
  useEffect(() => {
    let cancelled = false
    api
      .scene(pid)
      .then((sc) => {
        if (cancelled) return
        setScene(sc)
        setSceneErr(null)
      })
      .catch((e) => {
        if (!cancelled) setSceneErr(e instanceof Error ? e.message : 'Could not load the 3D scene')
      })
    return () => { cancelled = true }
  }, [pid, stamp])

  const feeders = project.model.feeders as any[]
  const panels = project.model.panels as any[]
  const selFeeder = selected?.feederTag ? feeders.find((f) => f.tag === selected.feederTag || f.id === selected.feederTag) : null
  const selPanel = panels.find((p) => p.id === selected?.panelId)

  // clear a stale selection after model edits (e.g. removed spare)
  useEffect(() => {
    if (selected?.feederTag && !feeders.some((f) => f.tag === selected.feederTag || f.id === selected.feederTag)) {
      setSelected(selected ? { panelId: selected.panelId, feederTag: null } : null)
    }
  }, [feeders, selected])

  // -------------------------------------------------------------------------
  // three.js scene
  // -------------------------------------------------------------------------
  useEffect(() => {
    if (!scene || !wrapRef.current) return
    const el = wrapRef.current
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.setSize(el.clientWidth, el.clientHeight)
    el.appendChild(renderer.domElement)

    const s = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(36, el.clientWidth / Math.max(1, el.clientHeight), 0.05, 100)
    const L = scene.lengthMm * M
    const H = scene.heightMm * M
    camera.position.set(L * 0.16, 1.75, Math.max(6.4, L * 1.12))
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.dampingFactor = 0.08
    controls.target.set(0, H * 0.47, 0)
    controls.minDistance = 1.2
    controls.maxDistance = 18
    controls.maxPolarAngle = Math.PI / 2 - 0.03
    controls.update()

    s.add(new THREE.HemisphereLight(0xe8f2ff, 0x223244, 1.05))
    const key = new THREE.DirectionalLight(0xffffff, 1.9)
    key.position.set(-4, 7, 9)
    s.add(key)
    const fill = new THREE.DirectionalLight(0xbcd7ee, 1.0)
    fill.position.set(5, 3, 7)
    s.add(fill)
    const rim = new THREE.DirectionalLight(0x8fb6d6, 0.6)
    rim.position.set(0, 4, -6)
    s.add(rim)

    // floor
    const floor = new THREE.Mesh(
      new THREE.BoxGeometry(L + 2.4, 0.06, 5.2),
      new THREE.MeshStandardMaterial({ color: 0x1c2f42, roughness: 0.95, metalness: 0.05 }),
    )
    floor.position.set(0, -0.03 - 0.11, 0.25)
    s.add(floor)
    const grid = new THREE.GridHelper(L + 2.4, Math.round((L + 2.4) / 0.25), 0x33506a, 0x243c52)
    grid.position.set(0, -0.108, 0.25)
    s.add(grid)

    const deviceMeshes: THREE.Mesh[] = []
    const panelMats: THREE.Material[] = []

    for (const p of scene.panels) {
      const w = p.widthMm * M
      const d = p.depthMm * M
      const cx = (p.xMm + p.widthMm / 2) * M - L / 2
      const frontZ = d / 2
      const base = p.paintHex || '#c9ced4'

      // cabinet body
      const bodyMat = new THREE.MeshStandardMaterial({ color: base, roughness: 0.62, metalness: 0.3 })
      panelMats.push(bodyMat)
      const body = new THREE.Mesh(new THREE.BoxGeometry(w, H, d), bodyMat)
      body.position.set(cx, H / 2, 0)
      s.add(body)
      // door leaf, slightly proud of the body and a touch lighter
      const doorMat = new THREE.MeshStandardMaterial({ color: shade(base, 0.1), roughness: 0.55, metalness: 0.28 })
      panelMats.push(doorMat)
      const door = new THREE.Mesh(new THREE.BoxGeometry(w * 0.992, H * 0.992, 0.014), doorMat)
      door.position.set(cx, H / 2, frontZ + 0.007)
      s.add(door)
      // dark edges between panels (frame lines)
      const edgeMat = new THREE.MeshStandardMaterial({ color: 0x14212e, roughness: 0.7, metalness: 0.3 })
      const edgeL = new THREE.Mesh(new THREE.BoxGeometry(0.012, H, d * 0.995), edgeMat)
      edgeL.position.set((p.xMm - 0.5) * M - L / 2, H / 2, 0)
      s.add(edgeL)

      // door devices
      for (const dv of p.devices) {
        const dw = dv.wMm * M
        const dh = dv.hMm * M
        const x = (p.xMm + dv.xMm + dv.wMm / 2) * M - L / 2
        const y = (dv.yMm + dv.hMm / 2) * M
        let color = dv.fill || '#ffffff'
        let depth = 0.022
        let z = frontZ + 0.014 + depth / 2
        let emissive: string | null = null
        let metal = 0.15
        let rough = 0.55
        if (dv.kind === 'louvre') {
          color = '#2b3d4d'
          depth = 0.01
          z = frontZ + 0.014 + 0.004
          metal = 0.4
        } else if (dv.kind === 'lamp') {
          emissive = '#d9a400'
        } else if (dv.kind === 'handle') {
          metal = 0.85
          rough = 0.3
          depth = 0.05
          z = frontZ + 0.014 + depth / 2
        } else if (dv.kind === 'label') {
          metal = 0.05
        } else if (dv.kind === 'breaker') {
          color = shade(dv.fill || '#ffffff', 0.02)
          metal = 0.2
        }
        const mat = new THREE.MeshStandardMaterial({
          color: new THREE.Color(color),
          roughness: rough,
          metalness: metal,
          emissive: emissive ? new THREE.Color(emissive) : new THREE.Color(0x000000),
          emissiveIntensity: emissive ? 0.55 : 0,
        })
        const mesh = new THREE.Mesh(new THREE.BoxGeometry(dw, dh, depth), mat)
        mesh.position.set(x, y, z)
        mesh.userData = { device: dv, panelId: p.id }
        s.add(mesh)
        if (dv.kind !== 'louvre' && dv.kind !== 'handle') deviceMeshes.push(mesh)
        // breaker operating handle / display strip for realism
        if (dv.kind === 'breaker') {
          const strip = new THREE.Mesh(
            new THREE.BoxGeometry(dw * 0.5, dh * 0.2, 0.02),
            new THREE.MeshStandardMaterial({ color: new THREE.Color('#2b3d4d'), roughness: 0.4, metalness: 0.5 }),
          )
          strip.position.set(x, y + dh * 0.12, z + depth / 2 + 0.012)
          strip.userData = { device: dv, panelId: p.id }
          s.add(strip)
          deviceMeshes.push(strip)
        }
        if (dv.kind === 'lamp') {
          const lens = new THREE.Mesh(
            new THREE.CylinderGeometry(Math.min(dw, dh) * 0.32, Math.min(dw, dh) * 0.32, 0.02, 18),
            new THREE.MeshStandardMaterial({ color: 0xffe082, emissive: 0xffb300, emissiveIntensity: 0.9, roughness: 0.3 }),
          )
          lens.rotation.x = Math.PI / 2
          lens.position.set(x, y, z + depth / 2 + 0.012)
          lens.userData = { device: dv, panelId: p.id }
          s.add(lens)
          deviceMeshes.push(lens)
        }
      }

      // panel id sprite above the cabinet
      const sp = makeLabel(p.id, 'rgba(9, 24, 38, 0.92)', '#ffffff', 0.42, 0.16)
      sp.position.set(cx, H + 0.16, frontZ + 0.02)
      s.add(sp)
    }

    // highlight box (reused on hover)
    const hlGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 1, 1))
    const hl = new THREE.LineSegments(hlGeo, new THREE.LineBasicMaterial({ color: 0x36c8f0, depthTest: false, transparent: true }))
    hl.visible = false
    hl.renderOrder = 999
    s.add(hl)
    highlightRef.current = hl

    // ----- interaction -----
    const raycaster = new THREE.Raycaster()
    const pointer = new THREE.Vector2()
    let hovered: THREE.Mesh | null = null
    let dragged = false
    let downAt = { x: 0, y: 0 }

    const setHover = (m: THREE.Mesh | null) => {
      if (hovered === m) return
      hovered = m
      if (m) {
        hl.visible = true
        hl.position.copy(m.position)
        // slightly larger than the mesh's world bounding box
        m.geometry.computeBoundingBox()
        const bb = m.geometry.boundingBox!
        const size = new THREE.Vector3().subVectors(bb.max, bb.min)
        hl.scale.set(size.x * 1.12, size.y * 1.14, Math.max(size.z * 1.6, 0.03))
        hl.position.z = m.position.z + 0.02
        renderer.domElement.style.cursor = 'pointer'
      } else {
        hl.visible = false
        renderer.domElement.style.cursor = 'grab'
      }
    }

    const onPointerMove = (ev: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect()
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1
      if (ev.buttons) return
      raycaster.setFromCamera(pointer, camera)
      const hits = raycaster.intersectObjects(deviceMeshes, false)
      const hit = hits.length ? (hits[0].object as THREE.Mesh) : null
      setHover(hit)
      if (hit) {
        setTooltip({ x: ev.clientX - rect.left, y: ev.clientY - rect.top, device: hit.userData.device, panelId: hit.userData.panelId })
      } else {
        setTooltip(null)
      }
    }
    const onPointerLeave = () => {
      setHover(null)
      setTooltip(null)
    }
    const onPointerDown = (ev: PointerEvent) => {
      dragged = false
      downAt = { x: ev.clientX, y: ev.clientY }
      renderer.domElement.style.cursor = 'grabbing'
    }
    const onPointerUp = (ev: PointerEvent) => {
      renderer.domElement.style.cursor = hovered ? 'pointer' : 'grab'
      if (Math.hypot(ev.clientX - downAt.x, ev.clientY - downAt.y) > 5) return
      const rect = renderer.domElement.getBoundingClientRect()
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1
      raycaster.setFromCamera(pointer, camera)
      const hits = raycaster.intersectObjects(deviceMeshes, false)
      if (hits.length) {
        const ud = (hits[0].object as THREE.Mesh).userData
        setSelected({ panelId: ud.panelId, feederTag: ud.device.feeder || null })
      }
    }
    const dom = renderer.domElement
    dom.style.cursor = 'grab'
    dom.addEventListener('pointermove', onPointerMove)
    dom.addEventListener('pointerleave', onPointerLeave)
    dom.addEventListener('pointerdown', onPointerDown)
    dom.addEventListener('pointerup', onPointerUp)

    const ro = new ResizeObserver(() => {
      const w = el.clientWidth || 1
      const h = el.clientHeight || 1
      renderer.setSize(w, h)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
    })
    ro.observe(el)

    let raf = 0
    const tick = () => {
      controls.update()
      renderer.render(s, camera)
      raf = requestAnimationFrame(tick)
    }
    tick()

    return () => {
      cancelAnimationFrame(raf)
      ro.disconnect()
      dom.removeEventListener('pointermove', onPointerMove)
      dom.removeEventListener('pointerleave', onPointerLeave)
      dom.removeEventListener('pointerdown', onPointerDown)
      dom.removeEventListener('pointerup', onPointerUp)
      controls.dispose()
      s.traverse((o: any) => {
        if (o.geometry) o.geometry.dispose()
        if (o.material) {
          const mats = Array.isArray(o.material) ? o.material : [o.material]
          mats.forEach((m: any) => {
            if (m.map) m.map.dispose()
            m.dispose()
          })
        }
      })
      renderer.dispose()
      if (dom.parentElement === el) el.removeChild(dom)
    }
  }, [scene])

  // -------------------------------------------------------------------------
  // model edits
  // -------------------------------------------------------------------------
  const runAction = async (body: any, okMsg?: string) => {
    setBusy(true)
    // let the toast carry the engine's detail message (acceptance or refusal)
    const ok = await act(() => api.modelAction(pid, body, by.trim() || 'Design Engineer'), okMsg)
    setBusy(false)
    return ok
  }

  const doSwap = (f: any, rating: number) => runAction({ action: 'swap_rating', feederId: f.id, rating })
  const doAdd = (rating: number) => runAction({ action: 'add_spare', panelId: addPanel, rating })
  const doRemove = (f: any) => runAction({ action: 'remove_spare', feederId: f.id })
  const doMove = (f: any) => {
    if (!moveTarget) {
      window.alert('Choose a target panel first.')
      return
    }
    runAction({ action: 'move_feeder', feederId: f.id, targetPanelId: moveTarget }).then((ok) => {
      if (ok) setSelected({ panelId: moveTarget, feederTag: null })
    })
  }
  const doReset = async () => {
    if (!window.confirm('Reset the design model, all answers, test levers and sign-off back to the baseline for this project?')) return
    setBusy(true)
    await act(() => api.reset(pid), 'Project reset to baseline')
    setBusy(false)
    setSelected({ panelId: '1F', feederTag: '1F1' })
  }

  // -------------------------------------------------------------------------
  // tooltip lookups
  // -------------------------------------------------------------------------
  const paramByKey = useMemo(() => {
    const m: Record<string, any> = {}
    for (const p of project.parameters || []) m[p.key] = p
    return m
  }, [project.parameters])

  const findFeeder = (tag: string | null) => (tag ? feeders.find((f) => f.tag === tag || f.id === tag) : null)
  const tipFeeder = tooltip ? findFeeder(tooltip.device.feeder) : null
  const tipFrame = tipFeeder ? (view.feederFrames || []).find((f: any) => f.tag === tipFeeder.tag) : null
  const tipChecks = (() => {
    if (!tooltip) return []
    const ch = view.checks || []
    const out: any[] = []
    if (tipFeeder) {
      if (tipFeeder.isIncomer) {
        out.push(ch.find((c: any) => c.id === 'CHK-02'))
        out.push(ch.find((c: any) => c.id === 'CHK-01'))
      }
      if (tipFeeder.type === 'ACB' || tipFeeder.type === 'MCCB') {
        out.push(ch.find((c: any) => /Feeder breakers|feeder breaker|125/i.test(c.title)) || ch.find((c: any) => c.id === 'CHK-04'))
      }
      if (tipFeeder.type === 'CT') out.push(ch.find((c: any) => /aux|control/i.test(c.title) && c.id !== 'CHK-08'))
    } else {
      out.push(ch.find((c: any) => /shipping/i.test(c.title)))
      out.push(ch.find((c: any) => /height/i.test(c.title)))
    }
    return out.filter(Boolean)
  })()
  const tipSource = (() => {
    if (!tooltip) return ''
    const p = tipFeeder ? paramByKey['governingFeeders'] || paramByKey['feederCount'] : paramByKey['dimensions'] || paramByKey['boardType']
    return p ? sourceShort(p.source) : ''
  })()

  const totalOutgoing = view.spares?.outgoing ?? 0
  const addablePanels = panels

  const emptyModules = (panelId: string) => feeders.filter((f) => f.panelId === panelId && f.type === 'EMPTY').reduce((n: number, f: any) => n + (f.modules || 0), 0)

  return (
    <div>
      <div className="emulator" style={{ marginBottom: 16 }}>
        <div>
          <div className="viewport">
            <div ref={wrapRef} style={{ position: 'absolute', inset: 0 }} />
            <div className="vp-legend">
              <span><i style={{ background: '#ffffff' }} />breaker</span>
              <span><i style={{ background: '#9fd3e6' }} />meter / relay</span>
              <span><i style={{ background: '#ffd75e' }} />lamp / socket</span>
              <span><i style={{ background: '#b79be0' }} />control transformer</span>
            </div>
            {scene && (
              <div className="vp-cert" title={scene.gate.note}>
                ⚠ Certificate status: <b>not certified</b> — simulator only
                {scene.gate.typeTestRequired ? '. Boards ≥ 2500 A need full type testing.' : '.'}
              </div>
            )}
            <div className="vp-hint">Drag to orbit · scroll to zoom · right-drag to pan · hover a device for its data · click a breaker to edit</div>
            {tooltip && (
              <div
                className="vp-tooltip"
                style={{
                  left: Math.min(Math.max(8, tooltip.x + 18), Math.max(8, (wrapRef.current?.clientWidth || 800) - 286)),
                  top: Math.min(Math.max(8, tooltip.y - 30), Math.max(8, (wrapRef.current?.clientHeight || 600) - 260)),
                }}
              >
                <div className="tt">
                  <span>{tipFeeder ? tipFeeder.tag : tooltip.panelId}</span>
                  {tipFeeder && <span style={{ fontWeight: 600, color: '#9fd3e6' }}>{tipFeeder.type}{tipFeeder.frame ? ` ${tipFeeder.frame}` : ''}</span>}
                  {tooltip.device.status !== 'ok' && <Badge kind={tooltip.device.status === 'estop' ? 'warn' : 'neutral'}>{tooltip.device.status === 'estop' ? 'E-STOP' : tooltip.device.status.toUpperCase()}</Badge>}
                </div>
                <div>{tooltip.device.label}</div>
                {tooltip.device.sub && <div className="tl">{tooltip.device.sub}</div>}
                <div className="tr">
                  {tipFeeder && (
                    <>
                      <b>Rating</b><span>{tipFeeder.ratingA ? `${tipFeeder.ratingA} A` : 'rating TBC'}{tipFeeder.compCode ? ` · comp ${tipFeeder.compCode}` : ''}</span>
                      <b>Make</b><span>{tipFeeder.make || 'TBC'}{tipFeeder.poles ? ` · ${tipFeeder.poles}P` : ''}</span>
                      <b>Feeder</b><span>{tipFeeder.description || tipFeeder.type}{tipFeeder.spare ? ' (spare)' : ''}</span>
                      {tipFeeder.loadA ? (<><b>Load</b><span>{fmt(tipFeeder.loadKva, 1)} kVA · {fmt(tipFeeder.loadA, 1)} A</span></>) : null}
                      {tipFeeder.cable ? (<><b>Cable</b><span>{tipFeeder.cable}</span></>) : null}
                      <b>Modules</b><span>{tipFeeder.modules} M{tipFeeder.added ? ' · added in emulator' : ''}</span>
                    </>
                  )}
                  {!tipFeeder && (
                    <>
                      <b>Panel</b><span>{tooltip.panelId} · {panels.find((p) => p.id === tooltip.panelId)?.type}</span>
                      <b>Door</b><span>{panels.find((p) => p.id === tooltip.panelId)?.doorType}</span>
                    </>
                  )}
                  {tipSource && (<><b>Source</b><span>{tipSource}</span></>)}
                </div>
                {tipChecks.length > 0 && (
                  <div className="tst">
                    {tipChecks.map((c: any) => (
                      <div key={c.id}>{c.id} · {c.status.toUpperCase()} — {c.title}: {c.result}</div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
          <div className="row wrap small muted" style={{ marginTop: 8, justifyContent: 'space-between' }}>
            <span>
              {scene ? `${scene.panels.length} panels · overall ${fmt(scene.lengthMm)} × ${fmt(scene.heightMm)} mm · front doors as verified` : 'Loading 3D model…'}
              {sceneErr && <span style={{ color: 'var(--red)' }}> · {sceneErr}</span>}
            </span>
            <span>Door geometry uses the same millimetre layout schedule as the 2D door drawings.</span>
          </div>
        </div>

        {/* right-hand control column */}
        <div className="card" style={{ overflow: 'hidden' }}>
          <div className="panel">
            <h4>Engineer <span className="grow" /><input className="input" style={{ width: 170, padding: '4px 8px', fontSize: 12.5 }} value={by} onChange={(e) => { setBy(e.target.value); localStorage.setItem('sds_engineer', e.target.value) }} placeholder="Your name" /></h4>
            <div className="small muted">
              Edits are limited to combinations within the verified product range. Anything outside a verified design is <b>refused with a reason</b>, not silently accepted. Every accepted change reruns checks and bumps the revision.
            </div>
          </div>

          {/* selected feeder */}
          <div className="panel">
            <h4>Selected position</h4>
            {selPanel && (
              <div className="row wrap" style={{ marginBottom: 8 }}>
                <Badge kind="accent">{selPanel.id}</Badge>
                <span className="small"><b>{selPanel.name}</b> · {selPanel.widthMm} × {selPanel.depthMm} × {selPanel.heightMm} mm · {selPanel.type}</span>
              </div>
            )}
            {!selFeeder && (
              <div className="small muted">
                {selPanel ? <>Panel {selPanel.id} selected. Click a device in the 3D view to pick a feeder, or use the panel buttons below.</> : 'Click any device in the 3D view to select its feeder.'}
                <div className="row wrap gap-6" style={{ marginTop: 8 }}>
                  {panels.map((p) => (
                    <button key={p.id} className={`chipbtn ${selected?.panelId === p.id ? 'on' : ''}`} onClick={() => setSelected({ panelId: p.id, feederTag: null })}>{p.id}</button>
                  ))}
                </div>
                {selPanel && (
                  <div className="col gap-4" style={{ marginTop: 10 }}>
                    {feeders.filter((f) => f.panelId === selPanel.id).map((f) => (
                      <button key={f.id} className="btn sm" style={{ justifyContent: 'space-between' }} onClick={() => setSelected({ panelId: selPanel.id, feederTag: f.tag })}>
                        <span><b>{f.tag}</b> {f.type !== 'EMPTY' ? `${f.ratingA ? f.ratingA + ' A' : ''} ${f.description || ''}` : `EMPTY (${f.modules} M)`}</span>
                        <span className="muted small">{f.modules} M</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
            {selFeeder && (
              <>
                <div className="spread" style={{ alignItems: 'flex-start' }}>
                  <div>
                    <div style={{ fontWeight: 800, fontSize: 16 }}>{selFeeder.tag} <span className="muted" style={{ fontWeight: 600, fontSize: 13 }}>{selFeeder.type} {selFeeder.frame || ''}</span></div>
                    <div className="small" style={{ color: '#33475a' }}>{selFeeder.description || (selFeeder.type === 'EMPTY' ? 'Empty compartment' : '—')}</div>
                  </div>
                  {selFeeder.spare && <Badge kind="neutral">SPARE</Badge>}
                  {selFeeder.added && <Badge kind="violet">ADDED</Badge>}
                </div>
                <dl className="kv" style={{ gridTemplateColumns: '92px 1fr', marginTop: 10, fontSize: 12.5, gap: '4px 10px' }}>
                  <dt>Rating</dt><dd>{selFeeder.ratingA ? `${selFeeder.ratingA} A` : '—'}{selFeeder.compCode ? ` · comp ${selFeeder.compCode}` : ''}</dd>
                  <dt>Make</dt><dd>{selFeeder.make || '—'}{selFeeder.poles ? ` · ${selFeeder.poles}P` : ''}</dd>
                  <dt>Modules</dt><dd>{selFeeder.modules} M (× 80 mm)</dd>
                  {selFeeder.loadA ? (<><dt>Load</dt><dd>{fmt(selFeeder.loadKva, 1)} kVA · {fmt(selFeeder.loadA, 1)} A</dd></>) : null}
                  {selFeeder.ct ? (<><dt>CT</dt><dd>{selFeeder.ct}</dd></>) : null}
                  {selFeeder.cable ? (<><dt>Cable</dt><dd>{selFeeder.cable}</dd></>) : null}
                  {selFeeder.wiring ? (<><dt>Wiring</dt><dd>{selFeeder.wiring}{selFeeder.door ? ` · door ${selFeeder.door}` : ''}</dd></>) : null}
                </dl>

                {selFeeder.type === 'EMPTY' ? (
                  <div className="result-msg info" style={{ marginTop: 10 }}>
                    {selFeeder.modules} of 22 modules are free in {selFeeder.panelId}. Add a spare MCCB below, or move an MCCB feeder here.
                  </div>
                ) : (
                  <>
                    <div style={{ marginTop: 12 }}>
                      <div className="tiny muted" style={{ fontWeight: 800, letterSpacing: '.05em', textTransform: 'uppercase', marginBottom: 5 }}>
                        {selFeeder.type === 'ACB' || selFeeder.type === 'MCCB' ? 'Swap rating (verified frames only)' : selFeeder.type === 'CT' ? 'Control transformer (rating fixed)' : 'No rating options'}
                      </div>
                      <div className="row wrap gap-6">
                        {selFeeder.type === 'ACB' && [800, 1000, 1250, 1600, 2000].map((r) => (
                          <button key={r} className={`chipbtn ${selFeeder.ratingA === r ? 'on' : ''}`} disabled={busy || selFeeder.ratingA === r} onClick={() => doSwap(selFeeder, r)}>{r} A</button>
                        ))}
                        {selFeeder.type === 'MCCB' && [250, 630].map((r) => (
                          <button key={r} className={`chipbtn ${selFeeder.ratingA === r ? 'on' : ''}`} disabled={busy || selFeeder.ratingA === r} onClick={() => doSwap(selFeeder, r)}>{r} A</button>
                        ))}
                        {(selFeeder.type !== 'ACB' && selFeeder.type !== 'MCCB') && <span className="small muted">Only ACB and MCCB frame swaps are modelled.</span>}
                      </div>
                      {selFeeder.type === 'MCCB' && (
                        <div className="row" style={{ marginTop: 9, gap: 6 }}>
                          <select className="input" style={{ flex: 1, padding: '5px 8px', fontSize: 12.5 }} value={moveTarget} onChange={(e) => setMoveTarget(e.target.value)}>
                            <option value="">Move to panel…</option>
                            {panels.filter((p) => p.id !== selFeeder.panelId).map((p) => (
                              <option key={p.id} value={p.id}>{p.id} — {emptyModules(p.id)} free modules</option>
                            ))}
                          </select>
                          <button className="chipbtn" disabled={busy} onClick={() => doMove(selFeeder)}>Move feeder</button>
                        </div>
                      )}
                    </div>
                    {selFeeder.added && (
                      <button className="btn danger block sm" style={{ marginTop: 10 }} disabled={busy} onClick={() => doRemove(selFeeder)}>Remove this added spare (returns {selFeeder.modules} M to EMPTY)</button>
                    )}
                    {selFeeder.spare && !selFeeder.added && (
                      <div className="small muted" style={{ marginTop: 8 }}>Scheduled spare — fixed by the governing feeder schedule and cannot be removed here.</div>
                    )}
                  </>
                )}
              </>
            )}
          </div>

          {/* add spare */}
          <div className="panel">
            <h4>Add a spare feeder</h4>
            <div className="row" style={{ marginBottom: 8 }}>
              <select className="input" value={addPanel} onChange={(e) => setAddPanel(e.target.value)}>
                {addablePanels.map((p) => (
                  <option key={p.id} value={p.id}>{p.id} — {p.type} — {emptyModules(p.id)} free M</option>
                ))}
              </select>
            </div>
            <div className="row wrap gap-6">
              <button className="chipbtn" disabled={busy} onClick={() => doAdd(250)}>+ 250 A MCCB spare <span className="muted">(5 M)</span></button>
              <button className="chipbtn" disabled={busy} onClick={() => doAdd(630)}>+ 630 A MCCB spare <span className="muted">(8 M)</span></button>
            </div>
            <div className="small muted" style={{ marginTop: 8 }}>
              Offered only in F4.6 MCCB panels with enough EMPTY modules. A combination that does not fit the compartment is refused — try 630 A in 7F to see a refusal.
            </div>
          </div>

          <div className="panel row" style={{ justifyContent: 'space-between' }}>
            <span className="small muted">{totalOutgoing} outgoing · {(feeders || []).filter((f: any) => f.type === 'EMPTY').length} EMPTY compartment(s)</span>
            <button className="btn sm danger" disabled={busy} onClick={doReset}>Reset project</button>
          </div>
        </div>
      </div>

      {/* test levers + live outputs */}
      <LeversAndOutputs data={data} act={act} pid={pid} by={by} />
    </div>
  )
}

// ---------------------------------------------------------------------------
// Test levers + honest-labelled live outputs + certificate status
// ---------------------------------------------------------------------------
const RANGES: Record<string, { min: number; max: number; step: number; unit: string; label: string; help: string }> = {
  ambientC: { min: 20, max: 60, step: 1, unit: '°C', label: 'Ambient temperature', help: 'Derating check: k_ambient falls above 40 °C.' },
  altitudeM: { min: 0, max: 4000, step: 50, unit: 'm', label: 'Altitude', help: 'Derating check: k_altitude falls above 1000 m.' },
  loadingPct: { min: 25, max: 150, step: 5, unit: '%', label: 'Applied load', help: 'Derating check: scales the load current against the effective rating.' },
  clearingTimeS: { min: 0.04, max: 1.0, step: 0.02, unit: 's', label: 'Fault clearing time', help: 'Safety estimate: incident energy is proportional to clearing time.' },
  workingDistanceMm: { min: 300, max: 1500, step: 50, unit: 'mm', label: 'Working distance', help: 'Safety estimate: distance from the arc to the operator.' },
}

function LeversAndOutputs({ data, act, pid, by }: { data: FullPayload; act: Act; pid: string; by: string }) {
  const { view, project } = data
  const [local, setLocal] = useState<Record<string, number>>({ ...(view.levers || {}) })
  const [busyKey, setBusyKey] = useState<string | null>(null)
  useEffect(() => { setLocal({ ...(view.levers || {}) }) }, [view.levers])

  const commit = async (key: string) => {
    const v = local[key]
    if (v === undefined || v === (view.levers || {})[key]) return
    setBusyKey(key)
    await act(() => api.setLevers(pid, { [key]: v }, by || 'Design Engineer'), `${RANGES[key].label} ${v} ${RANGES[key].unit} — checks recalculated (simulation only)`)
    setBusyKey(null)
  }

  const fault = view.fault
  const faultBase = view.faultBase || {}
  const d = view.derating
  const arc = view.arc
  const tr = view.tempRise
  const signed = project.signoff?.status === 'signed'

  return (
    <div className="grid g2" style={{ alignItems: 'start' }}>
      <div className="card card-pad">
        <div className="spread" style={{ marginBottom: 4 }}>
          <div>
            <div className="t" style={{ fontWeight: 750, fontSize: 14.5 }}>Test levers</div>
            <div className="s small muted">What-if simulation. Levers change calculations shown here — they do not change the approved design model.</div>
          </div>
          <Badge kind="violet">SIMULATION</Badge>
        </div>
        {Object.entries(RANGES).map(([key, cfg]) => (
          <div key={key} className="lever">
            <div className="lh">
              <span className="ln">{cfg.label}</span>
              <span className="lv">{local[key] ?? view.levers?.[key]} {cfg.unit}</span>
            </div>
            <input
              type="range"
              min={cfg.min}
              max={cfg.max}
              step={cfg.step}
              value={local[key] ?? cfg.min}
              onChange={(e) => setLocal((s) => ({ ...s, [key]: Number(e.target.value) }))}
              onPointerUp={() => commit(key)}
              onKeyUp={() => commit(key)}
              onTouchEnd={() => commit(key)}
              disabled={busyKey === key}
            />
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <span className="tiny muted">{cfg.help}</span>
              <span className="tiny muted mono">{cfg.min}–{cfg.max}</span>
            </div>
          </div>
        ))}
        <div className="small muted" style={{ marginTop: 10 }}>
          Sliders recalculate when released. Ambient, altitude and loading drive the derating check; clearing time and working distance drive the arc-flash screening.
        </div>
      </div>

      <div className="col" style={{ gap: 16 }}>
        <div className="card card-pad">
          <div className="t" style={{ fontWeight: 750, fontSize: 14.5, marginBottom: 10 }}>Live outputs</div>
          <div className="col" style={{ gap: 10 }}>
            <div className="row top" style={{ gap: 10 }}>
              <div className="grow">
                <div style={{ fontWeight: 700, fontSize: 13 }}>Fault level at incomer</div>
                <div className="small muted">
                  {fault ? `I_k = c × I_FLC / Z_T = ${fmt(fault.ka, 1)} kA vs ${fault.limitKA ?? 50} kA / 1 s rating (c = ${faultBase.c}, upstream impedance ignored)` : 'Awaiting transformer impedance Z_T (Q-01)'}
                </div>
              </div>
              <div className="right">
                <ClaimLabel claim="Calculated value" />
                <div className="mono" style={{ fontWeight: 800, fontSize: 16, marginTop: 3, color: fault ? (fault.pass ? 'var(--green)' : 'var(--red)') : 'var(--muted)' }}>{fault ? `${fmt(fault.ka, 1)} kA` : 'TBC'}</div>
              </div>
            </div>
            <div className="row top" style={{ gap: 10, borderTop: '1px dashed var(--line-2)', paddingTop: 10 }}>
              <div className="grow">
                <div style={{ fontWeight: 700, fontSize: 13 }}>Incomer derating</div>
                <div className="small muted">
                  {d
                    ? <>{fmt(d.ratedA)} A × k_amb {d.ambientFactor} × k_alt {d.altitudeFactor} = {fmt(d.effectiveA)} A effective at {d.ambientC} °C, {fmt(view.levers.altitudeM)} m; load {fmt(d.loadA)} A ({view.levers.loadingPct} %)</>
                    : 'TBC — the transformer rating and incomer rating are not yet known, so the derating check cannot be calculated.'}
                </div>
              </div>
              <div className="right">
                <ClaimLabel claim="Derating check" />
                {d
                  ? <div className="mono" style={{ fontWeight: 800, fontSize: 16, marginTop: 3, color: d.pass ? 'var(--green)' : 'var(--red)' }}>{d.pass ? 'PASS' : 'FAIL'} · {d.marginPct > 0 ? '+' : ''}{d.marginPct}%</div>
                  : <div className="mono" style={{ fontWeight: 800, fontSize: 16, marginTop: 3, color: 'var(--muted)' }}>TBC</div>}
              </div>
            </div>
            <div className="row top" style={{ gap: 10, borderTop: '1px dashed var(--line-2)', paddingTop: 10 }}>
              <div className="grow">
                <div style={{ fontWeight: 700, fontSize: 13 }}>Arc-flash screening (box model)</div>
                <div className="small muted">
                  {arc
                    ? <>{arc.boltedKA} kA bolted → {arc.arcingKA} kA arcing at {arc.voltageV} V, {arc.clearingS} s, {arc.distanceMm} mm. {arc.ppe}. Basis: {arc.basis}.</>
                    : 'TBC — awaiting the fault level and enclosure data.'}
                </div>
              </div>
              <div className="right">
                <ClaimLabel claim="Safety estimate" />
                {arc
                  ? <div className="mono" style={{ fontWeight: 800, fontSize: 16, marginTop: 3, color: arc.incidentCalcm2 >= 8 ? 'var(--amber)' : 'var(--green)' }}>{fmt(arc.incidentCalcm2, 1)} cal/cm²</div>
                  : <div className="mono" style={{ fontWeight: 800, fontSize: 16, marginTop: 3, color: 'var(--muted)' }}>TBC</div>}
              </div>
            </div>
            <div className="row top" style={{ gap: 10, borderTop: '1px dashed var(--line-2)', paddingTop: 10 }}>
              <div className="grow">
                <div style={{ fontWeight: 700, fontSize: 13 }}>Enclosure temperature rise</div>
                <div className="small muted">
                  {tr
                    ? <>{fmt(tr.lossesW)} W internal losses over {tr.areaM2} m² at U = {tr.uWm2K} W/m²K → ΔT ≈ {tr.deltaTK} K ({tr.powerW_m2} W/m²)</>
                    : 'TBC — awaiting enclosure dimensions and losses.'}
                </div>
              </div>
              <div className="right">
                <ClaimLabel claim="Design estimate only" />
                {tr
                  ? <div className="mono" style={{ fontWeight: 800, fontSize: 16, marginTop: 3 }}>+{tr.deltaTK} K</div>
                  : <div className="mono" style={{ fontWeight: 800, fontSize: 16, marginTop: 3, color: 'var(--muted)' }}>TBC</div>}
              </div>
            </div>
          </div>
        </div>

        <div className="card card-pad" style={{ borderLeft: '4px solid var(--amber)' }}>
          <div className="spread" style={{ alignItems: 'flex-start' }}>
            <div>
              <div className="t" style={{ fontWeight: 750, fontSize: 14.5 }}>Certificate status</div>
              <div className="small muted" style={{ marginTop: 3 }}>
                {project.meta.template === 'pcc2'
                  ? 'PCC#2 is a 4000 A board. Spec 3.3.6 requires boards of 2500 A and above to be fully type tested (internal arc 65 kA / 300 ms to IEC 61641). This studio is an emulator: it cannot type-test or certify a design.'
                  : 'The studio is an emulator, not a type-test laboratory. Boards of 2500 A and above require full type testing (spec 3.3.6); nothing produced here is a certificate.'}
              </div>
              <div className="small" style={{ marginTop: 6 }}>
                Verdict: <b>{signed ? 'engineer-reviewed draft' : 'preliminary / not reviewed'}</b> — type-test certificate <b>not held</b>. Confirm test certificates with the factory before manufacture.
              </div>
            </div>
            <Badge kind="warn" lg>NOT CERTIFIED</Badge>
          </div>
        </div>
      </div>
    </div>
  )
}
