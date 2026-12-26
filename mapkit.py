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


def from_front(front, fraction, tail):
    """Start between teeth on the same smoothed line used by teeth()."""
    line = smooth(front)
    total = length(line)
    if not total or not 0 <= fraction <= 1:
        raise ValueError('Movement must start on a non-empty front')
    x, y, *_ = along(line, total, total * fraction)[0]
    return f'M{x:.1f} {y:.1f}{tail}'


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
        if l['kind'] not in ('route', 'arrow', 'snake') or l.get('doubt') or 'points' not in l:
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
    if 'proj' in d:
        lon0, lat0, kx, ky = d['proj']
        xy = lambda p: ((p[0] - lon0) * kx, (lat0 - p[1]) * ky)
    else:
        xy = lambda p: (p[0], p[1])
    k, side = l['kind'], l.get('side', 'own')
    start, last = l.get('timing', (.15, l.get('takes', 1.1 if k == 'arrow' else 2.4)))
    when = f' style="--at:{start:.2f}s;--for:{last}s;--tip:{start + last - .1:.2f}s"'

    # Choreographed JS movement usable from any story's TOML.
    if k == 'move':
        if 'from_front' in l:
            ff = l['from_front']
            p_d = from_front([xy(p) for p in ff['points']], ff['at'], l['path'])
        elif 'path' in l:
            p_d = l['path']
        else:
            q = [xy(p) for p in l['points']]
            p_d = d_of(q) if l.get('traced') else curve(q)
        style = ' '.join(x for x in ('minor' if l.get('minor') else '', 'earlier' if l.get('earlier') else '') if x)
        return movement(side, p_d, int(l.get('start', 0)), int(l.get('duration', 2100)), style, l.get('caption', ''))

    if k == 'deployment':
        cls = f'deployment {side}'.strip() if l.get('side') else 'deployment'
        cap_attr = f' data-caption="{e(l["caption"])}"' if l.get('caption') else ''
        inner = ''.join(draw_layer(item, d, u) for item in l['items'])
        return f'<g class="{cls}" data-start="{int(l.get("start", 0))}"{cap_attr}>{inner}</g>'

    if k == 'label':
        x, y = d['places'][l['place']] if 'place' in l else xy(l['at'])
        dx, dy = l.get('dx', 0), l.get('dy', 0)
        cls = l.get('class', '')
        anchor = l.get('anchor', 'start')
        return f'<text class="{cls}" x="{x + dx:g}" y="{y + dy:g}" text-anchor="{anchor}">{e(l["text"])}</text>'

    if k == 'ellipse':
        cx, cy = xy((l['cx'], l['cy']))
        return f'<ellipse class="{l.get("class", "")}" cx="{cx:g}" cy="{cy:g}" rx="{l["rx"]:g}" ry="{l["ry"]:g}"/>'

    if (u or 'scale' in l) and k in ('route', 'arrow', 'line', 'front', 'track'):
        q = [xy(p) for p in (d['front'] if k == 'front' else l['points'])]
        timed = f';--at:{start:.2f}s;--for:{last}s'
        su = l.get('scale', u)
        if k == 'arrow':
            return push(q, su, side, timed)
        if k == 'route':
            return trail(q, su, side, timed, l.get('doubt')) + rider(smooth(q), side + (' doubt' if l.get('doubt') else ''), timed)
        if k == 'track':
            return (railway if l['of'] == 'rail' else roadwork)(q)
        if k == 'front':
            return teeth(q, su, 'own', xy((3.2, 50.13))) + at_px(*q[5], '<text class="own" x="-14" y="8" text-anchor="end">British front line</text>')
        body = (trench if l.get('trench') else teeth)(q, su, side, xy(l['enemy']))
        if l.get('leader'):
            body += f'<path class="leader" d="{l["leader"]}"/>'
        if l.get('old'):
            body = f'<g class="old-front">{body}</g>'
        return body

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
        return ''.join(
            f'<g transform="translate({x:g} {y:g})"><path class="px vessel" d="{WARSHIP_ICON}"/></g>'
            for x, y in (xy(p) for p in l['points']))
    if k == 'zone':
        d_attr = l['path'] if 'path' in l else curve([xy(p) for p in l['points']])
        cls = f'zone {l["side"]}' if l.get('side') else 'zone'
        return f'<path class="{cls}" d="{d_attr}"/>'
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
    if name == 'queensland':   # carry the land on west of the plate, so the map can slide out from behind the cards
        out = out.replace('/>', f'/><path class="land" style="stroke:none" d="M-4000 365H3V{h}H-4000Z"/>', 1)
    ids = sorted(dict.fromkeys(l['id'] for l in layers), key=lambda i: i == 'base')
    return out + ''.join(
        f'<g class="layer{" always" if i == "base" else ""}" data-layer="{i}">'
        + ''.join(draw_layer(l, d, scale.get(i, 1) if scale else 0) for l in layers if l['id'] == i)
        + '</g>' for i in ids)


def milne_base_plate(milne, layers):
    """Assemble the Milne Bay survey base plate and render declarative TOML layers on top."""
    P = milne['places']
    lbl = lambda k, text, dx=0, dy=0, cls='', anchor='start': f'<text class="{cls}" x="{P[k][0] + dx}" y="{P[k][1] + dy}" text-anchor="{anchor}">{text}</text>'
    names = ''.join([
        lbl('giligili', 'Gili Gili', 0, -110, 'town harbour', 'middle'),
        lbl('ahioma', 'Ahioma', 0, -64, 'town harbour ahioma-name', 'middle'),
        lbl('strip3', 'No. 3 Strip', 0, -90, 'town', 'middle'),
        lbl('rabi', 'Rabi', 0, -60, 'place village-name', 'middle'),
        lbl('gama', 'Gama River', 102, -68, 'stream gama-name'),
        lbl('motieau', 'Motieau Creek', 56, -44, 'stream creek-name'),
        lbl('mission', 'KB Mission', 0, 55, 'place', 'middle'),
    ])
    dots = ''.join(f'<circle class="dot" cx="{P[k][0]}" cy="{P[k][1]}" style="--r:{r}"/>'
                   for k, r in (('giligili', 5), ('ahioma', 5), ('mission', 3.5), ('rabi', 3.5)))
    mk = ''.join(f'<pattern id="{name}" width="{size}" height="{size}" patternUnits="userSpaceOnUse"><path d="M0 {size}V0H{size}" stroke="#586359" stroke-width="{weight}"/></pattern>'
                 for name, size, weight in [('km', 100, 1.4), ('fifth', 20, .42)])
    mk += f'<path id="bay-shore" vector-effect="non-scaling-stroke" d="{milne["land"]}"/><path id="coast-track" fill="none" vector-effect="non-scaling-stroke" d="{milne["track"]}"/>'
    hills = plate('milne')
    ids = list(dict.fromkeys(l['id'] for l in layers))
    rendered = ''.join(
        f'<g class="layer" data-layer="{i}">' + ''.join(draw_layer(l, milne) for l in layers if l['id'] == i) + '</g>'
        for i in ids)
    return (
        f'<defs>{mk}</defs><rect width="6572" height="2765" fill="#c6dee1"/>'
        '<use href="#bay-shore" class="shoal"/><use href="#bay-shore" class="coast-edge"/><use href="#bay-shore" class="shoreline"/>'
        f'<path class="contour" d="{hills["contour"]}"/><path class="contour five" d="{hills["contour5"]}"/>'
        '<rect width="6572" height="2765" fill="url(#km)" class="km-grid"/><rect width="6572" height="2765" fill="url(#fifth)" class="detail-grid"/>'
        + ''.join(f'<path class="river" d="{r}"/>' for r in milne['rivers'].values())
        + f'<path class="river" d="{milne["motieau"]}"/><use href="#coast-track" class="track-bed"/><use href="#coast-track" class="track"/>'
        f'<path class="strip" d="{milne["strip1"]}"/><path class="strip" d="{milne["strip3"]}"/>{dots}{names}'
        f'<text class="sea" x="2790" y="1440" text-anchor="middle">Milne Bay</text>{rendered}'
    )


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


def build_stage(s, milne=None):
    """Build all SVG plates and stage config JSON for a scrollytelling map story."""
    V, plates = {}, {}
    war = s['look'].split()[0] in ('tunnel', 'war')
    scale = {}
    for x in s['step'] if war else []:
        if x['view'] in s.get('views', {}):
            name, *coords = s['views'][x['view']]
            if name == 'milne':
                continue
            w, so, ea, no = coords
            _, _, kx, ky = plate(name)['proj']
            for l in [*x['show'], '']:
                scale.setdefault(name, {}).setdefault(l, []).append(max((ea - w) * kx / 814, (no - so) * ky / 722))
    for k, (name, *coords) in s.get('views', {}).items():
        if name == 'milne':
            V[k] = ['milne', *coords]
            if 'milne' not in plates:
                plates['milne'] = (milne['size'], milne_base_plate(milne, [l for l in s.get('layer', []) if l['plate'] == 'milne']))
        else:
            w, so, ea, no = coords
            lon0, lat0, kx, ky = plate(name)['proj']
            V[k] = [name, *[round(v, 1) for v in ((w - lon0) * kx, (lat0 - no) * ky, (ea - w) * kx, (no - so) * ky)]]
            if name not in plates:
                p_layers = [l for l in s.get('layer', []) if l['plate'] == name]
                plates[name] = (
                    plate(name)['size'],
                    drawn_plate(name, p_layers, {l: math.sqrt(min(v) * max(v)) for l, v in scale.get(name, {'': [1]}).items()} if war else None),
                )
    known = {l['id'] for l in s.get('layer', [])}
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
        'inland': [n for n in plates if n != 'milne' and (n in ('channel', 'queensland') or not plate(n).get('land'))],
    }
    return svg, cfg, known
