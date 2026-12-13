"""Generate the "night drive" artwork: hero drift scene, section signs, mission cards, footer.

    python build_scene.py      # writes ../assets/*.svg   (standard library only)

Source of truth = this script (never hand-edit the SVGs).
The car is a small 3D model, projected once per animation frame.
"""
import base64
import math
import random
from pathlib import Path

ASSETS = Path(__file__).parent.parent / "assets"
SHOTS = Path(__file__).parent / "data" / "wp"

PINK, CYAN, AMBER, INK = "#FF4D9D", "#3EE6E0", "#FFB454", "#0D0A1F"
HEAVY = "Impact,'Anton','Oswald','Arial Narrow Bold','Arial Black',sans-serif"
MONO = "'JetBrains Mono','Fira Code',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

# ---------------------------------------------------------------- camera
W, H = 1180, 560
HY = 270                      # horizon
FOCAL, CAM_H, CAM_D, CX = 1000.0, 6.0, 35.5, 660.0

# ---------------------------------------------------------------- drift loop
LOOP, FRAMES = 9.0, 144
RX, RY = 12.5, 7.5            # figure-eight half width / half depth (world units)
CAR_SCALE = 1.35


def n(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def project(p):
    x, y, z = p                                   # x right, y away from camera, z up
    d = y + CAM_D
    return CX + FOCAL * x / d, HY + FOCAL * (CAM_H - z) / d


def pts(poly):
    return " ".join(f"{n(x)},{n(y)}" for x, y in map(project, poly))


def svg(w, h, body, label, extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{label}"{extra}><title>{label}</title>{body}</svg>')


def text(x, y, s, size, fill, family=MONO, extra=""):
    return f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{fill}" {extra}>{s}</text>'


# ---------------------------------------------------------------- 3D car
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def mean(ps): return tuple(sum(c) / len(ps) for c in zip(*ps))


def unit(a):
    m = math.sqrt(dot(a, a)) or 1
    return (a[0] / m, a[1] / m, a[2] / m)


LIGHT = unit((-0.5, -0.6, 0.75))


def shade(hexcol, k):
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{max(0, min(255, int(c * k))):02x}" for c in (r, g, b))


class Car:
    def __init__(self, x, y, heading, steer=0.0, paint="#E8206F", scale=1.0):
        self.x, self.y, self.h, self.steer, self.paint, self.k = x, y, heading, steer, paint, scale

    def world(self, p):
        """car space (forward, left, up) -> world"""
        c, s = math.cos(self.h), math.sin(self.h)
        f, l, u = (v * self.k for v in p)
        return (self.x + f * c - l * s, self.y + f * s + l * c, u)

    def face(self, poly, center, col, flat=False, extra=""):
        w = [self.world(p) for p in poly]
        nrm = unit(cross(sub(w[1], w[0]), sub(w[2], w[0])))
        fc = mean(w)
        if dot(nrm, sub(fc, self.world(center))) < 0:
            nrm = (-nrm[0], -nrm[1], -nrm[2])
        if dot(nrm, sub((0, -CAM_D, CAM_H), fc)) <= 0:            # back face
            return ""
        fill = col if flat else shade(col, 0.55 + 0.65 * max(0, dot(nrm, LIGHT)))
        return f'<polygon points="{pts(w)}" fill="{fill}" stroke="{fill}" stroke-width=".6" stroke-linejoin="round"{extra}/>'

    def prism(self, profile, widths, cols):
        """side profile [(forward, up)] extruded sideways; widths = half width per point,
        cols = colour of the strip that starts at each point, cols[-1] = side colour."""
        out = []
        center = (sum(p[0] for p in profile) / len(profile), 0, sum(p[1] for p in profile) / len(profile))
        m = len(profile)
        for i in range(m):
            j = (i + 1) % m
            (a, az), (b, bz) = profile[i], profile[j]
            out.append(self.face([(a, widths[i], az), (b, widths[j], bz), (b, -widths[j], bz), (a, -widths[i], az)],
                                 center, cols[i]))
        for side in (1, -1):
            out.append(self.face([(a, side * widths[i], z) for i, (a, z) in enumerate(profile)], center, cols[-1]))
        return "".join(out)

    def wheel(self, fwd, side):
        r, half, seg = 0.47, 0.2, 14
        turn = self.steer if fwd > 0 else 0.0
        c, s = math.cos(turn), math.sin(turn)
        ly = side * 0.98

        def ring(off, rad):
            return [(fwd + rad * math.cos(a) * c - off * s, ly + rad * math.cos(a) * s + off * c,
                     r + rad * math.sin(a)) for a in (2 * math.pi * i / seg for i in range(seg))]

        inner, outer = ring(-side * half, r), ring(side * half, r)
        center = (fwd, ly, r)
        out = [self.face([inner[i], inner[(i + 1) % seg], outer[(i + 1) % seg], outer[i]], center, "#171522")
               for i in range(seg)]
        out.append(self.face(inner, center, "#141220"))
        out.append(self.face(outer, center, "#201C30"))
        out.append(self.face(ring(side * (half + 0.01), r * 0.58), center, "#D9DCEB", flat=True))
        out.append(self.face(ring(side * (half + 0.02), r * 0.2), center, "#4A4668", flat=True))
        return "".join(out)

    def draw(self):
        p, glass = self.paint, "#2B3566"
        depth = lambda q: self.world(q)[1]
        wheels = sorted([(f, s) for f in (1.45, -1.4) for s in (1, -1)],
                        key=lambda q: -depth((q[0], q[1], 0)))
        # a wheel covers the body only when the camera is outside its side of the car
        cam_left = self.x * math.sin(self.h) - (CAM_D + self.y) * math.cos(self.h)
        near = [q for q in wheels if q[1] * cam_left > self.k]
        far = [q for q in wheels if q not in near]

        body = self.prism([(2.25, .32), (2.32, .66), (2.0, .86), (.85, 1.02), (-1.55, 1.1), (-2.22, 1.02), (-2.2, .34)],
                          [.86, .92, .96, 1.0, 1.0, .94, .92], [p, p, p, p, p, p, "#1B1830", p])
        body_c = (0, 0, .7)
        lamps = []
        for s in (1, -1):
            lamps.append(self.face([(2.335, s * .8, .62), (2.335, s * .4, .62), (2.3, s * .4, .72), (2.3, s * .8, .72)],
                                   body_c, "#FFF6C9", flat=True))
            lamps.append(self.face([(-2.235, s * .84, .76), (-2.235, s * .34, .76), (-2.245, s * .34, .95), (-2.245, s * .84, .95)],
                                   body_c, "#FF2D2D", flat=True))
            # racing stripes over the hood and boot
            for a, b, za, zb in ((2.0, .85, .865, 1.025), (-1.55, -2.22, 1.105, 1.025)):
                lamps.append(self.face([(a, s * .34, za), (b, s * .34, zb), (b, s * .14, zb), (a, s * .14, za)],
                                       body_c, "#F6F3FF"))
        cabin = self.prism([(.85, 1.02), (.05, 1.56), (-.85, 1.58), (-1.55, 1.1)],
                           [.9, .7, .7, .9], [glass, p, glass, p, glass])
        wing = (self.prism([(-1.85, 1.05), (-1.95, 1.34), (-2.05, 1.34), (-2.0, 1.05)], [.62] * 4, ["#1B1830"] * 5)
                + self.prism([(-1.8, 1.33), (-2.3, 1.36), (-2.3, 1.45), (-1.85, 1.43)], [1.0] * 4, [p] * 5))

        top = [cabin, wing] if depth((-2.0, 0, 1.3)) < depth((-.3, 0, 1.3)) else [wing, cabin]
        return ("".join(self.wheel(*q) for q in far) + body + "".join(lamps)
                + "".join(self.wheel(*q) for q in near) + "".join(top))


# ---------------------------------------------------------------- drift path
def path_at(t):
    """t in [0,1) -> position, heading, steering angle, curvature"""
    a = 2 * math.pi * t
    x, y = RX * math.sin(a), RY * math.sin(2 * a)
    dx, dy = RX * math.cos(a), 2 * RY * math.cos(2 * a)
    ddx, ddy = -RX * math.sin(a), -4 * RY * math.sin(2 * a)
    k = (dx * ddy - dy * ddx) / (dx * dx + dy * dy) ** 1.5
    slip = math.radians(42) * math.tanh(k * 9)                     # nose points into the corner
    return x, y, math.atan2(dy, dx) + slip, -slip * 0.8, k


def rear_wheel(t, side):
    x, y, h, _, _ = path_at(t % 1)
    f, l = -1.4 * CAR_SCALE, side * 0.98 * CAR_SCALE
    return (x + f * math.cos(h) - l * math.sin(h), y + f * math.sin(h) + l * math.cos(h), 0)


# ---------------------------------------------------------------- scenery
def sun(cx, cy, r, ident):
    bars = "".join(f'<rect x="{cx - r}" y="{cy - r * .25 + i * r * .2 + i * i * 2:.0f}" width="{2 * r}" height="{3 + i * 1.8:.0f}" fill="black"/>'
                   for i in range(6))
    return (f'<defs><mask id="{ident}"><rect x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" fill="white"/>{bars}</mask>'
            f'<linearGradient id="{ident}g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFE27A"/><stop offset=".55" stop-color="#FF8A5B"/><stop offset="1" stop-color="#FF2E88"/></linearGradient></defs>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#{ident}g)" mask="url(#{ident})"/>')


def skyline(base, width, lo, hi, fill, seed, lights=0.0):
    rng = random.Random(seed)
    out, x = [], -10
    while x < width:
        bw, bh = rng.randint(34, 78), rng.randint(lo, hi)
        out.append(f'<rect x="{x}" y="{base - bh}" width="{bw}" height="{bh}" fill="{fill}"/>')
        if rng.random() < .3:
            out.append(f'<rect x="{x + bw // 2}" y="{base - bh - 18}" width="2" height="18" fill="{fill}"/>')
        if lights:
            for wx in range(x + 7, x + bw - 8, 11):
                for wy in range(base - bh + 8, base - 8, 13):
                    if rng.random() < lights:
                        col = rng.choice([AMBER, AMBER, CYAN, PINK])
                        blink = (f'<animate attributeName="opacity" values="1;.15;1" dur="{rng.randint(3, 9)}s" repeatCount="indefinite"/>'
                                 if rng.random() < .08 else "")
                        out.append(f'<rect x="{wx}" y="{wy}" width="4" height="6" fill="{col}" fill-opacity=".8">{blink}</rect>')
        x += bw + rng.randint(2, 14)
    return "".join(out)


def palm(x, base, height, lean, col="#120B24"):
    tx, ty = x + lean, base - height
    trunk = (f'<path d="M{x - 6} {base}Q{x + lean * .15} {base - height * .55} {tx - 2} {ty}L{tx + 3} {ty}'
             f'Q{x + lean * .35 + 8} {base - height * .5} {x + 7} {base}Z" fill="{col}"/>')
    leaves = []
    for ex, ey in ((-70, 22), (-58, -18), (-18, -40), (30, -36), (64, -12), (68, 30)):
        s = height / 180
        ex, ey = ex * s, ey * s
        leaves.append(f'<path d="M{tx} {ty}Q{tx + ex * .5:.0f} {ty + ey * .5 - 26 * s:.0f} {tx + ex:.0f} {ty + ey:.0f}'
                      f'Q{tx + ex * .45:.0f} {ty + ey * .4 - 6 * s:.0f} {tx} {ty + 6}Z" fill="{col}"/>')
    return trunk + "".join(leaves)


# ---------------------------------------------------------------- hero
def hero():
    step = LOOP / FRAMES
    states = [path_at(i / FRAMES) for i in range(FRAMES)]
    o = [f'<style>.f{{visibility:hidden;animation:f {LOOP}s step-end infinite}}'
         f'@keyframes f{{0%{{visibility:visible}}{100 / FRAMES:.5f}%,100%{{visibility:hidden}}}}'
         f'.s{{opacity:0;transform-box:fill-box;transform-origin:center;animation:s {LOOP}s linear infinite}}'
         '@keyframes s{0%{opacity:.75;transform:scale(.45)}6%{opacity:.4;transform:translateY(-9px) scale(1.7)}'
         '15%,100%{opacity:0;transform:translateY(-24px) scale(2.9)}}</style>',
         '<defs><clipPath id="c"><rect width="1180" height="560" rx="14"/></clipPath>'
         '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0B0724"/><stop offset=".55" stop-color="#3B1466"/>'
         '<stop offset=".82" stop-color="#B1276F"/><stop offset="1" stop-color="#FF8A5B"/></linearGradient>'
         '<linearGradient id="road" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3A1B4A"/><stop offset=".25" stop-color="#1C1430"/><stop offset="1" stop-color="#0E0B1A"/></linearGradient>'
         '<radialGradient id="smoke"><stop offset="0" stop-color="#F4ECFF" stop-opacity=".75"/><stop offset="1" stop-color="#C9B8E8" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="glow"><stop offset="0" stop-color="{CYAN}" stop-opacity=".55"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient></defs>',
         '<g clip-path="url(#c)">', f'<rect width="{W}" height="{HY}" fill="url(#sky)"/>']

    rng = random.Random(3)
    for i in range(70):
        tw = (f'<animate attributeName="opacity" values=".9;.1;.9" dur="{rng.randint(2, 6)}s" repeatCount="indefinite"/>' if i % 4 == 0 else "")
        o.append(f'<circle cx="{rng.randint(0, W)}" cy="{rng.randint(0, 150)}" r="{rng.choice([.7, 1, 1.3])}" fill="#fff" opacity=".7">{tw}</circle>')
    o.append(sun(900, 208, 118, "sun"))
    o.append(skyline(HY, W, 30, 100, "#4A1C66", 11))
    o.append(skyline(HY, W, 14, 62, "#1A0E33", 5, lights=.28))

    # ground
    o.append(f'<rect y="{HY}" width="{W}" height="{H - HY}" fill="url(#road)"/><rect y="{HY}" width="{W}" height="2" fill="{PINK}"/>')
    for x in range(-60, 61, 8):
        a, b = project((x, 90, 0)), project((x, -12, 0))
        o.append(f'<line x1="{n(a[0])}" y1="{n(a[1])}" x2="{n(b[0])}" y2="{n(b[1])}" stroke="{PINK}" stroke-opacity=".13"/>')
    for y in (-10, -5, 2, 12, 28, 55):
        sy = project((0, y, 0))[1]
        o.append(f'<line x1="0" y1="{n(sy)}" x2="{W}" y2="{n(sy)}" stroke="{PINK}" stroke-opacity=".13"/>')
    o.append(palm(70, 345, 225, 34) + palm(1105, 360, 250, -46) + palm(1158, 320, 165, -14))

    # tyre marks: faint permanent rubber + a bright fresh trail that follows the car
    for side in (1, -1):
        lap = [project(rear_wheel(i / FRAMES, side)) for i in range(2 * FRAMES + 1)]
        d = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in lap)
        cum = [0.0]
        for (ax, ay), (bx, by) in zip(lap, lap[1:]):
            cum.append(cum[-1] + math.hypot(bx - ax, by - ay))
        half = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in lap[:FRAMES + 1])
        o.append(f'<path d="{half}" fill="none" stroke="#05030B" stroke-opacity=".55" stroke-width="5" stroke-linejoin="round"/>')
        trail = 26                                                  # frames of fresh rubber
        offs = ";".join(n(-cum[FRAMES + i - trail]) for i in range(FRAMES + 1))
        lens = ";".join(f"{n(cum[FRAMES + i] - cum[FRAMES + i - trail])} 99999" for i in range(FRAMES + 1))
        o.append(f'<path d="{d}" fill="none" stroke="{PINK}" stroke-opacity=".6" stroke-width="3" stroke-linejoin="round" stroke-dasharray="0 99999">'
                 f'<animate attributeName="stroke-dashoffset" values="{offs}" dur="{LOOP}s" repeatCount="indefinite"/>'
                 f'<animate attributeName="stroke-dasharray" values="{lens}" dur="{LOOP}s" repeatCount="indefinite"/></path>')

    # smoke from the rear tyres
    for i in range(0, FRAMES, 2):
        for side in (1, -1):
            w = rear_wheel(i / FRAMES, side)
            x, y = project((w[0], w[1], .3))
            r = (6 + 14 * min(1, abs(states[i][4]) * 8)) * 30 / (w[1] + CAM_D)
            o.append(f'<circle class="s" cx="{n(x + side * 2)}" cy="{n(y)}" r="{n(r)}" fill="url(#smoke)" style="animation-delay:{i * step - LOOP:.4f}s"/>')

    # car frames
    for i, (x, y, h, steer, _) in enumerate(states):
        gx, gy = project((x, y, 0))
        s = FOCAL / (y + CAM_D)
        o.append(f'<g class="f" style="animation-delay:{i * step - LOOP:.4f}s">'
                 f'<ellipse cx="{n(gx)}" cy="{n(gy)}" rx="{n(s * 4.4)}" ry="{n(s * 1.1)}" fill="url(#glow)"/>'
                 f'<ellipse cx="{n(gx)}" cy="{n(gy)}" rx="{n(s * 2.7)}" ry="{n(s * .57)}" fill="#000" fill-opacity=".45"/>'
                 + Car(x, y, h, steer, scale=CAR_SCALE).draw() + "</g>")

    # title
    def title(dx, dy, fill, extra=""):
        return text(48 + dx, 128 + dy, "BASITH AHAMAD", 92, fill, HEAVY,
                    f'textLength="560" lengthAdjust="spacingAndGlyphs" {extra}')

    o.append('<g transform="skewX(-7) translate(16 0)">' + title(6, 6, PINK) + title(-3, -2, CYAN)
             + title(0, 0, "#FFFFFF", f'stroke="{INK}" stroke-width="2"') + "</g>")
    o.append(f'<rect x="48" y="146" width="436" height="30" fill="{INK}" fill-opacity=".85"/><rect x="48" y="146" width="5" height="30" fill="{AMBER}"/>')
    o.append(text(66, 166, "SOFTWARE ENGINEER · WORDPRESS DEVELOPER", 15, "#fff",
                  extra='textLength="402" lengthAdjust="spacingAndGlyphs" font-weight="700"'))
    o.append(text(50, 34, "▌SRI LANKA · FREE ROAM", 14, CYAN, extra='font-weight="700" letter-spacing="2"'))

    # HUD: stars + status
    stars = "".join(text(1006 + i * 30, 52, "★", 30, AMBER, "'Segoe UI Symbol',sans-serif",
                         f'stroke="{INK}" stroke-width="3" paint-order="stroke"')
                    + "" for i in range(5))
    o.append(stars)
    o.append(f'<rect x="936" y="68" width="220" height="26" rx="4" fill="{INK}" fill-opacity=".75"/>')
    o.append(text(1146, 86, "BUILD · LEARN · SHIP", 13, "#7CFFB2",
                  extra='text-anchor="end" font-weight="700" textLength="190" lengthAdjust="spacingAndGlyphs"'))

    # HUD: minimap
    mx, my, mr = 104, 462, 70
    o.append(f'<circle cx="{mx}" cy="{my}" r="{mr}" fill="{INK}" fill-opacity=".85" stroke="#fff" stroke-opacity=".8" stroke-width="3"/>')
    for k in (-36, -12, 12, 36):
        half = math.sqrt(mr * mr - k * k) - 4
        o.append(f'<line x1="{n(mx - half)}" y1="{my + k}" x2="{n(mx + half)}" y2="{my + k}" stroke="#3A3360"/>'
                 f'<line x1="{mx + k}" y1="{n(my - half)}" x2="{mx + k}" y2="{n(my + half)}" stroke="#3A3360"/>')
    mini = [(mx + p[0] / RX * 50, my - p[1] / RY * 28) for p in states]
    o.append(f'<path d="M{"L".join(f"{n(x)} {n(y)}" for x, y in mini)}Z" fill="none" stroke="{PINK}" stroke-width="3"/>')
    xs = ";".join(n(x) for x, _ in mini + mini[:1])
    ys = ";".join(n(y) for _, y in mini + mini[:1])
    o.append(f'<circle r="6" fill="{CYAN}" stroke="#fff" stroke-width="2"><animate attributeName="cx" values="{xs}" dur="{LOOP}s" repeatCount="indefinite"/>'
             f'<animate attributeName="cy" values="{ys}" dur="{LOOP}s" repeatCount="indefinite"/></circle>')
    o.append(text(mx, my - mr - 8, "N", 13, "#fff", extra='text-anchor="middle" font-weight="700"'))

    # pop-up at the apex of each lobe
    popup = text(1140, 530, "NICE DRIFT!", 34, AMBER, HEAVY,
                 f'text-anchor="end" stroke="{INK}" stroke-width="5" paint-order="stroke"')
    for begin in (.2, .7):
        o.append(f'<g opacity="0">{popup}'
                 f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="0;{begin};{begin + .03:.2f};{begin + .14:.2f};{begin + .18:.2f};1" dur="{LOOP}s" repeatCount="indefinite"/></g>')

    o.append("</g>")
    return svg(W, H, "".join(o), "Basith Ahamad - Software Engineer. A sports car drifting figure eights in a sunset city.")


# ---------------------------------------------------------------- section signs
def sign(number, title, sub_):
    w = 64 + len(title) * 19
    body = (f'<rect width="1180" height="68" rx="10" fill="{INK}"/>'
            f'<path d="M24 0H{w + 40}L{w + 16} 68H0V24Z" fill="{PINK}"/>'
            + text(22, 46, number, 26, INK, HEAVY)
            + text(64, 46, title, 32, "#fff", HEAVY, f'textLength="{len(title) * 17}" lengthAdjust="spacingAndGlyphs"')
            + text(w + 58, 41, sub_, 16, CYAN, extra='letter-spacing="1"')
            + f'<line x1="{w + 58}" y1="54" x2="1156" y2="54" stroke="{AMBER}" stroke-width="3" stroke-dasharray="22 14">'
              '<animate attributeName="stroke-dashoffset" from="36" to="0" dur=".8s" repeatCount="indefinite"/></line>')
    return svg(1180, 68, body, title.title())


# ---------------------------------------------------------------- mission cards
ART = {
    "herit": (f'<path d="M150 74h60l8 62h-76z" fill="{PINK}"/><path d="M164 80V68a16 16 0 0 1 32 0v12" fill="none" stroke="#fff" stroke-width="5"/>'
              f'<circle cx="208" cy="112" r="20" fill="{INK}" fill-opacity=".35" stroke="{CYAN}" stroke-width="5"/><path d="M222 126l18 18" stroke="{CYAN}" stroke-width="7" stroke-linecap="round"/>'),
    "detect": (f'<path d="M132 138C128 82 174 56 232 58C234 110 198 146 132 138Z" fill="#2FBF71"/><path d="M128 146C156 120 184 96 214 76" fill="none" stroke="#0D3B24" stroke-width="4"/>'
               f'<path d="M120 62v-14h18M240 62v-14h-18M120 134v18h18M240 134v18h-18" fill="none" stroke="{CYAN}" stroke-width="4"/>'),
    "tile": (f'<g stroke="{INK}" stroke-width="2"><path d="M180 48l60 30-60 30-60-30z" fill="{AMBER}"/><path d="M120 78l60 30v52l-60-30z" fill="{PINK}"/><path d="M240 78l-60 30v52l60-30z" fill="#8B5CF6"/>'
             f'<path d="M150 63l60 30M210 63l-60 30M150 93v52M210 93v52M120 104l60 30 60-30" fill="none"/></g>'),
}


def card(number, name, lines, tags, art, sky):
    o = [f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1B0F3D"/><stop offset="1" stop-color="{sky}"/></linearGradient>'
         '<clipPath id="c"><rect width="360" height="340" rx="14"/></clipPath></defs><g clip-path="url(#c)">',
         f'<rect width="360" height="340" fill="{INK}"/><rect width="360" height="170" fill="url(#g)"/>',
         skyline(170, 360, 14, 52, "#140C2B", int(number)), ART[art],
         f'<rect x="14" y="14" width="112" height="24" fill="{INK}"/>',
         text(70, 31, f"MISSION {number}", 13, AMBER, extra='text-anchor="middle" font-weight="700"'),
         f'<rect y="170" width="360" height="4" fill="{PINK}"/>',
         text(20, 212, name, 30, "#fff", HEAVY, 'letter-spacing="1"')]
    for i, line in enumerate(lines):
        o.append(text(20, 238 + i * 19, line, 13, "#C9C3E6", extra=f'textLength="{len(line) * 7.6:.0f}" lengthAdjust="spacingAndGlyphs"'))
    x = 20
    for t in tags:
        tw = len(t) * 7.2 + 16
        o.append(f'<rect x="{x:.0f}" y="298" width="{tw:.0f}" height="24" rx="4" fill="none" stroke="{CYAN}" stroke-opacity=".7"/>')
        o.append(text(f"{x + 8:.0f}", 314, t, 12, CYAN, extra=f'textLength="{len(t) * 7.2:.0f}" lengthAdjust="spacingAndGlyphs"'))
        x += tw + 7
    o.append('</g>')
    return svg(360, 340, "".join(o), f"{name}: {' '.join(lines)}")


# ---------------------------------------------------------------- WordPress site cards
WP_SITES = [  # slug (screenshot in data/wp), title, caption
    ('treeservicesbuffalo', 'Treeservices Buffalo NY', 'Tree service company'),
    ('buffalotreeteam', 'The Buffalo Tree Team', 'Tree service, gallery + quote form'),
    ('kdtoolrental', 'KD Tool Rental', 'Equipment rental + quote form'),
    ('rochesterfencing', 'Rochester Fencing', 'Fence installation and repair'),
    ('kdnursery', 'KD Nursery', 'Nursery and landscape supply'),
    ('stumpgrinding', 'Stump Grinding Albany NY', 'Stump grinding and tree care'),
    ('primelandscapers', 'Prime Landscapers', 'Landscaping and snow removal'),
    ('bostontree', 'Boston NY Tree Service', 'Photo-upload estimate form'),
    ('fenceontario', 'Fence Ontario', 'Fence, deck and railing contractor'),
    ('amera', 'Amera', 'Watch brand business website'),
    ('doormenrealty', 'Doormen Realty', 'Real estate agency, Buffalo NY'),
    ('freightways', 'Freightways PNG', 'Freight forwarding + quote form'),
]


def site_card(slug, title, caption):
    shot = base64.b64encode((SHOTS / f"{slug}.jpg").read_bytes()).decode()
    body = ('<defs><clipPath id="c"><rect width="360" height="300" rx="14"/></clipPath></defs><g clip-path="url(#c)">'
            f'<rect width="360" height="300" fill="{INK}"/>'
            f'<image width="360" height="225" href="data:image/jpeg;base64,{shot}"/>'
            f'<rect y="225" width="360" height="4" fill="{PINK}"/>'
            + text(18, 259, title.upper(), 22, "#fff", HEAVY, 'letter-spacing="1"')
            + text(18, 283, caption, 12, CYAN)
            + text(342, 283, "VISIT ↗", 12, AMBER, extra='text-anchor="end" font-weight="700"')
            + '</g>')
    return svg(360, 300, body, f"{title}: {caption}")


# ---------------------------------------------------------------- footer
def footer():
    fw, fh = 1180, 210
    car = Car(0, 0, 0.0, paint="#E8206F").draw()
    cx, cy = project((0, 0, 0))
    o = [f'<defs><clipPath id="c"><rect width="{fw}" height="{fh}" rx="14"/></clipPath>'
         '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0B0724"/><stop offset=".6" stop-color="#4A1668"/><stop offset="1" stop-color="#FF7A66"/></linearGradient></defs>',
         '<style>.d{animation:d 7s linear infinite}@keyframes d{from{transform:translateX(-180px)}to{transform:translateX(1360px)}}</style>',
         f'<g clip-path="url(#c)"><rect width="{fw}" height="160" fill="url(#sky)"/>', sun(590, 150, 72, "fsun"),
         skyline(160, fw, 12, 56, "#1A0E33", 21, lights=.2), palm(60, 165, 110, 18), palm(1125, 165, 125, -24),
         f'<rect y="160" width="{fw}" height="50" fill="#0E0B1A"/><rect y="160" width="{fw}" height="2" fill="{PINK}"/>',
         f'<line x1="0" y1="188" x2="{fw}" y2="188" stroke="{AMBER}" stroke-width="3" stroke-dasharray="36 26"/>',
         text(590, 52, "THANKS FOR VISITING", 40, "#fff", HEAVY,
              f'text-anchor="middle" textLength="420" lengthAdjust="spacingAndGlyphs" stroke="{INK}" stroke-width="5" paint-order="stroke"'),
         text(590, 78, "drive safe · see you on the next commit", 14, CYAN, extra='text-anchor="middle"'),
         f'<g class="d"><g transform="translate(0 182) scale(.82) translate({n(-cx)} {n(-cy)})">{car}</g></g></g>']
    return svg(fw, fh, "".join(o), "Thanks for visiting")


def main():
    files = {
        "hero-drift.svg": hero(),
        "sign-player.svg": sign("01", "THE PLAYER", "about me"),
        "sign-garage.svg": sign("02", "THE GARAGE", "tools under the hood"),
        "sign-wordpress.svg": sign("03", "WORDPRESS SITES", "built for real businesses"),
        "sign-missions.svg": sign("04", "MISSIONS", "things I have built"),
        "sign-stats.svg": sign("05", "STREET STATS", "contributions and streak"),
        "sign-contacts.svg": sign("06", "CONTACTS", "give me a call"),
        "mission-heritedge.svg": card("01", "HERIT-EDGE", ["AI-powered multi-vendor e-commerce", "platform with image-based visual", "product search."],
                                      ["PHP", "FastAPI", "MobileNetV2", "MySQL"], "herit", "#8E2A74"),
        "mission-detectx.svg": card("02", "DETECTX", ["Deep learning web app detecting 38", "crop disease classes, with real-time", "remedies."],
                                    ["Python", "TensorFlow", "Flask"], "detect", "#14606A"),
        "mission-tileviz.svg": card("03", "TILEVIZ", ["Real-time interactive 3D showroom", "tile visualizer for interior and", "architectural spaces."],
                                    ["JavaScript", "WebGL", "CSS3"], "tile", "#9C4A3C"),
        "footer-drive.svg": footer(),
    }
    files.update({f"wp-{s}.svg": site_card(s, t, c) for s, t, c in WP_SITES})
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
        print(f"{name}: {len(content.encode()) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
