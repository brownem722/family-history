"""Reusable SVG cartography, military symbols, and animated movement kit.

Used by build.py to render scrollytelling map stages from pre-baked JSON plates
(static/maps/*.json) and declarative TOML layer definitions. Standard library only.
"""
import html, json, math, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
e = lambda s: html.escape(str(s), quote=True)

# All travelling arrowheads share one 20 x 18 silhouette with the tip at the origin.
ARROW_POINT = 'M0 0L-20 -9L-15 0L-20 9Z'
WARSHIP_ICON = 'M-14 0H14L9 5H-10Z M-6 0V-4H5V0 M-2 -4V-8H1V-4'

# War-map sheet metadata: title, subtitle, and metres per plate unit.
SHEETS = {
    'anzac': ('Anzac', 'Gallipoli peninsula', 5),
    'trescault': ('Trescault', 'France. Sheet 57c', 10),
    'hebuterne': ('Hébuterne', 'France. Sheet 57d', 10),
    'hamel': ('Hamel', 'France. Sheet 62d', 10),
    'ypres': ('Ypres', 'Belgium. Sheet 28', 20),
    'somme': ('The Somme', 'France', 50),
}

# Dynamic legend entries for war-map sheets; site.js shows only symbols present on the active step.
KEY = [
    ('.front.own', 'Front line', 'own', '<path class="front own" d="M1 4H31"/><path class="tooth own" d="M4 4H14L9 12ZM18 4H28L23 12Z"/>'),
    ('.front.enemy', 'Enemy front line', 'enemy', '<path class="front enemy" d="M1 4H31"/><path class="tooth enemy" d="M4 4H14L9 12ZM18 4H28L23 12Z"/>'),
    ('.trench.own', 'Trench', 'own', '<path class="trench own" d="M1 11V5H7V11H13V5H19V11H25V5H31V11"/>'),
    ('.trench.enemy', 'Enemy trench', 'enemy', '<path class="trench enemy" d="M1 11V5H7V11H13V5H19V11H25V5H31V11"/>'),
    ('.push.own', 'Attack', 'own', '<path class="push own" d="M1 2L20 5V1L31 8L20 15V11L1 14L5 8Z"/>'),
    ('.push.enemy', 'Enemy attack', 'enemy', '<path class="push enemy" d="M1 2L20 5V1L31 8L20 15V11L1 14L5 8Z"/>'),
    ('.trail:not(.doubt)', 'Movement', 'own', '<path class="trail own" d="M4 8H30"/>'),
    ('.trail.doubt', 'Movement, route not known', 'own', '<path class="trail own doubt" d="M4 8H30"/>'),
    ('.boom', 'Shellfire', '', '<g class="boom" transform="translate(16 8) scale(.55)"><path d="M0 -15L3 -6L11 -11L7 -3L16 0L7 4L10 12L2 7L-2 15L-4 6L-13 10L-7 2L-16 -2L-7 -4L-9 -12L-3 -6Z"/><circle r="4"/></g>'),
    ('.flash', 'Rifle and machine-gun fire', '', '<path class="flash" transform="translate(7 8)" d="M0 -8L2 -2.500L7 -4L3 0L7 4L2 2.500L0 8L-2 2.500L-7 4L-3 0L-7 -4L-2 -2.500Z"/><path class="key-shot" d="M14 8H31"/>'),
    ('.gas', 'Gas', '', '<circle cx="16" cy="8" r="7.500" fill="#c2b545" opacity=".6"/>'),
    ('.crater', 'Mine crater', '', '<path class="crater" d="M6 8A10 6 0 1 0 26 8A10 6 0 1 0 6 8M11 8A5 2.500 0 1 0 21 8A5 2.500 0 1 0 11 8"/>'),
    ('.dug', 'Dugout', '', '<g class="dug"><path d="M11 13V3H21V13"/></g>'),
    ('.lightrail', 'Light railway', '', '<path class="lightrail" d="M1 8H31"/><path class="lightrail ties" d="M1 8H31"/>'),
    ('.roadwork', 'Road kept open', '', '<path class="roadwork" d="M1 8H31"/><path class="roadwork core" d="M1 8H31"/>'),
]

_plate_cache = {}


def plate(name):
    """Load a map plate JSON from static/maps/<name>.json (cached)."""
    if name not in _plate_cache:
        d = json.loads((ROOT / f'static/maps/{name}.json').read_text(encoding='utf-8'))
        if 'origin' in d:
            d['proj'] = d['origin']
        _plate_cache[name] = d
    return dict(_plate_cache[name])


# ---------- Geometry & path helpers ----------

def curve(P):
    """A smooth Catmull-Rom SVG path through control points P."""
    out = 'M%.1f %.1f' % P[0]
    for k in range(len(P) - 1):
        a, b, c, d = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        out += 'C%.1f %.1f %.1f %.1f %.1f %.1f' % (
            b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6,
            c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6, *c)
    return out


def smooth(P, each=14):
    """Sampled polyline along the same smooth spline that curve() draws."""
    out = [P[0]]
    for k in range(len(P) - 1):
        a, b, c, d = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        q = [
            b,
            (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6),
            (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6),
            c,
        ]
        for i in range(1, each + 1):
            t = i / each
            w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
            out.append(tuple(sum(w[j] * q[j][z] for j in range(4)) for z in (0, 1)))
    return out


def along(P, step, first=0):
    """Evenly spaced samples (x, y, dx, dy) along polyline P."""
    out, at, want = [], 0, first
    for a, b in zip(P, P[1:]):
        n = math.dist(a, b)
        while n and want <= at + n:
            t = (want - at) / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (b[0] - a[0]) / n, (b[1] - a[1]) / n))
            want += step
        at += n
    return out


def length(P):
    return sum(math.dist(a, b) for a, b in zip(P, P[1:]))


def d_of(P):
    return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in P)


def facing(P, enemy):
    """+1 or -1: which side of polyline P faces enemy."""
    a, b = min(zip(P, P[1:]), key=lambda s: math.dist(((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2), enemy))
    return 1 if (b[0] - a[0]) * (enemy[1] - a[1]) - (b[1] - a[1]) * (enemy[0] - a[0]) > 0 else -1


def on_line(P, x):
    """Height of curve(P) where it last crosses x, so a ship can sit on its route."""
    for k in range(len(P) - 2, -1, -1):
        a, b, c, d = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        q = [
            b,
            (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6),
            (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6),
            c,
        ]
        for i in range(41):
            t = i / 40
            w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
            px, py = (sum(w[j] * q[j][z] for j in range(4)) for z in (0, 1))
            if abs(px - x) < 5:
                return py
    sys.exit(f'No line at {x:.0f} for a ship')


# ---------- Reusable cartographic & military symbols ----------

def at_px(x, y, inner, cls=''):
    """Place screen-scaled (.px) artwork at plate coordinates (x, y)."""
    return f'<g transform="translate({x:.1f} {y:.1f})"><g class="px {cls}">{inner}</g></g>'


def rider(P, side, when=''):
    """An arrowhead that travels along polyline P as it is drawn and stops at the end."""
    return f'<g class="rider" style="offset-path:path(&quot;{d_of(P)}&quot;){when}"><g class="px"><path class="tip {side}" transform="translate(6 0)" d="{ARROW_POINT}"/></g></g>'


def revealed(P, width, when, inner):
    """SVG stroke-mask reveal along polyline P."""
    revealed.n = getattr(revealed, 'n', 0) + 1
    xs, ys = [p[0] for p in P], [p[1] for p in P]
    m = width * 2
    box = f'x="{min(xs) - m:.0f}" y="{min(ys) - m:.0f}" width="{max(xs) - min(xs) + 2 * m:.0f}" height="{max(ys) - min(ys) + 2 * m:.0f}"'
    return f'<mask id="rv{revealed.n}" maskUnits="userSpaceOnUse" {box}><path class="reveal" style="stroke-width:{width:.1f}px{when}" pathLength="1" d="{d_of(P)}"/></mask><g mask="url(#rv{revealed.n})">{inner}</g>'


def push(P, u, side, when, slim=False):
    """An attack: a broad swept arrow, wide at the tail and tapered to a big head."""
    P = smooth(P)
    L = length(P)
    s = u * min(1, L / (105 * u)) * (.62 if slim else 1)
    head = 27 * s
    pts = [q for q in along(P, L / 48)]
    body = [q for i, q in enumerate(pts) if i * L / 48 < L - head * .86]
    w = lambda i: s * (15 - 7.5 * i / max(len(body) - 1, 1))
    left = [(x - dy * w(i), y + dx * w(i)) for i, (x, y, dx, dy) in enumerate(body)]
    right = [(x + dy * w(i), y - dx * w(i)) for i, (x, y, dx, dy) in enumerate(body)]
    tip = P[-1]
    x, y, dx, dy = body[-1]
    bx, by, tx, ty = body[0]
    notch = (bx + tx * 9 * s, by + ty * 9 * s)
    k = 18 * s
    outline = d_of([notch, *left, (x - dy * k - dx * 5 * s, y + dx * k - dy * 5 * s), tip,
                    (x + dy * k - dx * 5 * s, y - dx * k - dy * 5 * s), *reversed(right)]) + 'Z'
    return revealed([*P, (tip[0] + dx * 6 * s, tip[1] + dy * 6 * s)], 62 * s, when, f'<path class="push {side}" d="{outline}"/>')


def trail(P, u, side, when, doubt=False):
    """A man or unit on the move: a line of dots, stopping at the travelling arrowhead."""
    P = smooth(P)
    dots = f'<path class="trail {side}{" doubt" if doubt else ""}" d="{d_of(P)}"/>'
    return dots if doubt else revealed(P, 24 * u, when + ';stroke-linecap:butt', dots)


def teeth(P, u, side, enemy):
    """A front line with triangular teeth facing the enemy."""
    P = smooth(P)
    f = facing(P, enemy)
    L = length(P)
    gap = max(27 * u, L / 40)
    n = max(1, round(L / gap))
    gap = L / n
    return f'<path class="front {side}" d="{d_of(P)}"/>' + ''.join(
        f'<g transform="translate({x:.1f} {y:.1f}) rotate({math.degrees(math.atan2(dy, dx)) + (0 if f > 0 else 180):.0f})">'
        f'<path class="px tooth {side}" d="M-6.5 0H6.5L0 11Z"/></g>'
        for x, y, dx, dy in along(P, gap, gap / 2)[:n])


def trench(P, u, side, enemy):
    """A crenellated trench as Army trench maps drew it, with bays facing the enemy."""
    P = smooth(P)
    f = facing(P, enemy)
    out = []
    for i, (x, y, dx, dy) in enumerate(along(P, 8 * u)):
        a, b = (0, 5.5) if i % 2 else (5.5, 0)
        out += [(x - dy * k * u * f, y + dx * k * u * f) for k in (a, b)]
    return f'<path class="trench {side}" d="{d_of(out)}"/>'


def railway(P):
    d = d_of(smooth(P))
    return f'<path class="lightrail" d="{d}"/><path class="lightrail ties" d="{d}"/>'


def roadwork(P):
    d = d_of(smooth(P))
    return f'<path class="roadwork" d="{d}"/><path class="roadwork core" d="{d}"/>'


def movement(side, path, start=0, duration=2100, style='', caption=''):
    """JS-choreographed movement with rim, ink, travelling arrowhead, and timed caption."""
    cls = f'move {side} {style}'.strip()
    return (f'<g class="{cls}" data-start="{start}" data-duration="{duration}" data-caption="{e(caption)}">'
            f'<path class="rim" d="{path}"/><path class="point edge" d="{ARROW_POINT}"/>'
            f'<path class="ink" d="{path}"/><path class="point" d="{ARROW_POINT}"/></g>')


def battle_marks(l, xy=lambda p: p):
    """Shared shellburst and rifle/machine-gun fire symbols in plate coordinates."""
    k = l['kind']
    if k == 'shells':
        return ''.join(
            at_px(*xy(p), f'<g class="boom" style="--d:{n * .37 % 2.2:.2f}s">'
                          f'<path d="M0 -15L3 -6L11 -11L7 -3L16 0L7 4L10 12L2 7L-2 15L-4 6L-13 10L-7 2L-16 -2L-7 -4L-9 -12L-3 -6Z"/>'
                          f'<circle r="4"/></g>')
            for n, p in enumerate(l['points']))
    if k == 'fire':
        a, b = (smooth([xy(p) for p in l[z]]) for z in ('from', 'to'))
        n = l.get('shots', 11)
        out = ''
        A, B = (along(z, length(z) / (n + 1), length(z) / (n + 1))[:n] for z in (a, b))
        for i, (x, y, *_) in enumerate(A):
            tx, ty, *_ = B[min(max(i + (i * 5 % 4) - 1, 0), n - 1)]
            wait = f'--d:-{i * .61 % 1.7:.2f}s'
            out += (f'<path class="shot" style="{wait}" d="M{x:.1f} {y:.1f}L{tx:.1f} {ty:.1f}"/>'
                    + at_px(x, y, f'<path class="flash" style="{wait}" d="M0 -8L2 -2.500L7 -4L3 0L7 4L2 2.500L0 8L-2 2.500L-7 4L-3 0L-7 -4L-2 -2.500Z"/>'))
        return out
    return ''


def combat(marks, delay, caption='', side='enemy', xy=lambda p: p):
    """Wrap battle_marks in a timed JS-choreographed combat event."""
    return (f'<g class="combat {side}" data-start="{delay}" data-caption="{e(caption)}">'
            + battle_marks(marks, xy) + '</g>')


# ---------- Declarative TOML layer renderer ----------

def in_turn(layers):
    """Where consecutive legs in one layer meet end-to-end, sequence their timings."""
    chains = []
    for l in layers:
        if l['kind'] not in ('route', 'arrow', 'snake') or l.get('doubt'):
            continue
        (a, b), P = l['points'][0], l['points']
        near = .12 * sum(math.dist(p, q) for p, q in zip(P, P[1:]))
        if chains and chains[-1][-1]['id'] == l['id'] and math.dist(chains[-1][-1]['points'][-1], (a, b)) <= near:
            chains[-1].append(l)
        else:
            chains.append([l])
    for c in chains:
        if len(c) > 1:
            at = .15
            for l in c:
                last = l.get('takes', 1.5 if l['kind'] == 'snake' else .8)
                l['timing'] = (at, last)
                l['passes'] = 'takes' in l and l is not c[-1]
                at += last


def draw_layer(l, d, u=0):
    """Render one TOML [[layer]] entry into SVG markup on plate d."""
    lon0, lat0, kx, ky = d['proj']
    xy = lambda p: ((p[0] - lon0) * kx, (lat0 - p[1]) * ky)
    k, side = l['kind'], l.get('side', 'own')
    # Start promptly once the camera settles (.stage.anim-ready gates playback).
    start, last = l.get('timing', (.15, l.get('takes', 1.1 if k == 'arrow' else 2.4)))
    when = f' style="--at:{start:.2f}s;--for:{last}s;--tip:{start + last - .1:.2f}s"'

    # Choreographed JS movement usable from any story's TOML.
    if k == 'move':
        q = [xy(p) for p in l['points']]
        p_d = d_of(q) if l.get('traced') else curve(q)
        style = ' '.join(x for x in ('minor' if l.get('minor') else '', 'earlier' if l.get('earlier') else '') if x)
        return movement(side, p_d, int(l.get('start', 0)), int(l.get('duration', 2100)), style, l.get('caption', ''))

    if u and k in ('route', 'arrow', 'line', 'front', 'track'):
        q = [xy(p) for p in (d['front'] if k == 'front' else l['points'])]
        timed = f';--at:{start:.2f}s;--for:{last}s'
        if k == 'arrow':
            return push(q, u, side, timed)
        if k == 'route':
            return trail(q, u, side, timed, l.get('doubt')) + rider(smooth(q), side + (' doubt' if l.get('doubt') else ''), timed)
        if k == 'track':
            return (railway if l['of'] == 'rail' else roadwork)(q)
        if k == 'front':
            return teeth(q, u, 'own', xy((3.2, 50.13))) + at_px(*q[5], '<text class="own" x="-14" y="8" text-anchor="end">British front line</text>')
        return (trench if l.get('trench') else teeth)(q, u, side, xy(l['enemy']))

    if k in ('route', 'arrow'):
        q = [xy(p) for p in l['points']]
        cls = f'{k} {side}' + (' doubt' if l.get('doubt') else '')
        if not l.get('traced'):
            q = smooth(q)
        return f'<path class="{cls}"{when} pathLength="1" d="{d_of(q)}"/>' + rider(
            q, side + (' doubt' if l.get('doubt') else '') + (' passing' if l.get('passes') else ''),
            f';--at:{start:.2f}s;--for:{last}s')

    if k == 'snake':
        q = [xy(p) for p in l['points']]
        c = curve(q)
        draw_layer.n = getattr(draw_layer, 'n', 0) + 1
        w, h = d['size']
        body = (f'<mask id="sn{draw_layer.n}" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
                f'<path class="reveal"{when if "timing" in l else ""} pathLength="1" d="{c}"/></mask>'
                f'<g class="snake {side}" mask="url(#sn{draw_layer.n})"><path d="{c}"/><path class="band" d="{c}"/></g>')
        a, b = q[-2:]
        if l.get('head'):
            body += (f'<g transform="translate({b[0]:.1f} {b[1]:.1f}) rotate({math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])):.0f})">'
                     f'<g class="px snakehead"><path class="tongue" d="M15 0H24L29 -4M24 0L29 4"/>'
                     f'<path d="M-6 -5C0 -9 8 -9 14 -4Q18 0 14 4C8 9 0 9 -6 5Z"/>'
                     f'<circle cx="8" cy="-4" r="1.5"/><circle cx="8" cy="4" r="1.5"/></g></g>')
        return body

    if k == 'hotel':
        return at_px(*xy(l['at']), f'<path class="house" d="M-13 0V-15H13V0ZM-16 -15H16L10 -23H-10Z"/>'
                                   f'<text x="0" y="17" text-anchor="middle">{e(l["text"])}</text>'
                                   f'<text class="sub" x="0" y="33" text-anchor="middle">{e(l["sub"])}</text>')
    if k == 'vessel':
        return ''.join(at_px(*xy(p), f'<path class="vessel {side}" d="{WARSHIP_ICON}"/>') for p in l['points'])
    if k == 'zone':
        return f'<path class="zone {side}" d="{curve([xy(p) for p in l["points"]])}"/>'
    if k == 'line':
        return f'<path class="front {side}" d="{curve([xy(p) for p in l["points"]])}"/>'
    if k == 'front':
        return f'<path class="front own" d="{curve([xy(p) for p in d["front"]])}"/>' + at_px(*xy(d['front'][2]), '<text class="own" x="0" y="-14" text-anchor="middle">British front line</text>')
    if k == 'dugouts':
        return ''.join(at_px(x, y, '<path d="M-4.5 5V-4.5H4.5V5"/>', f'dug s{n}') for n, ps in d['dugouts'].items() for x, y in ps)
    if k == 'march':
        return ''.join(at_px(x, y, '<path d="M-6 6.5V-6H6V6.5"/>', 'dug s3') for x, y in d['march3'])
    if k == 'camp':
        return at_px(*d['camp'], '<path class="flag" d="M0 0V-20L13 -15L0 -10"/><text x="8" y="-22" text-anchor="middle">The camp</text>')
    if k == 'gas':
        return ('<defs><radialGradient id="haze"><stop offset="0" stop-color="#d6c94e" stop-opacity=".4"/>'
                '<stop offset=".45" stop-color="#c2b545" stop-opacity=".19"/>'
                '<stop offset="1" stop-color="#b5a93f" stop-opacity="0"/></radialGradient></defs>'
                + ''.join('<circle class="gas" cx="%.0f" cy="%.0f" r="%d" style="--d:%ds"/>' % (*xy(p), 58 + n * 23 % 50, -n)
                          for n, p in enumerate(l['points'])))
    if k in ('shells', 'fire'):
        if 'start' in l:
            return combat(l, int(l['start']), l.get('caption', ''), side, xy)
        return battle_marks(l, xy)
    if k == 'crater':
        return ''.join(at_px(*xy(p), '<path class="crater" d="M-10 0A10 7 0 1 0 10 0A10 7 0 1 0 -10 0M-5 0A5 3 0 1 0 5 0A5 3 0 1 0 -5 0"/>') for p in l['points'])
    if k == 'ring':
        return at_px(*xy(l['at']), '<g class="ring"><circle r="13"/><circle class="wave" r="13"/></g>')
    if k == 'flag':
        return at_px(*xy(l['at']), f'<path class="flag" d="M0 0V-20L13 -15L0 -10"/><text x="{l.get("dx", 8)}" y="{l.get("dy", -22)}" text-anchor="middle">{e(l["text"])}</text>')
    if k == 'text':
        return at_px(*xy(l['at']), f'<text class="{l.get("class", "")}" x="{l.get("dx", 0)}" y="{l.get("dy", 0)}">{e(l["text"])}</text>')
    if k == 'names':
        out = ''
        for t, lon, lat, c, dx, dy in l['names']:
            anchor = 'start' if dx > 0 else 'end' if dx < 0 else 'middle'
            out += at_px(*xy((lon, lat)), ('<circle r="3.5"/>' if c == 'dot' else '') + f'<text class="{c}" x="{dx}" y="{dy}" text-anchor="{anchor}">{e(t)}</text>')
        return out
    sys.exit(f'Unknown layer kind {k}')


def drawn_plate(name, layers, scale=None):
    """Assemble base geography, grids, woods, and story layers for one SVG plate."""
    d = plate(name)
    out = ''
    in_turn(layers)
    m = SHEETS.get(name, (0, 0, 0))[2]
    w, h = d['size']
    if scale and 'grid' not in d and m:
        g = 914.4 / m * (5 if name == 'somme' else 1)
        d['grid'] = ''.join(f'M{i * g:.1f} 0V{h}' for i in range(1, int(w / g) + 1)) + ''.join(f'M0 {i * g:.1f}H{w}' for i in range(1, int(h / g) + 1))
    if scale and name in ('oceans', 'channel'):
        lon0, lat0, kx, ky = d['proj']
        g = 10 if name == 'oceans' else 1
        d['grid'] = ''.join(f'M{i * g * kx:.1f} 0V{h}' for i in range(int(w / kx / g) + 1)) + ''.join(f'M0 {(lat0 % g + i * g) * ky:.1f}H{w}' for i in range(int(h / ky / g) + 1))
    for k in ('land', 'wood', 'village', 'contour', 'contour5', 'water', 'grid', 'grid6', 'road', 'rail'):
        if k == 'village' and scale and d.get('wood'):
            g = 17 * min(scale.values(), default=1)
            out += (f'<defs><pattern id="trees-{name}" width="{g:.1f}" height="{g:.1f}" patternUnits="userSpaceOnUse">'
                    f'<path class="tree" transform="scale({g / 17:.3f})" d="M4 7V4M1.800 4.500A2.200 2.200 0 1 1 6.200 4.500M12.500 15.500V12.500M10.300 13A2.200 2.200 0 1 1 14.700 13"/>'
                    f'</pattern></defs><path style="fill:url(#trees-{name})" d="{d["wood"]}"/>')
        if d.get(k):
            out += f'<path class="{"contour five" if k == "contour5" else k}" d="{d[k]}"/>'
    at_lbl = lambda t, x, y, c: f'<g transform="translate({x} {y})"><text class="px {c}" text-anchor="middle" y="9">{t}</text></g>'
    out += ''.join(at_lbl(*v, 'letter') for v in d.get('letters', [])) + ''.join(at_lbl(*v, 'number') for v in d.get('numbers', []))
    ids = sorted(dict.fromkeys(l['id'] for l in layers), key=lambda i: i == 'base')
    return out + ''.join(
        f'<g class="layer{" always" if i == "base" else ""}" data-layer="{i}">'
        + ''.join(draw_layer(l, d, scale.get(i, 1) if scale else 0) for l in layers if l['id'] == i)
        + '</g>' for i in ids)


def sheet_chrome():
    """Shared war-map sheet chrome: title, compass, dynamic symbol legend, and yard scale."""
    key = ''.join(f'<li data-for="{e(sel)}" hidden><svg viewBox="0 0 32 16" class="plate-key">{svg}</svg>{text}</li>' for sel, text, _, svg in KEY)
    return (
        '<div class="mapsheet">'
        '<div class="maptitle" hidden><b></b><span></span></div>'
        '<div class="compass" aria-hidden="true" hidden>N<svg width="16" height="34" viewBox="0 0 16 34"><path d="M8 1V33M8 1L2 12M8 1L14 12M3 24H13"/></svg></div>'
        f'<div class="map-dock"><div class="legend"><ul>{key}</ul><b class="yards" hidden></b></div></div>'
        '</div>'
    )


# ---------- Milne Bay tactical plate ----------

MILNE_VIEWS = {
    'bay': [1610, 640, 2320, 1150],
    'coast': [1935, 665, 1440, 605],
    'mission': [2478, 865, 228, 175],
    'creek': [2296, 853, 306, 215],
    'gama': [2225, 770, 385, 295],
    'ahioma': [2140, 540, 1470, 740],
    'outcome': [1860, 540, 1320, 900],
}


def _milne_layers(P):
    label = lambda k, text, dx=0, dy=0, cls='', anchor='start': f'<text class="{cls}" x="{P[k][0] + dx}" y="{P[k][1] + dy}" text-anchor="{anchor}">{text}</text>'

    def from_front(front, fraction, tail):
        line = smooth(front)
        total = length(line)
        if not total or not 0 <= fraction <= 1:
            raise ValueError('Movement must start on a non-empty front')
        x, y, *_ = along(line, total, total * fraction)[0]
        return f'M{x:.1f} {y:.1f}{tail}'

    motieau_front = [(2358, 959), (2397, 915)]
    gama_front = [(2330, 902), (2362, 882)]
    strip_front = [(1975, 900), (2126, 955)]
    gama_position = (teeth(gama_front, .48, 'own', (2440, 974))
                     + '<path class="leader" d="M2330 902L2303 927V948"/>'
                     + label('gama', '61st Battalion', -17, 57, 'own', 'middle'))
    mission_road = 'C2420 965 2472 1025 2507 990Q2520 969 2547 964'
    mission_attack = 'M2583 946Q2560 944 2541 958'

    return {
        'ships': ''.join(f'<g transform="translate({x} {y})"><path class="px vessel" d="{WARSHIP_ICON}"/></g>'
                         for x, y in [(3480, 1530), (3680, 1550), (3570, 1640), (3760, 1660)])
                 + movement('enemy', 'M3460 1490Q3330 1250 3080 1150', 200, 2000, 'minor', 'Japanese landings')
                 + movement('enemy', 'M3410 1540Q3030 1450 2910 1100', 550, 2200, 'minor'),
        'landing': '<path class="zone" d="M2860 1073Q3010 1140 3245 1133"/>' + label('waga', 'Landing area', 142, -125, 'enemy', 'middle'),
        'advance1': movement('enemy', 'M2881 1050C2770 1065 2820 966 2740 963S2670 908 2600 945', caption='Japanese advance')
                    + movement('own', 'M2577 941Q2522 916 2470 968', 1600, 1300, 'minor', 'Sentries fall back')
                    + combat({'kind': 'fire', 'shots': 3, 'from': [(2620, 925), (2614, 968)], 'to': [(2584, 937), (2576, 965)]}, 1300),
        'bcoy': teeth([(2590, 936), (2590, 979)], .8, 'own', (2680, 981)) + label('creek_east', 'B Company', -55, -96, 'own', 'middle'),
        'attack': movement('own', 'M2553 963Q2597 940 2627 949', 0, 1750, caption='B Company attacks')
                  + movement('own', 'M2624 963C2590 955 2552 973 2527 983', 2200, 1850, 'minor', 'Withdrawal past the mission')
                  + combat({'kind': 'fire', 'shots': 5, 'from': [(2637, 925), (2637, 972)], 'to': [(2605, 932), (2606, 963)]}, 1100)
                  + label('mission', 'Advance · 800 yards', 34, -58, 'own', 'middle'),
        'japline': teeth([(2637, 925), (2637, 972)], .62, 'enemy', (2540, 972)),
        'line': teeth(motieau_front, .54, 'own', (2454, 974))
                + '<path class="leader" d="M2354 952L2323 969V989H2354"/>'
                + label('motieau', '61st Battalion', -10, 41, 'own', 'middle'),
        'forward': movement('own', from_front(motieau_front, .75, 'C2426 961 2471 1019 2507 983Q2519 970 2531 962'), 600, 2200, caption='Two platoons move forward')
                   + movement('enemy', mission_attack, 0, 1200, caption='Japanese attack'),
        'earlier-attack': movement('enemy', mission_attack, style='earlier')
                          + label('mission', 'Earlier Japanese attack', 34, -83, 'enemy', 'end'),
        'flame': combat({'kind': 'fire', 'shots': 4, 'from': [(2550, 937), (2552, 966)], 'to': [(2520, 938), (2525, 966)]}, 1350)
                 + combat({'kind': 'shells', 'points': [(2536, 961)]}, 2750, 'Grenades at the mission fence', 'own'),
        'mortar': combat({'kind': 'shells', 'points': [(2350, 932), (2371, 912), (2363, 920), (2389, 941)]}, 0, 'Mortar fire near the creek'),
        'flank': movement('enemy', 'M2420 981C2419 1008 2406 1006 2386 995S2353 962 2345 951', 0, 2400, 'minor', 'Around both flanks')
                 + movement('enemy', 'M2444 923Q2406 869 2348 921', 350, 2300, 'minor')
                 + label('motieau', 'Wading along the shore', 43, 70, 'enemy', 'middle')
                 + label('motieau', 'Through the swamp', 55, -78, 'enemy', 'middle'),
        'withdraw': '<g class="old-front">' + teeth(motieau_front, .54, 'own', (2454, 974)) + '</g>'
                    + movement('own', from_front(motieau_front, .75, 'Q2420 947 2450 968'), 0, 1300, 'minor', 'Covering patrol')
                    + movement('own', from_front(motieau_front, .5, 'Q2359 923 2346 892'), 1500, 1700, caption='Back to the Gama')
                    + '<g class="deployment" data-start="3050" data-caption="The 61st holds the Gama">' + gama_position + '</g>'
                    + label('motieau', 'Covering patrol', 138, -14, 'own', 'middle'),
        'river-line': gama_position,
        'morning': movement('own', from_front(gama_front, .5, 'L2382 933' + mission_road), 0, 2150, 'minor', 'Patrol to KB Mission')
                   + movement('own', from_front(gama_front, .75, 'Q2398 885 2401 844'), 0, 1400, 'minor')
                   + movement('own', 'M2267 839Q2320 838 2338 883', 2500, 1500, 'minor', '2/10th patrol arrives')
                   + label('rabi', '2/10th patrol', 18, -44, 'own', 'middle'),
        'relief': movement('own', 'M2267 839Q2320 838 2346 892L2382 933' + mission_road, 0, 3000, caption='2/10th towards KB Mission')
                  + label('rabi', '2/10th Battalion', 18, -44, 'own', 'middle'),
        'outcome': teeth(strip_front, 1.35, 'own', (2070, 800))
                   + label('strip3', 'No. 3 Strip', -12, 126, 'own', 'middle')
                   + label('mission', 'KB Mission', -18, 106, 'place', 'middle')
                   + movement('enemy', 'M2552 925C2320 709 2115 681 2058 894', 0, 1650, caption='31 Aug · Attack on No. 3 Strip')
                   + combat({'kind': 'fire', 'shots': 6, 'from': strip_front, 'to': [(2000, 816), (2138, 860)]}, 1300, 'The defenders hold', 'own')
                   + movement('own', 'M2123 900C2230 786 2317 808 2412 921S2540 897 2702 949', 2400, 2300, caption='Australian counterattack')
                   + movement('enemy', 'M2774 1130Q2890 1240 3070 1250', 4800, 1600, caption='6–7 Sep · Evacuation by sea')
                   + f'<g class="deployment enemy" data-start="4800"><g transform="translate(2774 1130)"><path class="px vessel" d="{WARSHIP_ICON}"/></g>'
                   + label('waga', 'Evacuation', 41, 39, 'enemy', 'middle') + '</g>',
        'night-ground': '<ellipse class="night-area" cx="2380" cy="939" rx="32" ry="28"/>'
                        + label('motieau', 'Night fighting', 8, 42, 'own', 'middle'),
        'arrive': movement('own', 'M2850 1600Q2220 1480 1777 1100', 0, 2550, caption='The 61st arrives at Gili Gili')
                  + label('giligili', 'From Townsville', 655, 610, 'own', 'middle'),
        'foothills': movement('own', 'M3427 1104C3350 744 2552 700 2344 880', 0, 2900, 'minor', 'D Company returns on foot')
                     + label('mission', 'D Company on foot', 309, -268, 'own', 'middle')
                     + label('gama', 'Gama River', 0, 105, 'stream', 'middle'),
    }


def milne_plate(milne):
    P = milne['places']
    label = lambda k, text, dx=0, dy=0, cls='', anchor='start': f'<text class="{cls}" x="{P[k][0] + dx}" y="{P[k][1] + dy}" text-anchor="{anchor}">{text}</text>'
    names = ''.join([
        label('giligili', 'Gili Gili', 0, -110, 'town harbour', 'middle'),
        label('ahioma', 'Ahioma', 0, -64, 'town harbour ahioma-name', 'middle'),
        label('strip3', 'No. 3 Strip', 0, -90, 'town', 'middle'),
        label('rabi', 'Rabi', 0, -60, 'place village-name', 'middle'),
        label('gama', 'Gama River', 102, -68, 'stream gama-name'),
        label('motieau', 'Motieau Creek', 56, -44, 'stream creek-name'),
        label('mission', 'KB Mission', 0, 55, 'place', 'middle'),
    ])
    dots = ''.join(f'<circle class="dot" cx="{P[k][0]}" cy="{P[k][1]}" style="--r:{r}"/>'
                   for k, r in (('giligili', 5), ('ahioma', 5), ('mission', 3.5), ('rabi', 3.5)))
    mk = ''.join(f'<pattern id="{name}" width="{size}" height="{size}" patternUnits="userSpaceOnUse"><path d="M0 {size}V0H{size}" stroke="#586359" stroke-width="{weight}"/></pattern>'
                 for name, size, weight in [('km', 100, 1.4), ('fifth', 20, .42)])
    mk += f'<path id="bay-shore" vector-effect="non-scaling-stroke" d="{milne["land"]}"/><path id="coast-track" fill="none" vector-effect="non-scaling-stroke" d="{milne["track"]}"/>'
    hills = plate('milne')
    layers = _milne_layers(P)
    return (
        f'<defs>{mk}</defs><rect width="6572" height="2765" fill="#c6dee1"/>'
        '<use href="#bay-shore" class="shoal"/><use href="#bay-shore" class="coast-edge"/><use href="#bay-shore" class="shoreline"/>'
        f'<path class="contour" d="{hills["contour"]}"/><path class="contour five" d="{hills["contour5"]}"/>'
        '<rect width="6572" height="2765" fill="url(#km)" class="km-grid"/><rect width="6572" height="2765" fill="url(#fifth)" class="detail-grid"/>'
        + ''.join(f'<path class="river" d="{r}"/>' for r in milne['rivers'].values())
        + f'<path class="river" d="{milne["motieau"]}"/><use href="#coast-track" class="track-bed"/><use href="#coast-track" class="track"/>'
        f'<path class="strip" d="{milne["strip1"]}"/><path class="strip" d="{milne["strip3"]}"/>{dots}{names}'
        '<text class="sea" x="2790" y="1440" text-anchor="middle">Milne Bay</text>'
        + ''.join(f'<g class="layer" data-layer="{k}">{v}</g>' for k, v in layers.items())
    ), set(layers)


def build_stage(s, milne=None):
    """Build all SVG plates and stage config JSON for a scrollytelling map story."""
    V, plates, known = {}, {}, set()
    war = s['look'].split()[0] in ('tunnel', 'war')
    scale = {}
    for x in s['step'] if war else []:
        if x['view'] in s.get('views', {}):
            name, w, so, ea, no = s['views'][x['view']]
            _, _, kx, ky = plate(name)['proj']
            for l in [*x['show'], '']:
                scale.setdefault(name, {}).setdefault(l, []).append(max((ea - w) * kx / 814, (no - so) * ky / 722))
    if s.get('milne'):
        V |= {k: ['milne', *v] for k, v in MILNE_VIEWS.items()}
        body, milne_known = milne_plate(milne)
        plates['milne'] = (milne['size'], body)
        known |= milne_known
    for k, (name, w, so, ea, no) in s.get('views', {}).items():
        lon0, lat0, kx, ky = plate(name)['proj']
        V[k] = [name, *[round(v, 1) for v in ((w - lon0) * kx, (lat0 - no) * ky, (ea - w) * kx, (no - so) * ky)]]
        if name not in plates:
            p_layers = [l for l in s.get('layer', []) if l['plate'] == name]
            plates[name] = (
                plate(name)['size'],
                drawn_plate(name, p_layers, {l: math.sqrt(min(v) * max(v)) for l, v in scale.get(name, {'': [1]}).items()} if war else None),
            )
    known |= {l['id'] for l in s.get('layer', [])}
    first = V[s['step'][0]['view']]
    svg = ''.join(
        f'<svg class="plate {n}{" on" if n == first[0] else ""}" data-plate="{n}" '
        f'viewBox="{" ".join(map(str, first[1:])) if n == first[0] else f"0 0 {z[0]} {z[1]}"}" '
        f'preserveAspectRatio="xMidYMid slice" aria-hidden="true">{b}</svg>'
        for n, (z, b) in plates.items()
    ) + (sheet_chrome() if s['look'].startswith('tunnel') else '')
    cfg = {
        'views': V,
        'sizes': {n: z for n, (z, _) in plates.items()},
        'open': [n for n in plates if n != 'milne' and plate(n).get('open')],
        'sheets': {n: SHEETS[n] for n in plates if n in SHEETS},
        'inland': [n for n in plates if n != 'milne' and (n == 'channel' or not plate(n).get('land'))],
    }
    return svg, cfg, known
