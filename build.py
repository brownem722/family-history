"""Build the family history site into dist/. Standard library only: python build.py

content/site.toml        front page, voyages, questions
content/people/*.toml    one file per ancestor; the file name is their id
content/stories/*.toml   one file per story
content/papers/*.md      transcripts of old files, listed under [[paper]] in site.toml
"""
import html, json, math, re, shutil, sys, tomllib
from pathlib import Path
from string import Template
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent; DIST = ROOT / 'dist'
read = lambda p: tomllib.loads(p.read_text(encoding='utf-8'))
e = lambda s: html.escape(str(s), quote=True)
site = read(ROOT / 'content/site.toml')
people = {p.stem: read(p) for p in sorted((ROOT / 'content/people').glob('*.toml'))}
stories = {p.stem: read(p) for p in sorted((ROOT / 'content/stories').glob('*.toml'))}
milne = json.loads((ROOT / 'static/maps/milne-bay.json').read_text(encoding='utf-8'))
world = json.loads((ROOT / 'static/maps/world.json').read_text(encoding='utf-8'))

# ---------- checks: stop the build rather than publish a mistake ----------
bad = []
for i, p in people.items():
    if note := p.get('evidence'):
        if not all(note.get(k) for k in ('question', 'answer', 'sources')) or any(
                not title or not url.startswith('https://') for title, url in note['sources']):
            bad.append(f'{i}: incomplete evidence note or source link')
    if pic := p.get('picture'):
        if not all(pic.get(k) for k in ('image', 'alt', 'caption', 'credit')) or not (ROOT / 'static/img' / pic['image']).is_file():
            bad.append(f'{i}: incomplete picture, or no file {pic.get("image")}')
        if pic.get('source') and not pic['source'].startswith('https://'): bad.append(f'{i}: picture source is not a web address')
    year = int((re.findall(r'\d{4}', p['born']) or [9999])[0])
    if not (p['died'] or p.get('death') or (p.get('past') and (year < 1910 or not p['born']))):
        bad.append(f'{i}: no death recorded, so may be living. Do not publish.')
    if p['branch'] not in site['branches']: bad.append(f'{i}: unknown branch')
    if p['standing'] not in ('recorded', 'strong', 'lead'): bad.append(f'{i}: unknown standing')
    for k in ('father', 'mother'):
        if p.get(k) and p[k] not in people: bad.append(f'{i}: no file for {k} {p[k]}')
    if p.get('story') and p['story'] not in stories: bad.append(f'{i}: no story {p["story"]}')
bad += [f'voyage {v["family"]}: no who, the full names' for v in site['voyage'] if not v.get('who')]
bad += [f'voyage {v["family"]}: no person {v["person"]}' for v in site['voyage'] if v['person'] not in people]
for v in site['voyage']:
    if 'scene' in v and not (ROOT / 'static/img' / v['scene']['image']).is_file():
        bad.append(f'Missing photograph for {v["family"]}')
entry = {s['file']: s for s in site['story'] if s.get('file')}   # each story's card, which says its side
for n, s in stories.items():
    for h in s.get('hurt', []):
        if h['kind'] not in ('shot', 'sick', 'gas', 'killed', 'wrong') or h['map'] not in ('world', 'front'): bad.append(f'{n}: unknown kind or map for {h["title"]}')
        if h['story'] not in stories or not (ROOT / 'static/img' / h['image']).is_file(): bad.append(f'{n}: no story {h["story"]} or picture {h["image"]}')
bad += [f'story {n}: no card in site.toml with a side, or both = true' for n in stories if entry.get(n, {}).get('side', 'none') not in site['side'] and not entry.get(n, {}).get('both')]
bad += [f'story {s["title"]}: no file' for s in site['story'] if s.get('file') and s['file'] not in stories]
for n, s in stories.items():
    for x in s.get('step', []) + s.get('after', []) + s.get('row', []) + s.get('strand', []):
        if x.get('image') and not (ROOT / 'static/img' / x['image']).exists(): bad.append(f'{n}: missing {x["image"]}')
papers = {p['file']: p for p in site['paper']}
anchors = {f: set(re.findall(r'^## Pages? (\d+)', (ROOT / f'content/papers/{f}.md').read_text(encoding='utf-8'), re.M)) for f in papers}
def notes_in(x):
    if isinstance(x, dict):
        if x.get('know'): yield x
        for v in x.values(): yield from notes_in(v)
    elif isinstance(x, list):
        for v in x: yield from notes_in(v)
for n, s in [*stories.items(), *people.items()]:
    for x in notes_in(s):
        if not x.get('how'): bad.append(f'{n}: “{x["know"]}” has no answer')
        if x.get('clip') and not (ROOT / 'static/img' / x['clip']).exists(): bad.append(f'{n}: missing {x["clip"]}')
        for text, f, *pg in x.get('see', []):
            if f not in papers or (pg and str(pg[0]) not in anchors[f]): bad.append(f'{n}: no transcript {f} {pg}')
if bad: sys.exit('Not built:\n  ' + '\n  '.join(bad))

# ---------- pieces ----------
import hashlib
VERSION = hashlib.md5(b''.join((ROOT / 'static' / f).read_bytes() for f in ('site.css', 'site.js'))).hexdigest()[:8]   # so browsers fetch new styles and script after a change
def mail(subject): return f'mailto:{site["email"]}?subject={quote(subject)}'
def paras(t): return ''.join(f'<p>{re.sub(r"\[\[(.+?)\|([a-z0-9-]+)\]\]", link, e(x.strip()))}</p>' for x in t.strip().split('\n\n'))   # [[words|story]] links to another story
def link(m):
    if m[2] not in stories: sys.exit(f'Not built: no story called {m[2]}')
    return f'<a href="{m[2]}.html">{m[1]}</a>'
def know(x):
    """A small question the reader can open, with how we know and where to read it."""
    if not x.get('know'): return ''
    see = ''.join(f'<a href="{f}.html{f"#page-{pg[0]}" if pg else ""}">{e(text)}</a>' for text, f, *pg in x.get('see', []))
    shown = f'<figure><img src="static/img/{x["clip"]}" alt="{e(x["clip_alt"])}" loading="lazy"><figcaption>{e(x["clip_credit"])}</figcaption></figure>' if x.get('clip') else ''
    return f'<details class="know"><summary>{e(x["know"])}</summary><div>{shown}{paras(x["how"])}{f"<p class=see>{see}</p>" if see else ""}</div></details>'
def life(p):
    if p['born'] and p['died']: return f'{p["born"]} – {p["died"]}'
    if p.get('death'): return f'{p["born"]} – year not recorded'
    return f'born {p["born"]}' if p['born'] else (f'died {p["died"]}' if p['died'] else 'dates unknown')
def questions(qs):
    return ''.join(f'<li><h3>{e(q["ask"])}</h3><p>{e(q["why"])}</p><a href="{e(mail(q["ask"]))}">Tell us what you know</a></li>' for q in qs)
MODES = {'': ('index.html', 'tree.html', 'Both sides'), **{k: (f'{k}.html', f'{k}-tree.html', s['menu']) for k, s in site['side'].items()}}
def outside(t):
    """Links to other sites open in a new tab, so the reader keeps their place here."""
    return re.sub(r'<a ((?:[^>]*? )?href="https?://[^>]*)>', r'<a \1 target="_blank" rel="noopener">', t)
def page(name, tpl, title, desc, css, side=None, share=None, onward='', **kw):
    """side keeps the links on a page within that side of the family."""
    home, tree, _ = MODES[side or '']; me = site['side'][side] if side else site
    kind = 'home' if name in [m[0] for m in MODES.values()] else 'tree' if name in [m[1] for m in MODES.values()] else 'page'
    modes = ''.join(f'<a href="{m[kind == "tree"]}" data-side="{k}"{" aria-current=true" if k == (side or "") else ""}>{e(m[2])}</a>' for k, m in MODES.items())
    here = lambda k: ' aria-current="page"' if kind == k else ''
    body = Template((ROOT / 'templates' / tpl).read_text(encoding='utf-8')).substitute(kw).replace('"tree.html', f'"{tree}')
    out = Template((ROOT / 'templates/base.html').read_text(encoding='utf-8')).substitute(
        title=e(title), desc=e(desc), css=css, version=VERSION, onward=onward, body=outside(body), modes=modes, kind=kind, side=side or '', at_home=here('home'), at_tree=here('tree'), home=home, tree=tree, url=site['url'] + ('' if name == 'index.html' else name), share=site['url'] + 'static/img/' + (share or me['share']),
        mail=e(mail('Family history')), address=e(site['email']))
    (DIST / name).write_text(out, encoding='utf-8')

DIST.mkdir(exist_ok=True)   # empty it rather than replace it, so a preview server can keep running
for x in DIST.iterdir(): shutil.rmtree(x) if x.is_dir() else x.unlink()
shutil.copytree(ROOT / 'static', DIST / 'static', ignore=shutil.ignore_patterns('AGENTS.md', 'maps'))
(DIST / '.nojekyll').touch()

# ---------- front page ----------
W0, N0, SX, SY = world['origin']
def curve(P):
    """A smooth line through the points."""
    out = 'M%.1f %.1f' % P[0]
    for k in range(len(P) - 1):
        a, b, c, d = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        out += 'C%.1f %.1f %.1f %.1f %.1f %.1f' % (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6, *c)
    return out
def on_line(P, x):
    """Height of the smooth line where it last crosses x, so a ship can sit on it."""
    for k in range(len(P) - 2, -1, -1):
        a, b, c, d = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        q = [b, (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6), (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6), c]
        for i in range(41):
            t = i / 40; w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3); px, py = (sum(w[j] * q[j][z] for j in range(4)) for z in (0, 1))
            if abs(px - x) < 5: return py
    sys.exit(f'No line at {x:.0f} for a ship')
# Leave room for the southernmost ship's date and the ruled margin.
chart_w, chart_h = world['size'][0], world['size'][1] + 44
grid = ''
for lon in range(-15, 171, 15):
    x = (lon - W0) * SX
    grid += f'<path d="M{x:g} 0V{chart_h}"/>'
    if lon % 30 == 0:
        grid += f'<text x="{x:g}" y="{chart_h - 19}">{lon}°{" E" if lon else ""}</text>'
for lat in range(-45, 61, 15):
    y = (N0 - lat) * SY
    grid += f'<path d="M0 {y:.1f}H{chart_w}"/>'
    if lat % 30 == 0 and lat < 60:
        grid += f'<text x="{chart_w - 39}" y="{y - 6:.1f}">{abs(lat)}°{" N" if lat > 0 else " S" if lat else ""}</text>'
def ancestors(i): return [i] + [y for k in ('father', 'mother') if people[i].get(k) for y in ancestors(people[i][k])]
def front(side):
    me = site['side'][side] if side else site; mine = lambda x: not side or x.get('side', side) == side
    routes = fleet = buttons = album = ''
    for n, v in enumerate(v for v in site['voyage'] if not side or v['branch'] in me['branches']):
        if scene := v.get('scene'):
            photo = 'static/img/' + e(scene['image'])
            album += f'''<figure><a href="{photo}" aria-label="Enlarge photograph: {e(scene['title'])}"><img loading="lazy" src="{photo}" alt="{e(scene['alt'])}"></a>
<figcaption><h3>{e(scene['title'])}</h3><p>{e(scene['caption'])}</p>
<a href="tree.html#{v['person']}">{e(people[v['person']]['name'])}</a>
<small><a href="{e(scene['source'])}">{e(scene['credit'])}</a></small></figcaption></figure>'''
        P = [((x - W0) * SX, (N0 - y) * SY) for x, y in v['route']]; path, a, b = curve(P), P[0], P[-1]
        x = (v['at'] - W0) * SX; y = on_line(P, x)
        routes += f'<g class="voyage" data-n="{n}"><path class="hit" d="{path}"/><path class="line" pathLength="1" d="{path}"/></g>'
        if v.get('ship'):
            fleet += f'<circle class="departure" cx="{a[0]:.1f}" cy="{a[1]:.1f}" r="1.7"/>'
        fleet += f'<circle class="arrival" cx="{b[0]:.1f}" cy="{b[1]:.1f}" r="2.4"/>'
        fleet += f'<g class="vessel" data-n="{n}" transform="translate({x:.1f} {y:.1f})"><title>{e(v["who"])}</title><g><rect x="-36" y="-46" width="72" height="68"/><use href="#{v["kind"]}" x="-36" y="-43" width="72" height="45.6"/><text y="19">{v["year"]}</text></g></g>'
        shown = f'<img src="static/img/{v["image"]}" alt="{e(v["alt"])}" loading="lazy"><figcaption>{e(v["caption"])}</figcaption>' if v.get('image') else f'<svg class="drawn" viewBox="-14 -6 148 92" role="img" aria-label="Drawing of a sailing ship"><path class="swell" d="M-14 74Q-4 71 6 74T26 74T46 74T66 74T86 74T106 74T126 74T146 74M0 79Q8 77 16 79T32 79M60 80Q70 78 80 80T100 80"/><use href="#{v["kind"]}" width="120" height="76"/></svg><figcaption>{"A drawing. We haven’t found a picture of her." if v.get("ship") else "A drawing of the kind of ship he came on."}</figcaption>'
        buttons += f'''<li><details name="voyage" data-n="{n}"><summary><b>{v["year"]}</b> <span>{e(v["who"])}</span>{f' <i>{e(v["ship"])}</i>' if v.get("ship") else ""}</summary>
<div class="ticket"><figure>{shown}</figure><div><h2>{e(v["who"])}{f', on the <i>{e(v["ship"])}</i>' if v.get("ship") else ""}</h2><p class="leg">{e(v["from"])} to {e(v["to"])}, {v["year"]}</p><p>{e(v["text"])}</p><p>{e(v["facts"])}</p><a href="tree.html#{v["person"]}">Find them in the tree</a></div></div></details></li>'''
    tales = [s for s in site['story'] if mine(s)]
    pairs = [me['roots'][i:i + 2] for i in range(0, len(me['roots']), 2)]; couples = list(pairs)   # couples to look for, oldest last
    for _ in range(2 if side else 1):
        pairs = [[people[i]['father'], people[i]['mother']] for c in pairs for i in c if people[i].get('father') and people[i].get('mother')]; couples += pairs
    couples = ''.join(f'<li><a href="tree.html#{a}">{e(people[a]["name"])}</a> and <a href="tree.html#{b}">{e(people[b]["name"])}</a></li>' for a, b in couples)
    live = ''.join(f'''<a class="lead {stories[s["file"]]["look"]}" href="{s["file"]}.html"><img src="static/img/{s["image"]}" alt="{e(s["alt"])}"><div><p class="who">{e(s["who"])}</p><h3>{e(s["title"])}</h3><p>{e(s["text"])}</p><span class="go">{e(s["go"])}</span></div></a>''' for s in tales if s.get('file'))
    soon = ''.join(f'<li><p class="who">{e(s["who"])}</p><h3>{e(s["title"])}</h3><p>{e(s["text"])}</p></li>' for s in tales if not s.get('file'))
    page(f'{side or "index"}.html', 'index.html', me['title'], me['intro'], 'front', side,
         album=f'<section class="voyage-album"><h2>Places in the family story</h2><div>{album}</div></section>' if album else '',
         w=chart_w, h=chart_h, land=world['land'], grid=grid, routes=routes, fleet=fleet, ships=(ROOT / 'templates/ships.svg').read_text(encoding='utf-8'), buttons=buttons, site=e(me['title']), intro=e(me['intro']),
         live=live, soon=f'<div class="soon"><h2>Still being written</h2><ul>{soon}</ul></div>' if soon else '', couples=couples, treehead=e(me['treehead']), treetext=e(me['treetext']),
         count=len({y for i in me['roots'] for y in ancestors(i)}), questions=questions(q for q in site['question'] if mine(q)))
for side in (None, *site['side']): front(side)

# ---------- tree ----------
def card(i, depth):
    p = people[i]; kids = [p.get('father'), p.get('mother')]
    up = ''.join(f'<li>{card(k, depth + 1)}</li>' for k in kids if k)
    btn = f'<button class="open" aria-expanded="{"true" if depth < 2 else "false"}" aria-label="Show the parents of {e(p["name"])}"></button>' if up else ''
    return f'<div class="node"><a class="person {p["branch"]} {p["standing"]}" id="{i}" href="#{i}"><b>{e(p["name"])}</b><span>{e(life(p))}</span></a>{btn}</div>' + (f'<ul{"" if depth < 2 else " hidden"}>{up}</ul>' if up else '')
for side in (None, *site['side']):
    me = site['side'][side] if side else site; ids = {y for i in me['roots'] for y in ancestors(i)}
    if not side and set(people) - ids: sys.exit(f'Not in the tree: {set(people) - ids}')
    data = {i: {'name': p['name'], 'life': life(p), 'place': p['place'], 'branch': p['branch'], 'standing': p['standing'], 'text': p['text'],
                'parents': [[people[p[k]]['name'], p[k]] for k in ('father', 'mother') if p.get(k)],
                'children': [[q['name'], j] for j, q in people.items() if i in (q.get('father'), q.get('mother'))],
                'story': [stories[p['story']]['title'], p['story'] + '.html'] if p.get('story') else None,
                'picture': p.get('picture'), 'evidence': p.get('evidence'), 'mail': mail(f'About {p["name"]}')} for i, p in people.items() if i in ids}
    page(f'{side}-tree.html' if side else 'tree.html', 'tree.html', 'The family tree · ' + me['title'], f'{len(ids)} ancestors, {me["treehead"]}.', 'pedigree', side,
         tree=''.join(f'<li>{card(i, 0)}</li>' for i in me['roots']), data=json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))

# ---------- military symbols ----------
# u is how many map units one screen pixel covers when the card is showing, so broad arrows and trenches come out the size they should.
def smooth(P, each=14):
    """Points along the same smooth line that curve() draws."""
    out = [P[0]]
    for k in range(len(P) - 1):
        a, b, c, d = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, len(P) - 1)]
        q = [b, (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6), (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6), c]
        for i in range(1, each + 1):
            t = i / each; w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3); out.append(tuple(sum(w[j] * q[j][z] for j in range(4)) for z in (0, 1)))
    return out
def along(P, step, first=0):
    """Evenly spaced places on a line, each with its direction."""
    out, at, want = [], 0, first
    for a, b in zip(P, P[1:]):
        n = math.dist(a, b)
        while n and want <= at + n:
            t = (want - at) / n; out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (b[0] - a[0]) / n, (b[1] - a[1]) / n)); want += step
        at += n
    return out
def length(P): return sum(math.dist(a, b) for a, b in zip(P, P[1:]))
def facing(P, enemy):
    """+1 or -1: which side of the line the enemy is on."""
    a, b = min(zip(P, P[1:]), key=lambda s: math.dist(((s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2), enemy))
    return 1 if (b[0] - a[0]) * (enemy[1] - a[1]) - (b[1] - a[1]) * (enemy[0] - a[0]) > 0 else -1
# All travelling points use the same 20 by 18 silhouette, with the tip at the origin.
ARROW_POINT = 'M0 0L-20 -9L-15 0L-20 9Z'

def rider(P, side, when=''):
    """An arrowhead that travels along the line as it is drawn, and stops at the end."""
    return f'<g class="rider" style="offset-path:path(&quot;{d_of(P)}&quot;){when}"><g class="px"><path class="tip {side}" transform="translate(6 0)" d="{ARROW_POINT}"/></g></g>'
def d_of(P): return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in P)
def revealed(P, width, when, inner):
    revealed.n = getattr(revealed, 'n', 0) + 1; xs, ys = [p[0] for p in P], [p[1] for p in P]; m = width * 2
    box = f'x="{min(xs) - m:.0f}" y="{min(ys) - m:.0f}" width="{max(xs) - min(xs) + 2 * m:.0f}" height="{max(ys) - min(ys) + 2 * m:.0f}"'
    return f'<mask id="rv{revealed.n}" maskUnits="userSpaceOnUse" {box}><path class="reveal" style="stroke-width:{width:.1f}px{when}" pathLength="1" d="{d_of(P)}"/></mask><g mask="url(#rv{revealed.n})">{inner}</g>'
def push(P, u, side, when, slim=False):
    """An attack: a broad arrow, wide at the tail and swept to a big head."""
    P = smooth(P); L = length(P); s = u * min(1, L / (105 * u)) * (.62 if slim else 1); head = 27 * s; pts = [q for q in along(P, L / 48)]
    body = [q for i, q in enumerate(pts) if i * L / 48 < L - head * .86]; w = lambda i: s * (15 - 7.5 * i / max(len(body) - 1, 1))
    left = [(x - dy * w(i), y + dx * w(i)) for i, (x, y, dx, dy) in enumerate(body)]; right = [(x + dy * w(i), y - dx * w(i)) for i, (x, y, dx, dy) in enumerate(body)]
    tip = P[-1]; x, y, dx, dy = body[-1]; bx, by, tx, ty = body[0]; notch = (bx + tx * 9 * s, by + ty * 9 * s); k = 18 * s
    outline = d_of([notch, *left, (x - dy * k - dx * 5 * s, y + dx * k - dy * 5 * s), tip, (x + dy * k - dx * 5 * s, y - dx * k - dy * 5 * s), *reversed(right)]) + 'Z'
    return revealed([*P, (tip[0] + dx * 6 * s, tip[1] + dy * 6 * s)], 62 * s, when, f'<path class="push {side}" d="{outline}"/>')
def trail(P, u, side, when, doubt=False):
    """Our man, or his unit, on the move: a line of dots."""
    P = smooth(P); dots = f'<path class="trail {side}{" doubt" if doubt else ""}" d="{d_of(P)}"/>'
    # Stop at the rider. A round mask cap exposes dots half a mask-width ahead.
    return dots if doubt else revealed(P, 24 * u, when + ';stroke-linecap:butt', dots)
def teeth(P, u, side, enemy):
    """A front: a line with triangles on the side that faces the enemy."""
    P = smooth(P); f = facing(P, enemy); L = length(P); gap = max(27 * u, L / 40); n = max(1, round(L / gap)); gap = L / n
    return f'<path class="front {side}" d="{d_of(P)}"/>' + ''.join(f'<g transform="translate({x:.1f} {y:.1f}) rotate({math.degrees(math.atan2(dy, dx)) + (0 if f > 0 else 180):.0f})"><path class="px tooth {side}" d="M-6.5 0H6.5L0 11Z"/></g>' for x, y, dx, dy in along(P, gap, gap / 2)[:n])
def trench(P, u, side, enemy):
    """A trench as the Army's maps drew it, with its bays."""
    P = smooth(P); f = facing(P, enemy); out = []
    for i, (x, y, dx, dy) in enumerate(along(P, 8 * u)):
        a, b = (0, 5.5) if i % 2 else (5.5, 0); out += [(x - dy * k * u * f, y + dx * k * u * f) for k in (a, b)]
    return f'<path class="trench {side}" d="{d_of(out)}"/>'
def railway(P): return f'<path class="lightrail" d="{d_of(smooth(P))}"/><path class="lightrail ties" d="{d_of(smooth(P))}"/>'
def roadwork(P): return f'<path class="roadwork" d="{d_of(smooth(P))}"/><path class="roadwork core" d="{d_of(smooth(P))}"/>'

# ---------- stories ----------
P = milne['places']
def label(k, text, dx=0, dy=0, cls='', anchor='start'):
    x, y = P[k]; return f'<text class="{cls}" x="{x + dx}" y="{y + dy}" text-anchor="{anchor}">{text}</text>'
def from_front(front, fraction, curve):
    """Start between the teeth on the same smoothed line used by teeth()."""
    line = smooth(front)
    total = length(line)
    if not total or not 0 <= fraction <= 1:
        raise ValueError('Movement must start on a non-empty front')
    x, y, *_ = along(line, total, total * fraction)[0]
    return f'M{x:.1f} {y:.1f}{curve}'

def movement(side, path, start=0, duration=2100, style='', caption=''):
    """Milne Bay only. The ink, its pale edge and the moving point share one centreline."""
    return (f'<g class="move {side} {style}" data-start="{start}" data-duration="{duration}" data-caption="{caption}">'
            f'<path class="rim" d="{path}"/><path class="point edge" d="{ARROW_POINT}"/>'
            f'<path class="ink" d="{path}"/><path class="point" d="{ARROW_POINT}"/></g>')

def battle_marks(l, xy=lambda p: p):
    """Shared Gallipoli and Milne Bay fire symbols in plate coordinates."""
    k = l['kind']
    at = lambda x, y, inner, cls='': f'<g transform="translate({x:.1f} {y:.1f})"><g class="px {cls}">{inner}</g></g>'
    if k == 'shells':   # shell bursts, one at each point, going off in turn
        return ''.join(at(*xy(p), f'<g class="boom" style="--d:{n * .37 % 2.2:.2f}s"><path d="M0 -15L3 -6L11 -11L7 -3L16 0L7 4L10 12L2 7L-2 15L-4 6L-13 10L-7 2L-16 -2L-7 -4L-9 -12L-3 -6Z"/><circle r="4"/></g>') for n, p in enumerate(l['points']))
    if k == 'fire':   # rifle and machine-gun fire: flashes along one trench, each with a grey line to the other that fades
        a, b = (smooth([xy(p) for p in l[z]]) for z in ('from', 'to')); n = l.get('shots', 11); out = ''
        A, B = (along(z, length(z) / (n + 1), length(z) / (n + 1))[:n] for z in (a, b))
        for i, (x, y, *_) in enumerate(A):
            tx, ty, *_ = B[min(max(i + (i * 5 % 4) - 1, 0), n - 1)]; wait = f'--d:-{i * .61 % 1.7:.2f}s'
            out += f'<path class="shot" style="{wait}" d="M{x:.1f} {y:.1f}L{tx:.1f} {ty:.1f}"/>' + at(x, y, f'<path class="flash" style="{wait}" d="M0 -8L2 -2.500L7 -4L3 0L7 4L2 2.500L0 8L-2 2.500L-7 4L-3 0L-7 -4L-2 -2.500Z"/>')
        return out

def combat(marks, delay, caption='', side='enemy'):
    return (f'<g class="combat {side}" data-start="{delay}" data-caption="{caption}">'
            + battle_marks(marks) + '</g>')

# Schematic routes. The modern track bends inland between KB Mission and the creek.
# Keep the advance inland of the beach and the two flanking movements distinct.
motieau_front = [(2358,959),(2397,915)]
# Schematic crossing on the landward side of the river mouth, facing KB Mission.
gama_front = [(2330,902),(2362,882)]
strip_front = [(1975,900),(2126,955)]
gama_position = (teeth(gama_front,.48,'own',(2440,974))
                 + '<path class="leader" d="M2330 902L2303 927V948"/>'
                 + label('gama','61st Battalion',-17,57,'own','middle'))
# The patrols and the afternoon column use the same coastal track.
mission_road = 'C2420 965 2472 1025 2507 990Q2520 969 2547 964'
mission_attack = 'M2583 946Q2560 944 2541 958'
layers = {
 'ships': ''.join(f'<g transform="translate({x} {y})"><path class="px vessel" d="M-14 0H14L9 5H-10Z M-6 0V-4H5V0 M-2 -4V-8H1V-4"/></g>'
                  for x,y in [(3480,1530),(3680,1550),(3570,1640),(3760,1660)])
          + movement('enemy','M3460 1490Q3330 1250 3080 1150',200,2000,'minor','Japanese landings')
          + movement('enemy','M3410 1540Q3030 1450 2910 1100',550,2200,'minor'),
 'landing': '<path class="zone" d="M2860 1073Q3010 1140 3245 1133"/>' + label('waga','Landing area',142,-125,'enemy','middle'),
 'advance1': movement('enemy','M2881 1050C2770 1065 2820 966 2740 963S2670 908 2600 945',caption='Japanese advance')
             + movement('own','M2577 941Q2522 916 2470 968',1600,1300,'minor','Sentries fall back')
             + combat({'kind':'fire','shots':3,'from':[(2620,925),(2614,968)],'to':[(2584,937),(2576,965)]}, 1300),
 'bcoy': teeth([(2590,936),(2590,979)],.8,'own',(2680,981)) + label('creek_east','B Company',-55,-96,'own','middle'),
 'attack': movement('own','M2553 963Q2597 940 2627 949',0,1750,caption='B Company attacks')
           + movement('own','M2624 963C2590 955 2552 973 2527 983',2200,1850,'minor','Withdrawal past the mission')
           + combat({'kind':'fire','shots':5,'from':[(2637,925),(2637,972)],'to':[(2605,932),(2606,963)]}, 1100)
           + label('mission','Advance · 800 yards',34,-58,'own','middle'),
 'japline': teeth([(2637,925),(2637,972)],.62,'enemy',(2540,972)),
 'line': teeth(motieau_front,.54,'own',(2454,974))
         + '<path class="leader" d="M2354 952L2323 969V989H2354"/>'
         + label('motieau','61st Battalion',-10,41,'own','middle'),
 'forward': movement('own',from_front(motieau_front, .75, 'C2426 961 2471 1019 2507 983Q2519 970 2531 962'),600,2200,caption='Two platoons move forward')
            + movement('enemy',mission_attack,0,1200,caption='Japanese attack'),
 'earlier-attack': movement('enemy',mission_attack,style='earlier')
                   + label('mission','Earlier Japanese attack',34,-83,'enemy','end'),
 'flame': combat({'kind':'fire','shots':4,'from':[(2550,937),(2552,966)],'to':[(2520,938),(2525,966)]}, 1350)
          + combat({'kind':'shells','points':[(2536,961)]}, 2750, 'Grenades at the mission fence', 'own'),
 'mortar': combat({'kind':'shells','points':[(2350,932),(2371,912),(2363,920),(2389,941)]}, 0, 'Mortar fire near the creek'),
 'flank': movement('enemy','M2420 981C2419 1008 2406 1006 2386 995S2353 962 2345 951',0,2400,'minor','Around both flanks')
          + movement('enemy','M2444 923Q2406 869 2348 921',350,2300,'minor')
          + label('motieau','Wading along the shore',43,70,'enemy','middle') + label('motieau','Through the swamp',55,-78,'enemy','middle'),
 'withdraw': '<g class="old-front">' + teeth(motieau_front,.54,'own',(2454,974)) + '</g>'
             + movement('own',from_front(motieau_front,.75,'Q2420 947 2450 968'),0,1300,'minor','Covering patrol')
             + movement('own',from_front(motieau_front,.5,'Q2359 923 2346 892'),1500,1700,caption='Back to the Gama')
             + '<g class="deployment" data-start="3050" data-caption="The 61st holds the Gama">' + gama_position + '</g>'
             + label('motieau','Covering patrol',138,-14,'own','middle'),
 'river-line': gama_position,
 'morning': movement('own',from_front(gama_front,.5,'L2382 933'+mission_road),0,2150,'minor','Patrol to KB Mission')
            + movement('own',from_front(gama_front,.75,'Q2398 885 2401 844'),0,1400,'minor')
            + movement('own','M2267 839Q2320 838 2338 883',2500,1500,'minor','2/10th patrol arrives')
            + label('rabi','2/10th patrol',18,-44,'own','middle'),
 'relief': movement('own','M2267 839Q2320 838 2346 892L2382 933'+mission_road,0,3000,caption='2/10th towards KB Mission')
           + label('rabi','2/10th Battalion',18,-44,'own','middle'),
 'outcome': teeth(strip_front,1.35,'own',(2070,800))
           + label('strip3','No. 3 Strip',-12,126,'own','middle')
           + label('mission','KB Mission',-18,106,'place','middle')
           + movement('enemy','M2552 925C2320 709 2115 681 2058 894',0,1650,caption='31 Aug · Attack on No. 3 Strip')
           + combat({'kind':'fire','shots':6,'from':strip_front,'to':[(2000,816),(2138,860)]},1300,'The defenders hold','own')
           + movement('own','M2123 900C2230 786 2317 808 2412 921S2540 897 2702 949',2400,2300,caption='Australian counterattack')
           + movement('enemy','M2774 1130Q2890 1240 3070 1250',4800,1600,caption='6–7 Sep · Evacuation by sea')
           + '<g class="deployment enemy" data-start="4800"><g transform="translate(2774 1130)"><path class="px vessel" d="M-14 0H14L9 5H-10Z M-6 0V-4H5V0 M-2 -4V-8H1V-4"/></g>'
           + label('waga','Evacuation',41,39,'enemy','middle') + '</g>',
 'night-ground': '<ellipse class="night-area" cx="2380" cy="939" rx="32" ry="28"/>'
                + label('motieau','Night fighting',8,42,'own','middle'),
 'arrive': movement('own','M2850 1600Q2220 1480 1777 1100',0,2550,caption='The 61st arrives at Gili Gili') + label('giligili','From Townsville',655,610,'own','middle'),
 'foothills': movement('own','M3427 1104C3350 744 2552 700 2344 880',0,2900,'minor','D Company returns on foot')
              + label('mission','D Company on foot',309,-268,'own','middle')
              + label('gama','Gama River',0,105,'stream','middle'),
}
views = {'bay':[1610,640,2320,1150], 'coast':[1935,665,1440,605], 'mission':[2478,865,228,175], 'creek':[2296,853,306,215], 'gama':[2225,770,385,295], 'ahioma':[2140,540,1470,740], 'outcome':[1860,540,1320,900]}
def milne_plate():
    names = ''.join([label('giligili', 'Gili Gili', 0, -110, 'town harbour', 'middle'),
        label('ahioma', 'Ahioma', 0, -64, 'town harbour ahioma-name', 'middle'),
        label('strip3', 'No. 3 Strip', 0, -90, 'town', 'middle'),
        label('rabi', 'Rabi', 0, -60, 'place village-name', 'middle'),
        label('gama', 'Gama River', 102, -68, 'stream gama-name'),
        label('motieau', 'Motieau Creek', 56, -44, 'stream creek-name'),
        label('mission', 'KB Mission', 0, 55, 'place', 'middle')])
    dots = ''.join(f'<circle class="dot" cx="{P[k][0]}" cy="{P[k][1]}" style="--r:{r}"/>' for k, r in (('giligili', 5), ('ahioma', 5), ('mission', 3.5), ('rabi', 3.5)))
    # One map unit is ten metres. The grid is a distance guide, not wartime coordinates.
    mk = ''.join(f'<pattern id="{name}" width="{size}" height="{size}" patternUnits="userSpaceOnUse"><path d="M0 {size}V0H{size}" stroke="#586359" stroke-width="{weight}"/></pattern>' for name, size, weight in [('km', 100, 1.4), ('fifth', 20, .42)])
    mk += f'<path id="bay-shore" vector-effect="non-scaling-stroke" d="{milne["land"]}"/><path id="coast-track" fill="none" vector-effect="non-scaling-stroke" d="{milne["track"]}"/>'
    hills = plate('milne')
    return (f'<defs>{mk}</defs><rect width="6572" height="2765" fill="#c6dee1"/><use href="#bay-shore" class="shoal"/><use href="#bay-shore" class="coast-edge"/><use href="#bay-shore" class="shoreline"/>'
        f'<path class="contour" d="{hills["contour"]}"/><path class="contour five" d="{hills["contour5"]}"/>'
        '<rect width="6572" height="2765" fill="url(#km)" class="km-grid"/><rect width="6572" height="2765" fill="url(#fifth)" class="detail-grid"/>'
        + ''.join(f'<path class="river" d="{r}"/>' for r in milne['rivers'].values()) +
        f'<path class="river" d="{milne["motieau"]}"/><use href="#coast-track" class="track-bed"/><use href="#coast-track" class="track"/><path class="strip" d="{milne["strip1"]}"/><path class="strip" d="{milne["strip3"]}"/>{dots}{names}'
        f'<text class="sea" x="2790" y="1440" text-anchor="middle">Milne Bay</text>' + ''.join(f'<g class="layer" data-layer="{k}">{v}</g>' for k, v in layers.items()))

# Plates drawn from a story file: every point is longitude, latitude
def plate(name):
    d = json.loads((ROOT / f'static/maps/{name}.json').read_text(encoding='utf-8'))
    if 'origin' in d: d['proj'] = d['origin']
    return d
def draw(l, d, u=0):   # u is only given for the war maps
    lon0, lat0, kx, ky = d['proj']; xy = lambda p: ((p[0] - lon0) * kx, (lat0 - p[1]) * ky)
    k, side = l['kind'], l.get('side', 'own')
    start, last = l.get('timing', (.5, l.get('takes', 1.1 if k == 'arrow' else 2.6))); when = f' style="--at:{start:.1f}s;--for:{last}s;--tip:{start + last - .1:.1f}s"'
    at = lambda x, y, inner, cls='': f'<g transform="translate({x:.1f} {y:.1f})"><g class="px {cls}">{inner}</g></g>'
    if u and k in ('route', 'arrow', 'line', 'front', 'track'):
        q = [xy(p) for p in (d['front'] if k == 'front' else l['points'])]; timed = f';--at:{start:.1f}s;--for:{last}s'
        if k == 'arrow': return push(q, u, side, timed)
        if k == 'route': return trail(q, u, side, timed, l.get('doubt')) + rider(smooth(q), side + (' doubt' if l.get('doubt') else ''), timed)
        if k == 'track': return (railway if l['of'] == 'rail' else roadwork)(q)
        if k == 'front': return teeth(q, u, 'own', xy((3.2, 50.13))) + at(*q[5], '<text class="own" x="-14" y="8" text-anchor="end">British front line</text>')
        return (trench if l.get('trench') else teeth)(q, u, side, xy(l['enemy']))
    if k in ('route', 'arrow'):
        q = [xy(p) for p in l['points']]; cls = f'{k} {side}' + (' doubt' if l.get('doubt') else '')
        if not l.get('traced'): q = smooth(q)   # a traced road already has its bends
        return f'<path class="{cls}"{when} pathLength="1" d="{d_of(q)}"/>' + rider(q, side + (' doubt' if l.get('doubt') else '') + (' passing' if l.get('passes') else ''), f';--at:{start:.1f}s;--for:{last}s')
    if k == 'snake':
        q = [xy(p) for p in l['points']]; c = curve(q); draw.n = getattr(draw, 'n', 0) + 1; w, h = d['size']
        body = f'<mask id="sn{draw.n}" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><path class="reveal"{when if "timing" in l else ""} pathLength="1" d="{c}"/></mask><g class="snake {side}" mask="url(#sn{draw.n})"><path d="{c}"/><path class="band" d="{c}"/></g>'
        a, b = q[-2:]
        if l.get('head'): body += f'<g transform="translate({b[0]:.1f} {b[1]:.1f}) rotate({math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])):.0f})"><g class="px snakehead"><path class="tongue" d="M15 0H24L29 -4M24 0L29 4"/><path d="M-6 -5C0 -9 8 -9 14 -4Q18 0 14 4C8 9 0 9 -6 5Z"/><circle cx="8" cy="-4" r="1.5"/><circle cx="8" cy="4" r="1.5"/></g></g>'
        return body
    if k == 'hotel':
        return at(*xy(l['at']), f'<path class="house" d="M-13 0V-15H13V0ZM-16 -15H16L10 -23H-10Z"/><text x="0" y="17" text-anchor="middle">{e(l["text"])}</text><text class="sub" x="0" y="33" text-anchor="middle">{e(l["sub"])}</text>')
    if k == 'line': return f'<path class="front {side}" d="{curve([xy(p) for p in l["points"]])}"/>'
    if k == 'front': return f'<path class="front own" d="{curve([xy(p) for p in d["front"]])}"/>' + at(*xy(d['front'][2]), '<text class="own" x="0" y="-14" text-anchor="middle">British front line</text>')
    if k == 'dugouts': return ''.join(at(x, y, '<path d="M-4.5 5V-4.5H4.5V5"/>', f'dug s{n}') for n, ps in d['dugouts'].items() for x, y in ps)
    if k == 'march': return ''.join(at(x, y, '<path d="M-6 6.5V-6H6V6.5"/>', 'dug s3') for x, y in d['march3'])
    if k == 'camp': return at(*d['camp'], '<path class="flag" d="M0 0V-20L13 -15L0 -10"/><text x="8" y="-22" text-anchor="middle">The camp</text>')
    if k == 'gas': return '<defs><radialGradient id="haze"><stop offset="0" stop-color="#d6c94e" stop-opacity=".4"/><stop offset=".45" stop-color="#c2b545" stop-opacity=".19"/><stop offset="1" stop-color="#b5a93f" stop-opacity="0"/></radialGradient></defs>' + ''.join('<circle class="gas" cx="%.0f" cy="%.0f" r="%d" style="--d:%ds"/>' % (*xy(p), 58 + n * 23 % 50, -n) for n, p in enumerate(l['points']))
    if k in ('shells', 'fire'): return battle_marks(l, xy)
    if k == 'crater': return ''.join(at(*xy(p), '<path class="crater" d="M-10 0A10 7 0 1 0 10 0A10 7 0 1 0 -10 0M-5 0A5 3 0 1 0 5 0A5 3 0 1 0 -5 0"/>') for p in l['points'])
    if k == 'ring': return at(*xy(l['at']), '<g class="ring"><circle r="13"/><circle class="wave" r="13"/></g>')   # the place this card is about
    if k == 'flag': return at(*xy(l['at']), f'<path class="flag" d="M0 0V-20L13 -15L0 -10"/><text x="{l.get("dx", 8)}" y="{l.get("dy", -22)}" text-anchor="middle">{e(l["text"])}</text>')
    if k == 'text': return at(*xy(l['at']), f'<text class="{l.get("class", "")}" x="{l.get("dx", 0)}" y="{l.get("dy", 0)}">{e(l["text"])}</text>')
    if k == 'names':
        out = ''
        for t, lon, lat, c, dx, dy in l['names']:
            anchor = 'start' if dx > 0 else 'end' if dx < 0 else 'middle'
            out += at(*xy((lon, lat)), ('<circle r="3.5"/>' if c == 'dot' else '') + f'<text class="{c}" x="{dx}" y="{dy}" text-anchor="{anchor}">{e(t)}</text>')
        return out
    sys.exit(f'Unknown layer kind {k}')
def in_turn(layers):
    """Where one leg of a journey starts at the end of the one before, draw them one after the other."""
    chains = []
    for l in layers:
        if l['kind'] not in ('route', 'arrow', 'snake') or l.get('doubt'): continue
        (a, b), P = l['points'][0], l['points']; near = .12 * sum(math.dist(p, q) for p, q in zip(P, P[1:]))
        if chains and chains[-1][-1]['id'] == l['id'] and math.dist(chains[-1][-1]['points'][-1], (a, b)) <= near: chains[-1].append(l)
        else: chains.append([l])
    for c in chains:
        if len(c) > 1:
            at = .4
            for l in c: last = l.get('takes', 1.5 if l['kind'] == 'snake' else .8); l['timing'] = (at, last); l['passes'] = 'takes' in l and l is not c[-1]; at += last
def drawn_plate(name, layers, scale=None):
    d = plate(name); out = ''; in_turn(layers); m = SHEETS.get(name, (0, 0, 0))[2]; w, h = d['size']
    if scale and 'grid' not in d and m:   # British maps were ruled in thousand-yard squares
        g = 914.4 / m * (5 if name == 'somme' else 1); d['grid'] = ''.join(f'M{i * g:.1f} 0V{h}' for i in range(1, int(w / g) + 1)) + ''.join(f'M0 {i * g:.1f}H{w}' for i in range(1, int(h / g) + 1))
    if scale and name in ('oceans', 'channel'):   # a chart: every ten degrees, or every one
        lon0, lat0, kx, ky = d['proj']; g = 10 if name == 'oceans' else 1; d['grid'] = ''.join(f'M{i * g * kx:.1f} 0V{h}' for i in range(int(w / kx / g) + 1)) + ''.join(f'M0 {(lat0 % g + i * g) * ky:.1f}H{w}' for i in range(int(h / ky / g) + 1))
    for k in ('land', 'wood', 'village', 'contour', 'contour5', 'water', 'grid', 'grid6', 'road', 'rail'):
        if k == 'village' and scale and d.get('wood'):   # little trees over the woods
            g = 17 * min(scale.values(), default=1); out += f'<defs><pattern id="trees-{name}" width="{g:.1f}" height="{g:.1f}" patternUnits="userSpaceOnUse"><path class="tree" transform="scale({g / 17:.3f})" d="M4 7V4M1.800 4.500A2.200 2.200 0 1 1 6.200 4.500M12.500 15.500V12.500M10.300 13A2.200 2.200 0 1 1 14.700 13"/></pattern></defs><path style="fill:url(#trees-{name})" d="{d["wood"]}"/>'
        if d.get(k): out += f'<path class="{"contour five" if k == "contour5" else k}" d="{d[k]}"/>'
    at = lambda t, x, y, c: f'<g transform="translate({x} {y})"><text class="px {c}" text-anchor="middle" y="9">{t}</text></g>'
    out += ''.join(at(*v, 'letter') for v in d.get('letters', [])) + ''.join(at(*v, 'number') for v in d.get('numbers', []))
    ids = sorted(dict.fromkeys(l['id'] for l in layers), key=lambda i: i == 'base')   # place names go on top
    return out + ''.join(f'<g class="layer{" always" if i == "base" else ""}" data-layer="{i}">' + ''.join(draw(l, d, scale.get(i, 1) if scale else 0) for l in layers if l['id'] == i) + '</g>' for i in ids)

# The sheet round a war map: title, where it is, and metres to the map unit
SHEETS = {'anzac': ('Anzac', 'Gallipoli peninsula', 5), 'trescault': ('Trescault', 'France. Sheet 57c', 10), 'hebuterne': ('Hébuterne', 'France. Sheet 57d', 10),
          'hamel': ('Hamel', 'France. Sheet 62d', 10), 'ypres': ('Ypres', 'Belgium. Sheet 28', 20), 'somme': ('The Somme', 'France', 50)}
KEY = [('.front.own', 'Front line', 'own', '<path class="front own" d="M1 4H31"/><path class="tooth own" d="M4 4H14L9 12ZM18 4H28L23 12Z"/>'), ('.front.enemy', 'Enemy front line', 'enemy', '<path class="front enemy" d="M1 4H31"/><path class="tooth enemy" d="M4 4H14L9 12ZM18 4H28L23 12Z"/>'),
       ('.trench.own', 'Trench', 'own', '<path class="trench own" d="M1 11V5H7V11H13V5H19V11H25V5H31V11"/>'), ('.trench.enemy', 'Enemy trench', 'enemy', '<path class="trench enemy" d="M1 11V5H7V11H13V5H19V11H25V5H31V11"/>'),
       ('.push.own', 'Attack', 'own', '<path class="push own" d="M1 2L20 5V1L31 8L20 15V11L1 14L5 8Z"/>'), ('.push.enemy', 'Enemy attack', 'enemy', '<path class="push enemy" d="M1 2L20 5V1L31 8L20 15V11L1 14L5 8Z"/>'),
       ('.trail:not(.doubt)', 'Movement', 'own', '<path class="trail own" d="M4 8H30"/>'), ('.trail.doubt', 'Movement, route not known', 'own', '<path class="trail own doubt" d="M4 8H30"/>'),
       ('.boom', 'Shellfire', '', '<g class="boom" transform="translate(16 8) scale(.55)"><path d="M0 -15L3 -6L11 -11L7 -3L16 0L7 4L10 12L2 7L-2 15L-4 6L-13 10L-7 2L-16 -2L-7 -4L-9 -12L-3 -6Z"/><circle r="4"/></g>'), ('.flash', 'Rifle and machine-gun fire', '', '<path class="flash" transform="translate(7 8)" d="M0 -8L2 -2.500L7 -4L3 0L7 4L2 2.500L0 8L-2 2.500L-7 4L-3 0L-7 -4L-2 -2.500Z"/><path class="key-shot" d="M14 8H31"/>'),
       ('.gas', 'Gas', '', '<circle cx="16" cy="8" r="7.500" fill="#c2b545" opacity=".6"/>'), ('.crater', 'Mine crater', '', '<path class="crater" d="M6 8A10 6 0 1 0 26 8A10 6 0 1 0 6 8M11 8A5 2.500 0 1 0 21 8A5 2.500 0 1 0 11 8"/>'),
       ('.dug', 'Dugout', '', '<g class="dug"><path d="M11 13V3H21V13"/></g>'), ('.lightrail', 'Light railway', '', '<path class="lightrail" d="M1 8H31"/><path class="lightrail ties" d="M1 8H31"/>'), ('.roadwork', 'Road kept open', '', '<path class="roadwork" d="M1 8H31"/><path class="roadwork core" d="M1 8H31"/>')]
def sheet():
    key = ''.join(f'<li data-for="{e(sel)}" hidden><svg viewBox="0 0 32 16" class="plate-key">{svg}</svg>{text}</li>' for sel, text, _, svg in KEY)
    return ('<div class="mapsheet"><div class="maptitle" hidden><b></b><span></span></div><div class="compass" aria-hidden="true" hidden>N<svg width="16" height="34" viewBox="0 0 16 34"><path d="M8 1V33M8 1L2 12M8 1L14 12M3 24H13"/></svg></div>'
        f'<div class="legend"><ul>{key}</ul><b class="yards" hidden></b></div></div>')
def stage(s):
    """Every plate a story uses, and its views in plate units."""
    V, plates = {}, {}; war = s['look'].split()[0] in ('tunnel', 'war'); scale = {}
    for x in s['step'] if war else []:   # the size of a pixel on the cards that show each layer
        if x['view'] in s.get('views', {}):
            name, w, so, ea, no = s['views'][x['view']]; _, _, kx, ky = plate(name)['proj']
            for l in [*x['show'], '']: scale.setdefault(name, {}).setdefault(l, []).append(max((ea - w) * kx / 814, (no - so) * ky / 722))
    if s.get('milne'):
        V |= {k: ['milne', *v] for k, v in views.items()}; plates['milne'] = (milne['size'], milne_plate())
    for k, (name, w, so, ea, no) in s.get('views', {}).items():
        lon0, lat0, kx, ky = plate(name)['proj']; V[k] = [name, *[round(v, 1) for v in ((w - lon0) * kx, (lat0 - no) * ky, (ea - w) * kx, (no - so) * ky)]]
        plates.setdefault(name, (plate(name)['size'], drawn_plate(name, [l for l in s.get('layer', []) if l['plate'] == name], {l: math.sqrt(min(v) * max(v)) for l, v in scale.get(name, {'': [1]}).items()} if war else None)))
    first = V[s['step'][0]['view']]
    svg = ''.join(f'<svg class="plate {n}{" on" if n == first[0] else ""}" data-plate="{n}" viewBox="{" ".join(map(str, first[1:])) if n == first[0] else f"0 0 {z[0]} {z[1]}"}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">{b}</svg>' for n, (z, b) in plates.items()) + (sheet() if s['look'].startswith('tunnel') else '')
    return svg, {'views': V, 'sizes': {n: z for n, (z, _) in plates.items()}, 'open': [n for n in plates if n != 'milne' and plate(n).get('open')], 'sheets': {n: SHEETS[n] for n in plates if n in SHEETS}, 'inland': [n for n in plates if n != 'milne' and (n == 'channel' or not plate(n).get('land'))]}   # west of Ireland is open sea

# One map of who was hurt and where: pins on two maps, and a card for each
FRAMES = {'world': ('world', -12, -42, 158, 58), 'front': ('channel', 1.5, 49.6, 4.0, 51.35)}
SYMBOLS = {'shot': 'M9.5 21V11C9.5 7 10.5 4.500 12 3C13.500 4.500 14.500 7 14.500 11V21Z M8.500 17.500H15.500', 'sick': 'M12 3C15.500 8 18 11.500 18 15A6 6 0 0 1 6 15C6 11.500 8.500 8 12 3Z',
           'gas': 'M3 8C6 5 9 11 12 8S18 5 21 8M3 13C6 10 9 16 12 13S18 10 21 13M3 18C6 15 9 21 12 18S18 15 21 18', 'killed': 'M12 3V21M6.500 9H17.500', 'wrong': 'M8 8.500C8 2.500 16.500 2.500 16.500 8.500C16.500 12 12 12 12 15.500M12 19V20.500'}
def frame(k):
    name, w, so, ea, no = FRAMES[k]; d = plate(name); lon0, lat0, kx, ky = d['proj']
    return d, (w - lon0) * kx, (lat0 - no) * ky, (ea - w) * kx, (no - so) * ky
def wounds(s):
    if not s.get('hurt'): return {}
    out = {}
    symbol = lambda k: f'<svg viewBox="0 0 24 24" class="{k}" aria-hidden="true"><path d="{SYMBOLS[k]}"/></svg>'
    def spot(x):
        _, w, so, ea, no = FRAMES[x['map']]; lon, lat = x['at']
        return f'left:{(lon - w) / (ea - w) * 100:.2f}%;top:{(no - lat) / (no - so) * 100:.2f}%;--dx:{x.get("dx", 0)}px;--dy:{x.get("dy", 0)}px'
    for k in FRAMES:
        d, x, y, w, h = frame(k)
        tie = ''
        if k == 'world':   # a small box round the Western Front, tied to its enlargement in the corner
            _, fw, fs, fe, fn = FRAMES['front']; lon0, lat0, kx, ky = d['proj']
            a, b, c, e2 = (fw - lon0) * kx, (lat0 - fn) * ky, (fe - lon0) * kx, (lat0 - fs) * ky
            top = y + h - w * .33 * frame('front')[4] / frame('front')[3]
            tie = f'<path class="tie" d="M{a:.1f} {b:.1f}H{c:.1f}V{e2:.1f}H{a:.1f}ZM{a:.1f} {e2:.1f}L{x:.1f} {top:.1f}M{c:.1f} {e2:.1f}L{x + w * .33:.1f} {top:.1f}"/>'
        out['map_' + k] = (f'<svg viewBox="{x:.1f} {y:.1f} {w:.1f} {h:.1f}" aria-hidden="true"><path class="land" d="{d["land"]}"/>{tie}</svg>'
            + ''.join(f'<span class="spot {m.get("side", "right")}" style="{spot(m)}">{e(m["text"])}</span>' for m in s['mapname'] if m['map'] == k)
            + ''.join(f'<a class="pin{" unsure" if m.get("unsure") else ""}" href="#hurt-{i}" style="{spot(m)}" aria-label="{e(m["who"])}, {e(m["place"])}, {e(m["date"])}: {e(m["title"])}">{symbol(m["kind"])}</a>' for i, m in enumerate(s['hurt'], 1) if m['map'] == k))
    out['cards'] = ''.join(f'''<li><details name="hurt" id="hurt-{i}"{" open" if i == 1 else ""}><summary>{symbol(m["kind"])}<span><b>{e(m["who"])}</b> {e(m["title"])}<small>{e(m["place"])}, {e(m["date"])}</small></span></summary>
<div><figure><img src="static/img/{m["image"]}" alt="{e(m["alt"])}" loading="lazy"><figcaption>{e(m["credit"])}</figcaption></figure>{paras(m["text"])}<a class="more" href="{m["story"]}.html">Read: {e(stories[m["story"]]["title"])}</a></div></details></li>''' for i, m in enumerate(s['hurt'], 1))
    return out

# ---------- the year map: who was where ----------
WINDOWS = {'old': (-14, 48.9, 14.5, 58.4), 'new': (134.5, -39.6, 159, -15.2)}   # west, south, east, north
JUMPS = [(1570, 'A wedding at Camborne'), (1774, 'The Tyne and Hjørring'), (1841, 'The first ship'), (1854, 'Three ships in a year'), (1885, 'Gold at Ravenswood'), (1915, 'Gallipoli'), (1942, 'Milne Bay'), (1965, 'The end of the map')]
def whereabouts(s):
    if s['template'] != 'everybody': return {}
    w = read(ROOT / 'content/whereabouts.toml'); places = w['place']; first, final = w['range']; folk, news = [], {}
    if odd := (set(w['stops']) | set(w['missing'])) ^ set(people): sys.exit(f'whereabouts.toml and people/ disagree about {odd}')
    listed = [(i, people[i]['name'], people[i]['branch'], f'tree.html#{i}', t) for i, t in w['stops'].items()] + [('', x['name'], 'browne', 'two-goats.html', x['stops']) for x in w['early']]
    for i, name, branch, href, stops in listed:
        put, until, was = [], 9999, ''; born = str(people[i]['born'])[-4:] if i else ''
        for t in stops:
            m = re.fullmatch(r'(\d{4}) ([a-z]+)(\??)(?:, (.+))?', t)
            if not m or m[2] not in (*places, 'end', 'last', 'gap'): sys.exit(f'whereabouts.toml: {name}: {t}')
            y, p, guess, say = int(m[1]), m[2], bool(m[3]), m[4]
            if put and y < put[-1][0]: sys.exit(f'whereabouts.toml: {name}: {y} is out of order')
            if p in ('end', 'last'): until = y
            else: put.append([y, '' if p == 'gap' else p, int(guess)])
            if i and p == 'end' and people[i]['died'][-4:] != str(y): sys.exit(f'whereabouts.toml: {name} died in {people[i]["died"]}, not {y}')
            if say == '.': pass
            elif say: news.setdefault(y, []).append([2, say])
            elif p == 'end': news.setdefault(y, []).append([1, f'{name} dies.'])
            elif p == 'last': pass
            elif len(put) == 1: news.setdefault(y, []).append([1, f'{name} is born{", at sea" if p == "sea" else " in " + places[p][1] if places[p][0] == "old" or p in ("sydney", "cairns", "ravenswood", "ballarat") else ""}.'])
            else: news.setdefault(y, []).append([2, f'{name} is now in {places[p][1]}.'])
            was = p
        folk.append({'n': name, 'b': branch, 'h': href, 's': put, 'e': until})
    news = {y: [t for _, t in sorted(v, key=lambda x: -x[0])] for y, v in news.items() if first <= y <= final}
    def at(f, y):
        now = [x for x in f['s'] if x[0] <= y]; return now[-1][1] if now and y <= f['e'] else ''
    old, away = [], []
    for y in range(first, final + 1):
        here = ['away' if p == 'france' else places[p][0] for f in folk if (p := at(f, y))]; old.append(here.count('old')); away.append(len(here) - here.count('old'))
    whereabouts.census = dict(zip(range(first, final + 1), zip(old, away)))
    if '--census' in sys.argv: print({y: v for y, v in whereabouts.census.items() if y % 10 == 0 or 1850 < y < 1890}, len(folk))
    top = max(max(old), max(away)); step = 1000 / (final - first)
    area = lambda v, up: 'M0 30' + ''.join(f'L{k * step:.1f} {30 - up * n / top * 29:.1f}H{(k + 1) * step:.1f}' for k, n in enumerate(v)) + 'V30Z'
    d = plate('oceans'); lon0, lat0, kx, ky = d['proj']; out = {}
    for k, (we, so, ea, no) in WINDOWS.items():
        x0, y0, x1, y1 = (we - lon0) * kx, (lat0 - no) * ky, (ea - lon0) * kx, (lat0 - so) * ky; keep = ''
        for piece in re.findall(r'M[^M]+', d['land']):
            q = [(float(a), float(b)) for a, b in re.findall(r'(-?[\d.]+) (-?[\d.]+)', piece)]
            if q and max(a for a, _ in q) > x0 and min(a for a, _ in q) < x1 and max(b for _, b in q) > y0 and min(b for _, b in q) < y1: keep += piece
        out['land_' + k] = keep; out['box_' + k] = f'{x0:.1f} {y0:.1f} {x1 - x0:.1f} {y1 - y0:.1f}'
        out['names_' + k] = ''.join(f'<span class="yr-spot to-{way}" data-place="{p}" style="left:{(lon - we) / (ea - we) * 100:.2f}%;top:{(no - lat) / (no - so) * 100:.2f}%"><b>{e(t)}</b></span>' for p, (m, t, lon, lat, way) in places.items() if m == k)
    tray = ''.join(f'<div class="yr-spot to-right" data-place="{p}"><b>{e(v[1])}</b></div>' for p, v in places.items() if v[0] == 'away')
    data = {'first': first, 'final': final, 'folk': folk, 'news': news, 'places': {p: v[1] for p, v in places.items()}}
    return {**out, 'tray': tray, 'first': first, 'final': final, 'census': f'<path class="c-old" d="{area(old, 1)}"/><path class="c-new" d="{area(away, -1)}"/>',
            'jumps': ''.join(f'<button type="button" data-year="{y}"><b>{y}</b> {e(t)}</button>' for y, t in JUMPS), 'whereabouts': json.dumps(data, ensure_ascii=False).replace('</', '<\\/'),
            'moves': ''.join(f'<li><b>{y}</b> {e(" ".join(news[y]))}</li>' for y in sorted(news))}

for n, s in stories.items():
    svg, V = stage(s) if s.get('step') else ('', {}); known = set(layers) if s.get('milne') else set(); known |= {l['id'] for l in s.get('layer', [])}
    steps = ''
    for x in s.get('step', []):
        for l in x['show']:
            if l != 'base' and l not in known: sys.exit(f'{n}: unknown map layer {l}')
        if x['view'] not in V['views']: sys.exit(f'{n}: unknown view {x["view"]}')
        img = f'<figure><a href="static/img/{x["image"]}"><img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy"></a><figcaption>{e(x["credit"])}</figcaption></figure>' if x.get('image') else ''
        if s['look'].split()[0] in ('tunnel', 'snake', 'lantern', 'serge'): top = f'<p class="date"><span>Date</span>{e(x["date"])}</p><p><span>Place</span>{e(x["place"])}</p>'
        else: top = f'<p>{e(x.get("unit", "61 Aust. Inf. Bn."))}</p><p class="date"><span>Date</span>{e(x.get("date", "1942"))}</p>' + (f'<p class="time"><span>Time</span>{e(x["time"])}</p>' if x.get('time') else '')
        stamp = ''
        if s.get('milne') and x['view'] != 'coral':
            day = x.get('date', x.get('time'))
            hour = ' · ' + x['time'] if 'date' in x and 'time' in x else ''
            stamp = f' data-stamp="{e(day + " 1942" + hour)}"'
        steps += f'''<li class="step"{stamp} data-view="{x["view"]}" data-show="{" ".join(x["show"])}"{" data-night" if x.get("night") else ""}><article class="form"><header>{top}</header>
{f'<p class="mark">{e(x["mark"])}</p>' if x.get("mark") else ""}<h2>{e(x["title"])}</h2><p>{e(x["text"])}</p>{"<p><a href=%s.html>%s</a></p>" % (x["story"], e(x["link"])) if x.get("story") else ""}{img}{f'<p class="from">{e(x["source"])}</p>' if x.get("source") else ""}{know(x)}</article></li>'''
    after = ''
    for x in s.get('after', []):
        rows_ = ''.join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td></tr>' for a, b in x.get('ledger', []))   # a short list of amounts and things, beside the text
        img = f'<img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy">' if x.get('image') else ''; cap = f'<figcaption>{e(x["caption"])}</figcaption>' if x.get('caption') else ''
        fig = f'<figure>{img}{cap if img else ""}{f"<table class=ledger><caption>{e(x["ledger_title"])}</caption><tbody>{rows_}</tbody></table>" if rows_ else ""}{"" if img else cap}</figure>' if img or rows_ else ''
        after += f'<section class="{"plain" if not fig else ""}"><div><h2>{e(x["title"])}</h2>{"<p class=tag>Family memory</p>" if x.get("kind") == "family" else ""}{paras(x["text"])}{know(x)}</div>{fig}</section>'
    src = ''.join(f'<li><a href="{e(x["url"])}">{e(x["label"])}</a></li>' if x.get('url') else f'<li>{e(x["label"])}</li>' for x in s['source'])
    rows = ''   # a story told as two lives side by side: who is one of the two, or both
    for i, x in enumerate(s.get('row', []), 1):
        fig = f'<figure><img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy"><figcaption>{e(x["credit"])}</figcaption></figure>' if x.get('image') else ''
        rows += f'<li class="{x["who"]}{" pictured" if fig else ""}" style="--n:{i}"><div><p class="when">{e(x["date"])}</p><h3>{e(x["title"])}</h3>{paras(x["text"])}{know(x)}</div>{fig}</li>'
    strands, now = '', {}   # three lives as ribbons: a man keeps his last place until a row moves him
    for x in s.get('strand', []):
        lanes = ''
        for k in ('ea', 'cecil', 'roy'):
            moved = k in x; now[k] = x.get(k, now.get(k)); lanes += f'<span class="{now[k][0]}{" on" if k in x["mark"] else ""}">{e(now[k][1]) if moved else ""}</span>'
        cols = [('ea', 'cecil', 'roy').index(k) for k in x['mark']]
        fig = f'<figure><img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy"><figcaption>{e(x["credit"])}</figcaption></figure>' if x.get('image') else ''
        strands += f'<li><div class="lanes" style="--a:{min(cols)};--b:{max(cols)}">{lanes}</div><div class="tell"><p class="when">{e(x["date"])}</p><h2>{e(x["title"])}</h2>{paras(x["text"])}{know(x)}{fig}</div></li>'
    side = entry[n].get('side'); cards = [x for x in site['story'] if x.get('file')]; k = [x['file'] for x in cards].index(n)
    other = next((x for x in cards[k + 1:] + cards[:k] if not side or x.get('side', side) == side), None)
    onward = f'<p class="onward">Next story: <a href="{other["file"]}.html">{e(other["title"])}</a></p>' if other else ''
    page(n + '.html', s['template'] + '.html', f'{s["title"]} · {(site["side"][side] if side else site)["title"]}', s['standfirst'], s['look'], side, entry[n]['image'], heading=e(s['title']), standfirst=e(s['standfirst']), map=svg,
         views=json.dumps(V), steps=steps, rows=rows, strands=strands, onward=onward, after=after, sources=src, questions=questions(s['question']), person=s['person'], **wounds(s), **whereabouts(s), **{'note_' + x['id']: know(x) for x in s.get('note', [])})

# ---------- transcripts ----------
def inline(t):
    t = e(t); t = re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)', r'<a href="\2">\1</a>', t); t = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', t)
    for a, b in ((r'\*\*(.+?)\*\*', r'<b>\1</b>'), (r'\*(\[.+?\])\*', r'<i class="ed">\1</i>'), (r'\*(.+?)\*', r'<i>\1</i>'), (r'~~(.+?)~~', r'<s>\1</s>'), (r'`(.+?)`', r'<code>\1</code>')): t = re.sub(a, b, t)
    return t
def markdown(t, scan='', shift=0):
    """Just the Markdown the transcripts use. Each '## Page 3' gets an address and a link to the scan."""
    out, items = '', ''
    for b in re.split(r'\n\s*\n', t.strip()):
        rows = b.strip().split('\n')
        if rows[0].startswith('#'):
            h = rows[0].lstrip('# '); m = re.match(r'Pages? (\d+)', h); at = f' id="page-{m[1]}"' if m else ''
            link = f' <a class="scan" href="{e(scan)}{int(m[1]) + shift}">See the scan</a>' if m and scan and int(m[1]) + shift > 0 else ''
            level = 'h3' if rows[0].startswith('###') else 'h2'
            out += f'<{level}{at}>{inline(h)}</{level}>{link}'; items += f'<li><a href="#page-{m[1]}">{inline(h)}</a></li>' if m else ''
            rows = rows[1:]
            if not rows: continue
        if rows[0].startswith('|'):
            cells = [[inline(c.strip()) for c in re.split(r'(?<!\\)\|', r.strip().strip('|'))] for r in rows if not re.fullmatch(r'[|\s:-]+', r)]
            cells = [[c.replace('\\|', '|') for c in r] for r in cells]
            out += '<div class="grid-table"><table><thead><tr>' + ''.join(f'<th>{c}</th>' for c in cells[0]) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in cells[1:]) + '</tbody></table></div>'
        elif rows[0].startswith('- '): out += '<ul>' + ''.join(f'<li>{inline(r[2:])}</li>' for r in rows) + '</ul>'
        elif rows[0].startswith('>'): out += '<blockquote>' + '<br>'.join(inline(r.lstrip('> ')) for r in rows) + '</blockquote>'
        else: out += '<p>' + '<br>'.join(map(inline, rows)) + '</p>'
    return out, items
for f, p in papers.items():
    text = (ROOT / f'content/papers/{f}.md').read_text(encoding='utf-8').split('\n', 1)[1]
    body, items = markdown(text, p.get('scan', ''), p.get('shift', 0))
    page(f + '.html', 'paper.html', f'{p["title"]} · {site["title"]}', p['text'], 'paper', heading=e(p['title']), standfirst=e(p['text']), items=items, text=body)
page('papers.html', 'papers.html', 'The old files · ' + site['title'], 'Old files about the family, typed out page by page.', 'paper',
     papers=''.join(f'<li><p class="who">{e(p["who"])}</p><h2><a href="{f}.html">{e(p["title"])}</a></h2><p>{e(p["text"])}</p></li>' for f, p in papers.items()))
if bare := [i for i, p in people.items() if not p.get('picture')]: print(f'{len(bare)} people have no picture:', ', '.join(bare))
print(f'Built {len(list(DIST.glob("*.html")))} pages, {len(people)} people, into {DIST}')
