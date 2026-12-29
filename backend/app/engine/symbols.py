"""SDS symbol library — one line-symbol vocabulary for every drawing series.

Every glyph on the GA, door-layout, nameplate and single-line-diagram sheets comes
from this module, so a component is drawn the same way everywhere and the
catalogue (``SYMBOL_SPECS``) can be published as a key plan / legend.

Conventions
-----------
* All coordinates are sheet units (1680 x 1188 for A3, 1190 x 1684 for A4).
* Pure black-and-white linework: rectangles, circle/path outlines and short
  straight strokes only.  No CSS classes, patterns or external references, so the
  SVG converts cleanly to DXF primitives and to PDF with PyMuPDF.
* ``x`` is the horizontal centre of the symbol unless stated otherwise; ``y`` is
  the top of the symbol block unless a function documents otherwise.
* Every function returns an SVG fragment (string).
"""
from __future__ import annotations

from .drafting import T, L, R, C, E, POLY, PATH, earth_symbol

INK = "#000000"
PAPER = "#ffffff"


# ===========================================================================
# Indicator / control-device glyphs used on SLD clusters and door layouts
# ===========================================================================
def lamp_box(x, y, w=29.8, h=15.8, r=None):
    """Indicating lamp capsule: rounded rectangle with a round lamp window on the right.

    ``x, y`` is the top-left corner (golden SLD geometry: 29.8 x 15.8).
    """
    r = (h / 2 - 0.9) if r is None else r
    cx, cy = x + w - r - 1.6, y + h / 2
    s = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3.2" fill="none" '
         f'stroke="{INK}" stroke-width="0.9"/>']
    s.append(C(cx, cy, r, 0.9))
    s.append(L(cx - r * 0.7, cy - r * 0.7, cx + r * 0.7, cy + r * 0.7, 0.8))
    s.append(L(cx + r * 0.7, cy - r * 0.7, cx - r * 0.7, cy + r * 0.7, 0.8))
    return "".join(s)


def lamp_coded(x, y, code, w=29.8, h=15.8, label_size=8.6, above=False, anchor="right"):
    """Coded indicating lamp: code text + capsule.  ``x, y`` = capsule top-left.

    Golden placement: code right-aligned just left of the capsule, vertically centred.
    With ``above=True`` the code sits above the capsule (compact GA/kit form).
    """
    if above:
        t = T(x + 1, y - 3, code, label_size, "start")
    else:
        end_x = x - 4.0 if anchor == "right" else x + 2.5
        t = T(end_x, y + h / 2 + label_size * 0.36, code, label_size, anchor)
    return t + lamp_box(x, y, w, h)


def selector_square(x, y, s=15.8, label=None, label_size=8.6):
    """Two-position selector switch as drawn on the ST031 sheets: square escutcheon,
    round bezel and square operating boss.  ``x, y`` = top-left of escutcheon."""
    cx, cy = x + s / 2, y + s * 0.52
    r = s * 0.37
    b = s * 0.19
    out = [R(x, y, s, s, 0.9), C(cx, cy, r, 0.9), R(cx - b, cy - b, 2 * b, 2 * b, 0.8),
           L(cx, cy - r, cx, cy + r, 0.6)]
    if label:
        out.insert(0, T(x + 1, y - 4, label, label_size, "start"))
    return "".join(out)


def tnc_switch(x, y, s=24.0, label=None, label_size=8.6):
    """TNC (trip-neutral-close) switch: square bezel with a bold 'up' arrow handle.
    ``x, y`` = top-left of the 24 x 24 bezel."""
    cx = x + s / 2
    top, bot = y + s, y + s
    c = x + s / 2
    arrow = (f'<rect x="{c - 2.4:.1f}" y="{y + 4.0:.1f}" width="4.8" height="{s - 5.5:.1f}" fill="{INK}"/>'
             f'<polygon points="{c:.1f},{y + 1.0:.1f} {c + 4.6:.1f},{y + 8.5:.1f} {c - 4.6:.1f},{y + 8.5:.1f}" fill="{INK}"/>')
    out = [R(x, y, s, s, 0.9), arrow]
    if label:
        out.insert(0, T(x + 2, y - 6, label, label_size, "start"))
    return "".join(out)


def selector_2way(x, y, h=34.0, label=None, label_size=8.6):
    """2-way selector (S13 local/remote): vertical handle bar with two upper
    terminals and one lower terminal.  ``x`` = centre, ``y`` = top of glyph."""
    out = [L(x, y + 6, x, y + h - 4, 2.6),
           C(x - 13, y + 3, 3.4, 0.8), C(x + 13, y + 3, 3.4, 0.8), C(x, y + h - 1, 3.4, 0.8),
           L(x - 9.6, y + 3, x - 3.4, y + 3, 0.6), L(x + 3.4, y + 3, x + 9.6, y + 3, 0.6)]
    if label:
        out.insert(0, T(x, y - 8, label, label_size, "middle"))
    return "".join(out)


def emergency_stop(x, y, r=7.9, label=None, label_size=8.6, cx_is_center=True):
    """Emergency-stop push button (S0): circle with filled centre."""
    cx, cy = x, y + r
    out = [C(cx, cy, r, 0.9), C(cx, cy, r * 0.5, 0.8, fill=INK)]
    if label:
        out.insert(0, T(cx - r - 3, cy + label_size * 0.36, label, label_size, "end"))
    return "".join(out)


def push_button(x, y, w=24.0, h=15.8, label=None, label_size=8.6):
    """Trip-circuit-healthy push button (S5): plate with round button + centre dot."""
    r = h / 2 - 0.7
    cx, cy = x + w - r - 1.4, y + h / 2
    out = [R(x, y, w, h, 0.8), C(cx, cy, r, 0.9), C(cx, cy, r * 0.35, 0.8, fill=INK)]
    if label:
        out.insert(0, T(x - 3, cy + label_size * 0.36, label, label_size, "end"))
    return "".join(out)


def meter_box(x, y, w=40.0, h=24.0, lines=("A",), size=11.0, label=None, label_size=8.6,
              line_gap=11.0):
    """Panel meter: rectangle face with centred legend (A, V, HOOTER, PM130EH-PLUS)."""
    out = [R(x, y, w, h, 1.0)]
    lines = [ln for ln in lines if ln]
    n = len(lines)
    for i, ln in enumerate(lines):
        yy = y + h / 2 + size * 0.36 + (i - (n - 1) / 2) * line_gap
        out.append(T(x + w / 2, yy, ln, size, "middle"))
    if label:
        out.append(T(x + 2, y - 5, label, label_size, "start"))
    return "".join(out)


def relay_box(x, y, w=40.0, h=24.0, code="K55", model="P3U30", code_size=8.6, model_size=7.8):
    """Protection / aux relay: code above, model type inside the box."""
    return (T(x + 2, y - 6, code, code_size, "start") + R(x, y, w, h, 1.0) +
            T(x + w / 2, y + h / 2 + 3.2, model, model_size, "middle"))


def annunciator_box(x, y, w=32.2, h=29.8, code="K29", rows=4, cols=3):
    """8-window annunciator: window grid with the miniature lamp strip at the bottom."""
    out = [R(x, y, w, h, 1.0)]
    strip = 5.5
    gh = (h - strip) / rows
    for i in range(1, cols):
        out.append(L(x + i * w / cols, y, x + i * w / cols, y + h - strip, 0.7))
    for j in range(1, rows):
        out.append(L(x, y + j * gh, x + w, y + j * gh, 0.7))
    out.append(L(x, y + h - strip, x + w, y + h - strip, 0.7))
    for i in range(4):
        cw = (w - 12) / 4
        out.append(R(x + 4 + i * (cw + 1.3), y + h - strip + 1.2, 3.6, 3.2, 0.6))
    if code:
        out.insert(0, T(x + 2, y - 5, code, 8.6, "start"))
    return "".join(out)


def hooter_box(x, y, w=44.2, h=28.3, code="H21", label="HOOTER", size=10.5):
    return (T(x + 3, y - 6, code, 8.6, "start") + R(x, y, w, h, 1.0) +
            T(x + w / 2, y + h / 2 + size * 0.36, label, size, "middle"))


def tower_lamp(x, y, w=10.0, h=30.0, code=None, size=8.6):
    """Tower lamp: slim housing with red/amber/green (3) lamp cells.
    ``x, y`` = top-left of housing."""
    out = [R(x, y, w, h, 0.9)]
    for k in range(1, 3):
        out.append(L(x, y + k * h / 3, x + w, y + k * h / 3, 0.6))
    out.append(C(x + w / 2, y + h / 6, w * 0.22, 0.6, fill=INK))
    out.append(C(x + w / 2, y + h / 2, w * 0.22, 0.6))
    out.append(C(x + w / 2, y + 5 * h / 6, w * 0.22, 0.6))
    if code:
        out.insert(0, T(x + w / 2, y - 5, code, size, "middle"))
    return "".join(out)


# ===========================================================================
# Metering transformers
# ===========================================================================
def ct_circle(x, y, r=8.2, stubs=True):
    """Current transformer on a single-line drop: circle with 3-core secondary stubs.
    ``x, y`` = centre of the circle."""
    out = [C(x, y, r, 1.0)]
    if stubs:
        for k in (-1, 0, 1):
            out.append(L(x + r - 1.2, y + k * 2.7, x + r + 6.5, y + k * 2.7, 0.8))
    return "".join(out)


def bus_pt(x, y, r=14.4):
    """Bus potential transformer: two vertically overlapping circles.
    ``x`` = centre, ``y`` = top of the upper circle."""
    return C(x, y + r, r, 1.0) + C(x, y + r + r * 1.37, r, 1.0)


def transformer_2w(x, y, r=15.0, gap=None):
    """Two-winding transformer (control / auxiliary): two overlapping circles.
    ``x`` = centre, ``y`` = top of the upper circle."""
    gap = r * 0.62 if gap is None else gap
    return C(x, y + r, r, 1.0) + C(x, y + r + gap, r, 1.0)


# ===========================================================================
# Single-line-diagram breaker / switching symbols
# ===========================================================================
def _hatch3(x, y):
    """Three short slashes across a drop line marking a 3-phase circuit."""
    return "".join(L(x - 7, y + i * 5.2 - 2.6, x + 7, y + i * 5.2 + 2.6, 0.8) for i in range(3))


def _contact_cross(x, y, phase="3"):
    """Draw-out / isolating contact of a breaker with the pole count."""
    return (L(x - 8, y - 8, x + 8, y + 8, 1.1) + L(x + 8, y - 8, x - 8, y + 8, 1.1) +
            L(x + 14, y, x + 26, y, 0.7) + T(x + 17, y - 3, phase, 8.0, "start"))


def _terminal_block(x, y):
    """Filled terminal block of a draw-out breaker (top or bottom)."""
    return f'<rect x="{x - 4.5:.1f}" y="{y:.1f}" width="9" height="9.5" fill="{INK}"/>'


def breaker_acb(x, y_top=220.0, label="Q10", rating="4000A", tag="3WT", motor=True,
                phase="3", top_box_y=None, height=53.0):
    """Air circuit breaker (drawout) hanging from a busbar drop.

    ``x`` = drop centre, ``y_top`` = where the drop line meets the top terminal block.
    Returns dict(svg, bottom) where ``bottom`` is the y of the lower terminal (feed continues).
    """
    s = []
    yt = y_top
    s.append(_terminal_block(x, yt))
    y_contact = yt + 12
    s.append(_contact_cross(x, y_contact, phase))
    by = yt + 21
    h = height
    s.append(R(x - 17, by, 34, h, 1.3))
    # operating mechanism / release cells
    s.append(R(x - 1, by + 4.5, 14, 6.5, 0.7))
    cells = [("I>", 0.32), ("I>>", 0.55), ("I>>", 0.78)]
    for i, (txt, frac) in enumerate(cells):
        cy = by + 12 + i * (h - 13) / 3
        ch = (h - 13) / 3
        s.append(R(x - 13.5, cy, 27, ch - 0.8, 0.7))
        ty = cy + ch / 2 + 2.6
        s.append(T(x + 10.5, ty, txt, 6.6, "end"))
        if i == 2:
            s.append(earth_symbol(x + 2.5, ty - 1.2, 0.26))
    # draw-out cradle (dashed, left of the body)
    s.append(L(x - 27, by + 5, x - 27, by + h - 2, 0.8, dash="5 3"))
    for i in range(3):
        cy = by + 12 + i * (h - 13) / 3 + (h - 13) / 6
        s.append(L(x - 27, cy, x - 17, cy, 0.7, dash="4 2"))
    # closing-spring motor + auxiliary contacts
    if motor:
        s.append(C(x - 62, y_contact + 1, 8.2, 0.9) + T(x - 62, y_contact + 4.5, "M", 9.0, "middle"))
    sx = x - 52 if motor else x - 45
    for k in range(2):
        bx = sx + k * 10
        s.append(R(bx, y_contact - 5, 7.5, 7.5, 0.8) + L(bx, y_contact - 5, bx + 7.5, y_contact + 2.5, 0.55) +
                 L(bx + 7.5, y_contact - 5, bx, y_contact + 2.5, 0.55))
    s.append(T(sx - 8, y_contact + 4, label, 9.0, "end"))
    # model + rating below the body, left aligned (as on the golden sheets)
    lx = x - 47
    s.append(T(lx, by + h + 17, tag, 9.2, "start"))
    if rating:
        s.append(T(lx + (len(tag) * 0.2), by + h + 33, rating, 9.2, "start"))
    bottom = by + h + 3
    s.append(_terminal_block(x, bottom))
    bottom += 9.5
    return {"svg": "".join(s), "bottom": bottom, "body_top": by, "body_bottom": by + h}


def breaker_mccb(x, y_top=220.0, label="Q10", rating="630A", tag="3VJ", phase="3"):
    """Moulded-case circuit breaker drop (fixed pattern, 3 release cells)."""
    s = []
    yt = y_top
    s.append(_terminal_block(x, yt))
    y_contact = yt + 12
    s.append(_contact_cross(x, y_contact, phase))
    by = yt + 21
    h = 49.0
    s.append(R(x - 12, by, 24, h, 1.3))
    s.append(R(x - 9, by + 3, 18, h - 6, 0.7))
    for i, txt in enumerate(["I>", "I>>", ""]):
        cy = by + 8 + i * (h - 12) / 3
        ch = (h - 12) / 3
        s.append(L(x - 9, cy + ch, x + 9, cy + ch, 0.65))
        if txt:
            s.append(T(x + 6.5, cy + ch / 2 + 2.6, txt, 6.6, "end"))
        else:
            s.append(T(x + 6.5, cy + ch / 2 + 2.6, "I>>", 6.6, "end"))
            s.append(earth_symbol(x, cy + ch / 2 - 1, 0.24))
    # cradle (dashed) + two auxiliary contact squares
    s.append(L(x - 21, by + 4, x - 21, by + h - 1, 0.8, dash="5 3"))
    for i in range(3):
        cy = by + 8 + i * (h - 12) / 3
        s.append(L(x - 21, cy + 1, x - 12, cy + 1, 0.65, dash="4 2"))
    for k in range(2):
        bx = x - 37 + k * 10
        s.append(R(bx, y_contact - 5, 7.5, 7.5, 0.8) + L(bx, y_contact - 5, bx + 7.5, y_contact + 2.5, 0.55) +
                 L(bx + 7.5, y_contact - 5, bx, y_contact + 2.5, 0.55))
    s.append(T(x - 44, y_contact + 4, label, 9.0, "end"))
    lx = x - 47
    s.append(T(lx, by + h + 17, tag, 9.2, "start"))
    if rating:
        s.append(T(lx, by + h + 33, rating, 9.2, "start"))
    bottom = by + h + 3
    s.append(_terminal_block(x, bottom))
    bottom += 9.5
    return {"svg": "".join(s), "bottom": bottom, "body_top": by, "body_bottom": by + h}


def breaker_mpcb(x, y_top=220.0, label="Q13", rating="4.5A-6.3A", tag="3RV", phase="3", output=True):
    """Motor-protection circuit breaker (MPCB) controlling a transformer or motor."""
    s = []
    yt = y_top
    s.append(_terminal_block(x, yt))
    y_contact = yt + 12
    s.append(_contact_cross(x, y_contact, phase))
    by = yt + 21
    h = 17.0
    # two auxiliary squares to the left of the contact
    for k in range(2):
        bx = x - 37 + k * 10
        s.append(R(bx, y_contact - 5, 8, 8, 0.8) + L(bx, y_contact - 5, bx + 8, y_contact + 3, 0.55) +
                 L(bx + 8, y_contact - 5, bx, y_contact + 3, 0.55))
    s.append(T(x - 44, y_contact + 4, label, 9.0, "end"))
    s.append(R(x - 15, by, 30, h, 1.3))
    s.append(L(x - 11, by + h / 2, x - 5, by + h / 2 - 3, 1.0))
    s.append(L(x - 5, by + h / 2 - 3, x - 1, by + h / 2 + 1, 0.8))
    s.append(L(x - 15, by + h + 2, x - 15, by + h + 8, 0.7, dash="2 2"))
    s.append(T(x - 45, by + h + 17, tag, 9.2, "start"))
    if rating:
        s.append(T(x - 69, by + h + 33, rating, 9.2, "start"))
    bottom = by + h + 3
    s.append(L(x, bottom, x, bottom + 6, 1.2))
    return {"svg": "".join(s), "bottom": bottom + 6, "body_top": by, "body_bottom": by + h}


def mcb_symbol(x, y, label="MCB1", poles="2"):
    """Miniature circuit breaker on a drop: tilted body with toggle arrow."""
    cx, cy = x, y + 14
    s = [L(x, y, x, y + 5, 1.2),
         L(x, y + 22, x, y + 34, 1.2)]
    # tilted operating member
    s.append(f'<g transform="rotate(-32 {cx:.1f} {cy:.1f})">'
             f'<rect x="{cx - 10:.1f}" y="{cy - 3.5:.1f}" width="20" height="7" fill="none" stroke="{INK}" stroke-width="1.0"/>'
             f'<rect x="{cx - 4:.1f}" y="{cy - 12:.1f}" width="8" height="10" fill="none" stroke="{INK}" stroke-width="0.9"/>'
             f'</g>')
    s.append(L(x - 2, cy + 4, x - 14, cy + 15, 1.1))
    s.append(f'<polygon points="{x - 17:.1f},{cy + 18:.1f} {x - 8:.1f},{cy + 15:.1f} {x - 13:.1f},{cy + 10:.1f}" fill="{INK}"/>')
    s.append(T(x + 13, y + 18, str(poles), 8.0, "start"))
    if label:
        s.append(T(x - 14, y + 12, label, 9.0, "end"))
    return "".join(s)


def fuse_symbol(x, y, label=None, size=7.0):
    """Fuse: small rectangle on the conductor with the strike-through."""
    s = [L(x, y, x, y + size * 2.4, 1.0)]
    s.append(R(x - size / 2, y + size * 0.7, size, size, 0.9))
    s.append(L(x - size / 2, y + size * 0.7, x + size / 2, y + size * 1.7, 0.7))
    if label:
        s.append(T(x + size + 3, y + size * 1.5, label, 7.5, "start"))
    return "".join(s)


def contactor(x, y, label="K1", rating=None, w=26.0, h=34.0):
    """Power contactor: rectangle with main contact, coil and NO auxiliary contact."""
    s = [R(x - w / 2, y, w, h, 1.0)]
    s.append(L(x - w / 2 + 4, y + 9, x + 3, y + 2, 1.0))
    s.append(L(x - w / 2 + 3, y + 4, x - w / 2 + 8, y + 4, 0.8))
    s.append(f'<rect x="{x - 5:.1f}" y="{y + h - 9:.1f}" width="10" height="6" fill="none" stroke="{INK}" stroke-width="0.8"/>')
    s.append(L(x + w / 2, y + 5, x + w / 2 + 5, y + 5, 0.8))
    s.append(L(x + w / 2, y + h - 5, x + w / 2 + 5, y + h - 5, 0.8))
    s.append(T(x - w / 2 - 3, y + 10, label, 8.6, "end"))
    if rating:
        s.append(T(x - w / 2 - 3, y + 22, rating, 7.6, "end"))
    return "".join(s)


def overload_relay(x, y, label="F1", w=26.0, h=26.0):
    """Thermal overload relay: rectangle with the I> heater element."""
    s = [R(x - w / 2, y, w, h, 1.0),
         L(x - 8, y + 12, x - 3, y + 8, 1.0), L(x - 3, y + 8, x + 2, y + 12, 1.0),
         L(x - 8, y + 12, x + 2, y + 12, 0.8), L(x - 8, y + 19, x + 2, y + 19, 0.7),
         T(x + 5, y + 12, "I>", 6.2, "start"), T(x + 5, y + 20, "OL", 6.2, "start")]
    if label:
        s.append(T(x - w / 2, y - 3, label, 8.0, "start"))
    return "".join(s)


def vfd_block(x, y, w=44.0, h=28.0, text="VFD", sub=None):
    """Variable-frequency drive block (used on control/power schematics)."""
    out = [R(x - w / 2, y, w, h, 1.2), T(x, y + h / 2 + 4, text, 10.5, "middle")]
    if sub:
        out.append(T(x, y + h / 2 + 15, sub, 7.5, "middle"))
    return "".join(out)


def soft_starter(x, y, w=44.0, h=28.0, text="SOFT STARTER"):
    out = [R(x - w / 2, y, w, h, 1.2), L(x - w / 2 + 4, y + h - 4, x + w / 2 - 4, y + 4, 0.8)]
    out.append(T(x, y + h / 2 + 4, text[:3], 10.5, "middle"))
    return "".join(out)


def motor(x, y, r=13.0, label="M", sub=None):
    """Motor: circle with 'M' (3~ can be put in sub)."""
    out = [C(x, y, r, 1.1) if False else C(x, y, r, 1.1), T(x, y + 4, label, 10.5, "middle")]
    if sub:
        out.append(T(x, y + r + 11, sub, 8.0, "middle"))
    return "".join(out)


def terminal(x, y, w=9.0, h=9.0):
    """Terminal point: open circle."""
    return C(x, y + h / 2, w / 2, 0.9)


def cable_arrow(x, y, size=9.0, direction="down"):
    """Filled triangular feeder-end arrow."""
    if direction == "down":
        return f'<polygon points="{x:.1f},{y + size:.1f} {x - size * 0.5:.1f},{y - size * 0.45:.1f} {x + size * 0.5:.1f},{y - size * 0.45:.1f}" fill="{INK}"/>'
    if direction == "up":
        return f'<polygon points="{x:.1f},{y:.1f} {x - size * 0.5:.1f},{y + size * 1.4:.1f} {x + size * 0.5:.1f},{y + size * 1.4:.1f}" fill="{INK}"/>'
    if direction == "right":
        return f'<polygon points="{x + size:.1f},{y:.1f} {x - size * 0.45:.1f},{y - size * 0.5:.1f} {x - size * 0.45:.1f},{y + size * 0.5:.1f}" fill="{INK}"/>'
    if direction == "left":
        return f'<polygon points="{x - size:.1f},{y:.1f} {x + size * 0.45:.1f},{y - size * 0.5:.1f} {x + size * 0.45:.1f},{y + size * 0.5:.1f}" fill="{INK}"/>'
    return f'<polygon points="{x:.1f},{y:.1f} {x + size * 1.4:.1f},{y - size * 0.5:.1f} {x + size * 1.4:.1f},{y + size * 0.5:.1f}" fill="{INK}"/>' 


# ===========================================================================
# GA front-view pictograms (internal component positioning)
# ===========================================================================
def ga_acb(x, y, k=1.0, rating_mm=0):
    """Compact internal-layout pictogram of a draw-out ACB on the GA front view.
    ``x`` = centre, ``y`` = top of the device cradle; returns (svg, height)."""
    w, h = 50 * k, 96 * k
    s = []
    # floor-mounted draw-out cradle
    s.append(R(x - 26 * k, y, 52 * k, 84 * k, 1.0))
    s.append(R(x - 18 * k, y + 7 * k, 36 * k, 70 * k, 1.2))
    # breaker body front fascia
    s.append(R(x - 12 * k, y + 13 * k, 24 * k, 58 * k, 0.9))
    s.append(R(x - 8 * k, y + 18 * k, 16 * k, 12 * k, 0.7))
    s.append(R(x - 8 * k, y + 34 * k, 16 * k, 8 * k, 0.7))
    s.append(R(x - 8 * k, y + 46 * k, 16 * k, 8 * k, 0.7))
    s.append(C(x, y + 24 * k, 3.6 * k, 0.8))
    s.append(C(x, y + 62 * k, 3.2 * k, 0.7, fill=INK))
    s.append(L(x, y - 4 * k, x, y + 84 * k, 0.7, dash="5 3"))
    # operating handle slot
    s.append(R(x - 3 * k, y + 70 * k, 6 * k, 22 * k, 0.8))
    # auxiliary block + motor operator
    s.append(R(x + 15 * k, y + 36 * k, 10 * k, 16 * k, 0.8))
    s.append(C(x - 33 * k, y + 30 * k, 6 * k, 0.8) + T(x - 33 * k, y + 30 * k + 2.4 * k, "M", 6.5 * max(k, 0.6), "middle"))
    return "".join(s), h


def ga_mccb(x, y, k=1.0):
    """Compact MCCB pictogram for the GA internal layout; returns (svg, height)."""
    w, h = 34 * k, 50 * k
    s = [R(x - 15 * k, y, 30 * k, 42 * k, 1.1),
         R(x - 10 * k, y + 5 * k, 20 * k, 9 * k, 0.7),
         R(x - 10 * k, y + 18 * k, 20 * k, 8 * k, 0.7),
         R(x - 10 * k, y + 30 * k, 20 * k, 8 * k, 0.7),
         R(x - 3 * k, y + 9 * k, 6 * k, 25 * k, 0.8)]
    s.append(R(x - 19 * k, y + 4 * k, 4 * k, 20 * k, 0.7))
    return "".join(s), h


def ga_ctrl_trafo(x, y, k=1.0):
    """Control-transformer pictogram for the GA internal layout; returns (svg, height)."""
    r = 15 * k
    s = [C(x, y + r, r, 1.0), C(x, y + r * 1.95, r, 1.0)]
    for i in range(2):
        yy = y + r * (0.35 + i * 0.95)
        s.append(L(x - r * 0.55, yy, x + r * 0.55, yy, 0.6))
    s.append(L(x - 5 * k, y - 6 * k, x - 5 * k, y, 0.8) + L(x + 5 * k, y - 6 * k, x + 5 * k, y, 0.8))
    s.append(L(x - 5 * k, y + r * 2.95, x - 5 * k, y + r * 2.95 + 6 * k, 0.8))
    s.append(L(x + 5 * k, y + r * 2.95, x + 5 * k, y + r * 2.95 + 6 * k, 0.8))
    return "".join(s), r * 3.0


def ga_mpcb(x, y, k=1.0):
    """MPCB pictogram for the GA internal layout; returns (svg, height)."""
    s = [R(x - 12 * k, y, 24 * k, 26 * k, 1.0), L(x - 7 * k, y + 9 * k, x + 2 * k, y + 3 * k, 0.9),
         L(x - 7 * k, y + 14 * k, x + 4 * k, y + 14 * k, 0.6)]
    s.append(R(x - 3 * k, y + 16 * k, 6 * k, 7 * k, 0.7))
    return "".join(s), 26 * k


# ===========================================================================
# Catalogue (key plan): every symbol exposed to docs, legend and tests
# ===========================================================================
def _spec(sid, family, title, tags, fn, series):
    return {"id": sid, "family": family, "title": title, "tags": tags, "draw": fn, "series": series}


SYMBOL_SPECS = [
    _spec("lamp", "Indication", "Indicating lamp (capsule)", "H1 H0 H4 H5–H15 3H7–3H9 4H7–4H9", lamp_box, "SLD DL"),
    _spec("tower_lamp", "Indication", "Tower lamp", "1H7–1H9 2H7–2H9", tower_lamp, "SLD DL"),
    _spec("selector", "Control", "Selector switch, square escutcheon", "S11 S12 S15", selector_square, "SLD DL GA"),
    _spec("selector_2way", "Control", "2-way (local/remote) selector switch", "S13", selector_2way, "SLD DL GA"),
    _spec("tnc", "Control", "TNC switch (trip-neutral-close)", "S14", tnc_switch, "SLD DL GA"),
    _spec("emergency_stop", "Control", "Emergency-stop mushroom push button", "S0", emergency_stop, "SLD DL GA"),
    _spec("push_button", "Control", "Push button (trip circuit healthy)", "S5", push_button, "SLD DL GA"),
    _spec("meter", "Metering", "Panel meter (ammeter / voltmeter / MFM / hooter)", "P1 P4 P21 H21", meter_box, "SLD DL GA"),
    _spec("relay", "Protection", "Protection / auxiliary relay", "K55 K21 K56", relay_box, "SLD DL GA"),
    _spec("annunciator", "Protection", "8-window annunciator", "K29", annunciator_box, "SLD DL GA"),
    _spec("hooter", "Protection", "Electronic hooter", "H21", hooter_box, "SLD DL GA"),
    _spec("ct", "Metering", "Current transformer (3-core secondary)", "T1–T3 T4–T6", ct_circle, "SLD"),
    _spec("bus_pt", "Metering", "Bus potential transformer (single core)", "T21–T23", bus_pt, "SLD GA"),
    _spec("transformer", "Power", "Two-winding control transformer", "1T30 T30", transformer_2w, "SLD GA"),
    _spec("acb", "Switching", "Air circuit breaker, draw-out", "Q10 3WT", breaker_acb, "SLD GA"),
    _spec("mccb", "Switching", "Moulded-case circuit breaker", "Q10 3VJ", breaker_mccb, "SLD GA"),
    _spec("mpcb", "Switching", "Motor protection circuit breaker", "Q13 3RV", breaker_mpcb, "SLD GA"),
    _spec("mcb", "Switching", "Miniature circuit breaker", "MCB1 MCB2", mcb_symbol, "SLD"),
    _spec("fuse", "Switching", "Fuse", "F1 F2", fuse_symbol, "SLD schematics"),
    _spec("contactor", "Switching", "Power contactor", "K1 K2 Q20", contactor, "SLD schematics"),
    _spec("overload", "Protection", "Thermal overload relay", "F1 OL", overload_relay, "SLD schematics"),
    _spec("vfd", "Power", "Variable-frequency drive", "VFD", vfd_block, "SLD schematics"),
    _spec("soft_starter", "Power", "Soft starter", "SST", soft_starter, "SLD schematics"),
    _spec("motor", "Power", "Motor", "M", motor, "SLD schematics"),
    _spec("terminal", "Connection", "Terminal point", "X", terminal, "SLD schematics"),
    _spec("cable_arrow", "Connection", "Feeder / cable end arrow", "—", cable_arrow, "SLD"),
    _spec("ga_acb", "GA layout", "GA internal pictogram — draw-out ACB", "ACB", ga_acb, "GA"),
    _spec("ga_mccb", "GA layout", "GA internal pictogram — MCCB", "MCCB", ga_mccb, "GA"),
    _spec("ga_mpcb", "GA layout", "GA internal pictogram — MPCB", "MPCB", ga_mpcb, "GA"),
    _spec("ga_ctrl_trafo", "GA layout", "GA internal pictogram — control transformer", "1T30 T30", ga_ctrl_trafo, "GA"),
]


def catalog():
    """Return the symbol catalogue without callables (for API/docs/tests)."""
    return [{k: v for k, v in spec.items() if k != "draw"} for spec in SYMBOL_SPECS]


def draw(symbol_id, *args, **kwargs):
    """Draw a catalogued symbol by id. Without coordinates the symbol is drawn at (100, 100)."""
    for spec in SYMBOL_SPECS:
        if spec["id"] == symbol_id:
            if not args and not kwargs:
                args = (100.0, 100.0)
            return spec["draw"](*args, **kwargs)
    raise KeyError(f"unknown symbol: {symbol_id}")
