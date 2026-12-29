"""Line symbols used on the ST031 door-layout legend and single line diagram."""
from __future__ import annotations

from .drafting import T, L, R, C, E, PATH, POLY, earth_symbol


# --- indicator / push-button symbols -----------------------------------------
def lamp(cx, cy, s=13):
    """Indicator lamp: square with diagonal cross (colour is stated in the legend text)."""
    h = s / 2
    return (R(cx - h, cy - h, s, s, 0.9) + L(cx - h, cy - h, cx + h, cy + h, 0.7) +
            L(cx + h, cy - h, cx - h, cy + h, 0.7))


def pb(cx, cy, s=13, kind="S5"):
    """Push button: circle with half-filled centre (S0) or square with centre dot (S5)."""
    if kind == "S0":
        return (C(cx, cy, s * 0.72, 0.9) + C(cx, cy, s * 0.30, 0.8, fill="#000"))
    return (C(cx, cy, s * 0.62, 0.9) + L(cx, cy - s * 0.62, cx, cy + s * 0.62 * 0.1, 0.8))


def selector(cx, cy, s=24, twin=False):
    """Selector switch: square with circular escutcheon and operating handle."""
    h = s / 2
    out = [R(cx - h, cy - h, s, s, 0.9), E(cx, cy, s * 0.28, s * 0.30, 0.9)]
    if twin:
        out.append(L(cx, cy - s * 0.42, cx, cy + s * 0.42, 0.8))
        out.append(L(cx - 2.5, cy - s * 0.42, cx + 2.5, cy - s * 0.42, 0.8))
        out.append(L(cx - 2.5, cy + s * 0.42, cx + 2.5, cy + s * 0.42, 0.8))
    else:
        out.append(f'<rect x="{cx - 1.8:.1f}" y="{cy - s * 0.42:.1f}" width="3.6" height="{s * 0.84:.1f}" fill="#000"/>')
    return "".join(out)


def tnc(cx, cy, s=26):
    """TNC (trip-neutral-close) switch: black T-handle."""
    h = s / 2
    return (f'<rect x="{cx - 3.5:.1f}" y="{cy - h * 0.1:.1f}" width="7" height="{h * 1.05:.1f}" fill="#000"/>' +
            f'<polygon points="{cx:.1f},{cy - h:.1f} {cx + 7:.1f},{cy - h * 0.25:.1f} {cx - 7:.1f},{cy - h * 0.25:.1f}" fill="#000"/>' +
            f'<rect x="{cx - 9:.1f}" y="{cy + h * 0.2:.1f}" width="18" height="6" fill="none" stroke="#000" stroke-width="0.9"/>')


def meter(cx, cy, w, h, letter):
    return R(cx - w / 2, cy - h / 2, w, h, 1.0) + T(cx, cy + 4.5, letter, 12, "middle")


def annunciator(cx, cy, w=52, h=48):
    """8-window annunciator: 3 x 3 grid with the lower row of windows."""
    out = [R(cx - w / 2, cy - h / 2, w, h, 1.0)]
    for i in range(1, 3):
        out.append(L(cx - w / 2 + i * w / 3, cy - h / 2, cx - w / 2 + i * w / 3, cy + h / 2, 0.7))
    for j in range(1, 4):
        out.append(L(cx - w / 2, cy - h / 2 + j * h / 4, cx + w / 2, cy - h / 2 + j * h / 4, 0.7))
    for i in range(3):
        out.append(R(cx - w / 2 + 5 + i * (w / 3), cy + h / 2 - 11, 7, 6, 0.7))
    return "".join(out)


def relay_box(cx, cy, w, h, label, sub=None, size=9.5):
    out = R(cx - w / 2, cy - h / 2, w, h, 1.0) + T(cx, cy + 4, label, size, "middle")
    if sub:
        out += T(cx, cy + 15, sub, 8, "middle")
    return out


def tower_lamp(cx, cy, w=11, h=34):
    """Tower lamp: slim vertical box with three lamps."""
    out = [R(cx - w / 2, cy - h / 2, w, h, 0.9)]
    for k in (-1, 0, 1):
        out.append(C(cx, cy + k * h * 0.25, 2.4, 0.7, fill="#000"))
    return "".join(out)


# --- single line diagram symbols ---------------------------------------------
def breaker_body(cx, top, kind="ACB", label="Q10", rating="", with_motor=False, drawout=True):
    """Vertical breaker symbol hanging from `top`; returns (svg, bottom_y).

    ACB  : draw-out frame, closing-spring circle, contacts, I>, I>>, In, I>>, earth.
    MCCB : fixed pattern box with I>, I>>.
    MPCB : small box with thermal-magnetic release.
    """
    s = []
    if kind == "ACB":
        w, h = 34, 78
        x = cx - w / 2
        y = top + 14
        # draw-out cradle
        s.append(POLY([(x - 9, y), (x - 9, y + h), (x + w + 9, y + h), (x + w + 9, y)], 1.0, close=False))
        s.append(R(x, y, w, h, 1.1))
        # main contact / arcing contact / operating mechanism
        s.append(L(x, y + 14, x + 12, y + 14, 1.0))
        s.append(L(x + w - 12, y + 14, x + w, y + 14, 1.0))
        s.append(L(x + 12, y + 14, x + w - 6, y + 30, 1.1))
        s.append(L(x + w - 6, y + 30, x + w - 12, y + 30, 1.0))
        s.append(L(x + 4, y + 30, x + w - 4, y + 30, 0.7))
        # closing spring motor (only drawn on the incomer)
        if with_motor:
            s.append(C(cx - 34, y + 4, 9, 0.9) + T(cx - 34, y + 8, "M", 9, "middle"))
            s.append(L(cx - 25, y + 4, cx - 17, y + 4, 0.8))
            s.append(C(cx, y + 4, 6, 0.9, fill="#000"))
            s.append(L(cx, y - 6, cx, y + 10, 0.8))
        else:
            s.append(C(cx, y + 4, 6, 0.9, fill="#000"))
        for i, txt in enumerate(["I>", "I>>", "In", "I>>"]):
            yy = y + 26 + i * 11
            s.append(L(x + 5, yy, x + 15, yy, 0.6))
            s.append(L(x + 15, yy, x + 19, yy - 5, 0.8))
            s.append(L(x + 19, yy + 5, x + 23, yy, 0.8))
            s.append(T(x + w - 5, yy + 3, txt, 6.5, "end"))
        s.append(L(cx, y + 14, cx, y + 28, 1.0))
        s.append(L(cx, y + h - 10, cx, y + h, 1.4))
        s.append(L(cx - 4, y + h - 10, cx + 4, y + h - 10, 1.2))
        # earth symbol below the breaker (protective earth of the cradle)
        s.append(earth_symbol(cx + 0.5, y + h - 2, 0.42))
        s.append(L(cx, y + h + 8, cx, y + h, 0.8))
        # open/close cross marks on the top link
        s.append(L(cx - 4, y - 7, cx + 4, y + 1, 0.8))
        s.append(L(cx + 4, y - 7, cx - 4, y + 1, 0.8))
        s.append(T(cx - 22, y - 3, label, 9, "end"))
        s.append(T(cx - 10, y + 34, "", 7, "end"))
        bottom = y + h + 14
        # name under the breaker (e.g. "3WT" + rating)
        s.append(T(cx - 28, y + h + 22, "3WT", 8.5, "start"))
        if rating:
            s.append(T(cx + 28, y + h + 22, rating, 8.5, "end"))
        return "".join(s), bottom
    if kind == "MCCB":
        w, h = 24, 30
        x, y = cx - w / 2, top + 10
        s.append(T(x - 5, y - 4, label, 9, "end"))
        s.append(R(x, y, w, h, 1.0))
        s.append(L(x + 3, y + 5, x + w - 3, y + 5, 0.8))
        s.append(L(x + 3, y + 11, x + 9, y + 5, 0.8))
        s.append(L(x + 9, y + 5, x + 13, y + 12, 0.8))
        s.append(L(x + 3, y + 13, x + w - 3, y + 13, 0.6))
        s.append(T(x + w - 3, y + 21, "I>", 6.5, "end"))
        s.append(T(x + w - 3, y + 27, "I>>", 6.5, "end"))
        s.append(T(x - 24, y + h + 14, "3VJ", 8.5, "start"))
        if rating:
            s.append(T(cx + 22, y + h + 14, rating, 8.5, "start"))
        return "".join(s), y + h + 8
    # MPCB / MCB (Q13 / MCB1 / Q12)
    w, h = 22, 24
    x, y = cx - w / 2, top + 12
    s.append(R(x, y, w, h, 1.0))
    s.append(L(x - 8, y + 9, x, y + 9, 0.9))
    s.append(L(x + w, y + 9, x + w + 8, y + 9, 0.9))
    s.append(L(cx - 4, y + 15, cx + 5, y + 8, 0.9))
    s.append(L(cx - 5, y + 19, cx + 5, y + 13, 0.7))
    s.append(T(cx, y - 5, label, 9, "middle"))
    s.append(T(cx - 20, y + 2, rating, 7.5, "start"))
    return "".join(s), y + h + 6


def mcb_symbol(cx, cy, label="", rating=""):
    """Miniature circuit breaker: diagonal contact with cross and terminals."""
    s = [L(cx, cy - 22, cx, cy + 22, 1.0)]
    s.append(L(cx - 14, cy - 4, cx + 6, cy - 14, 1.0))
    s.append(L(cx + 2, cy - 10, cx - 2, cy - 20, 0.8))
    s.append(L(cx - 4, cy - 9, cx + 1, cy - 1, 0.8))
    s.append(C(cx, cy, 2.2, 0.8, fill="#000"))
    if label:
        s.append(T(cx - 20, cy - 12, label, 8, "start"))
    if rating:
        s.append(T(cx - 20, cy + 16, rating, 7, "start"))
    return "".join(s)


def transformer(cx, cy, r=15):
    """Two-winding transformer: two overlapping circles."""
    return (C(cx, cy - r * 0.55, r, 1.0) + C(cx, cy + r * 0.55, r, 1.0))


def ct_symbol(cx, cy, r=10):
    """Current transformer: circle on the line with two secondary leads."""
    return (C(cx, cy, r, 1.0) + L(cx + r * 0.55, cy + r * 0.75, cx + r + 14, cy + r * 0.75, 0.9) +
            L(cx + r * 0.55, cy + r * 1.15, cx + r + 14, cy + r * 1.15, 0.9))


def bus_pt(cx, cy, r=15):
    """Bus potential transformer: two overlapping circles with a tap."""
    return C(cx, cy - r * 0.5, r, 1.0) + C(cx, cy + r * 0.5, r, 1.0)


def arrow_down(x, y, size=8):
    return f'<polygon points="{x:.1f},{y:.1f} {x - size * 0.5:.1f},{y - size * 1.4:.1f} {x + size * 0.5:.1f},{y - size * 1.4:.1f}" fill="#000"/>'


def arrow_left(x, y, size=7):
    return f'<polygon points="{x:.1f},{y:.1f} {x + size * 1.4:.1f},{y - size * 0.5:.1f} {x + size * 1.4:.1f},{y + size * 0.5:.1f}" fill="#000"/>'


def arrow_right(x, y, size=7):
    return f'<polygon points="{x:.1f},{y:.1f} {x - size * 1.4:.1f},{y - size * 0.5:.1f} {x - size * 1.4:.1f},{y + size * 0.5:.1f}" fill="#000"/>'
