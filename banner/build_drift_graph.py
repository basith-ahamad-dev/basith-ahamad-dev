"""A car drifts across the contribution graph and burns the squares away.

    python build_drift_graph.py OUTPUT_DIR      # writes contribution-drift.svg

Standard library only. Reads the public contribution calendar, so no token is needed.
Runs in .github/workflows/snake.yml; GITHUB_REPOSITORY_OWNER picks the user.
"""
import math
import os
import random
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "basith-ahamad-dev")

W, H = 920, 230
PITCH, CELL = 16, 12
LOOP = 14.0                     # seconds
DRIVE = 0.86                    # share of the loop spent crossing the graph
SAMPLES = 280
EMPTY = "#2E2747"
# active days get a mixed sunset palette (decorative: colour does not show how busy the day was)
MIX = ["#6D3AE0", "#6D3AE0", "#B455F0", "#B455F0", "#FF4D9D", "#FFA03C"]
BURNT = "#08060D"


def contributions(user):
    """[(column, row, level)] for the last year; row 0 = Sunday."""
    req = urllib.request.Request(f"https://github.com/users/{user}/contributions",
                                 headers={"User-Agent": "profile-graph"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    days = {}
    for tag in re.findall(r"<td\b[^>]*data-date=[^>]*>", html):
        day = date.fromisoformat(re.search(r'data-date="([^"]+)"', tag).group(1))
        days[day] = int(re.search(r'data-level="(\d)"', tag).group(1))
    if len(days) < 300:                                     # page layout changed: keep the old image
        raise SystemExit(f"only {len(days)} days parsed for {user}")
    first = min(days)
    lead = (first.weekday() + 1) % 7                        # blanks before the first day
    return [(*divmod((d - first).days + lead, 7), lv) for d, lv in sorted(days.items())]


def n(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def position(u, x0, x1, mid):
    """u in [0,1]: right to left, weaving across all seven rows"""
    x = x0 + (x1 - x0) * u
    y = mid + 40 * math.sin(2 * math.pi * 3.5 * u)
    return x, y


def drive(cols):
    """per sample: x, y, heading (degrees, continuous)"""
    mid = H / 2
    x0, x1 = W + 60, -90
    out, prev = [], None
    for i in range(SAMPLES + 1):
        u = i / SAMPLES
        x, y = position(u, x0, x1, mid)
        ax, ay = position(u - .002, x0, x1, mid)
        bx, by = position(u + .002, x0, x1, mid)
        travel = math.atan2(by - ay, bx - ax)
        # nose swings into the corner: opposite sign to the sine
        slip = math.radians(40) * math.tanh(2.2 * math.sin(2 * math.pi * 3.5 * u))
        h = math.degrees(travel + slip)
        if prev is not None:
            h = prev + (h - prev + 180) % 360 - 180
        prev = h
        out.append((x, y, h))
    return out


def rear(state, side):
    x, y, h = state
    a = math.radians(h)
    f, l = -19, side * 12
    return x + f * math.cos(a) - l * math.sin(a), y + f * math.sin(a) + l * math.cos(a)


# top-down sports car, nose towards +x, centred on the origin
CAR = ('<path d="M30 0L70 -20Q84 0 70 20Z" fill="url(#beam)" transform="translate(-3 0)"/>'
       '<ellipse cx="0" cy="3" rx="34" ry="19" fill="#000" fill-opacity=".45"/>'
       + "".join(f'<rect x="{x}" y="{y}" width="13" height="8" rx="3" fill="#0B0A10"/>'
                 for x in (-23, 11) for y in (-18, 10))
       + '<path d="M-29 -11Q-28 -15 -20 -15L-7 -14L6 -14L18 -15Q28 -13 30 -6Q32 0 30 6Q28 13 18 15L6 14L-7 14L-20 15Q-28 15 -29 11Z" fill="url(#paint)" stroke="#9FD0FF" stroke-width=".8"/>'
         '<path d="M3 -11Q12 0 3 11L-4 9V-9Z" fill="#0E1B3A"/><path d="M-12 -9V9L-19 11Q-22 0 -19 -11Z" fill="#0E1B3A"/>'
         '<rect x="-12" y="-9" width="9" height="18" rx="2" fill="#57A6FF"/>'
         '<path d="M13 -5L27 -3M13 5L27 3" stroke="#DCEEFF" stroke-width="1.6" fill="none"/>'
         '<rect x="-31" y="-15" width="5" height="30" rx="2" fill="#14213F"/>'
         '<path d="M26 -11l3 4M26 11l3 -4" stroke="#FFF7CC" stroke-width="3" stroke-linecap="round"/>'
         '<path d="M-28 -10v5M-28 5v5" stroke="#FF3344" stroke-width="3"/>')


def build(days):
    cols = max(c for c, _, _ in days) + 1
    gx = (W - (cols * PITCH - (PITCH - CELL))) / 2
    gy = (H - (7 * PITCH - (PITCH - CELL))) / 2
    states = drive(cols)
    total = sum(1 for d in days if d[2])

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-label="A car drifting across the contribution graph, {total} active days">',
         '<defs><radialGradient id="smoke"><stop offset="0" stop-color="#FFFFFF" stop-opacity=".85"/><stop offset=".6" stop-color="#C9C6D2" stop-opacity=".35"/>'
         '<stop offset="1" stop-color="#C9C6D2" stop-opacity="0"/></radialGradient>'
         '<linearGradient id="paint" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5BB2FF"/><stop offset=".5" stop-color="#2F6BE8"/><stop offset="1" stop-color="#1B3A9C"/></linearGradient>'
         '<linearGradient id="beam"><stop offset="0" stop-color="#FFF7CC" stop-opacity=".45"/><stop offset="1" stop-color="#FFF7CC" stop-opacity="0"/></linearGradient>'
         f'<clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>',
         f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="#15111F"/>']

    # squares: each burns when the car reaches it, all grow back at the end of the loop
    for col, row, level in days:
        x, y = gx + col * PITCH, gy + row * PITCH
        cx, cy = x + CELL / 2, y + CELL / 2
        hit = next((i for i, (px, py, _) in enumerate(states)
                    if math.hypot(px - cx, py - cy) < 26 or px + 8 < cx), SAMPLES)
        t = max(.001, min(hit / SAMPLES * DRIVE, .9))
        c = random.Random(col * 7 + row).choice(MIX) if level else EMPTY     # same square, same colour every run
        o.append(f'<rect x="{n(x)}" y="{n(y)}" width="{CELL}" height="{CELL}" rx="3" fill="{c}">'
                 f'<animate attributeName="fill" values="{c};{c};{BURNT};{BURNT};{c}" '
                 f'keyTimes="0;{t:.4f};{t + .012:.4f};.93;1" dur="{LOOP}s" repeatCount="indefinite"/></rect>')

    times = ";".join(f"{i / SAMPLES * DRIVE:.4f}" for i in range(SAMPLES + 1)) + ";1"

    def loop(attr, values, tag="animate", extra=""):
        return (f'<{tag} attributeName="{attr}"{extra} values="{";".join(values + values[-1:])}" '
                f'keyTimes="{times}" dur="{LOOP}s" repeatCount="indefinite"/>')

    # skid marks trailing the rear tyres
    for side in (1, -1):
        line = [rear(s, side) for s in states]
        cum = [0.0]
        for a, b in zip(line, line[1:]):
            cum.append(cum[-1] + math.dist(a, b))
        length = 190
        lens = [f"{n(min(c, length))} 99999" for c in cum]
        offs = [n(-max(0, c - length)) for c in cum]
        d = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in line)
        o.append(f'<path d="{d}" fill="none" stroke="#000" stroke-opacity=".65" stroke-width="5" stroke-linecap="round" stroke-dasharray="0 99999">'
                 + loop("stroke-dasharray", lens) + loop("stroke-dashoffset", offs) + "</path>")

    # tyre smoke: same SMIL clock as the car, so a puff can never appear before the car gets there
    for i in range(0, SAMPLES, 3):
        for side in (1, -1):
            x, y = rear(states[i], side)
            t, r = i / SAMPLES * DRIVE, 13 + (i % 4) * 2
            keys = ";".join(f"{v:.4f}" for v in (0, t, t + .008, t + .05, t + .11, 1))

            def puff(attr, values):
                return (f'<animate attributeName="{attr}" values="{";".join(map(n, values))}" '
                        f'keyTimes="{keys}" dur="{LOOP}s" repeatCount="indefinite"/>')

            fade = ";".join(("0", "0", ".85", ".35", "0", "0"))
            o.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r * .3)}" fill="url(#smoke)" opacity="0">'
                     f'<animate attributeName="opacity" values="{fade}" keyTimes="{keys}" dur="{LOOP}s" repeatCount="indefinite"/>'
                     + puff("r", [r * .3, r * .3, r * .8, r * 2, r * 2.8, r * 2.8]) + "</circle>")

    move = [f"{n(x)} {n(y)}" for x, y, _ in states]
    turn = [n(h) for _, _, h in states]
    o.append("<g>" + loop("transform", move, "animateTransform", ' type="translate"')
             + "<g>" + loop("transform", turn, "animateTransform", ' type="rotate"') + CAR + "</g></g>")
    o.append("</g></svg>")
    return "".join(o)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    svg = build(contributions(USER))
    (out / "contribution-drift.svg").write_text(svg, encoding="utf-8")
    print(f"contribution-drift.svg: {len(svg) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
