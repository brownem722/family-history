"""Build the family history site into dist/. Standard library only: python build.py

content/site.toml        front page, voyages, questions
content/people/*.toml    one file per ancestor; the file name is their id
content/relatives/*.toml brothers, sisters, cousins: shown on their parents' cards, not as branches
content/stories/*.toml   one file per story
content/papers/*.md      transcripts of old files, listed under [[paper]] in site.toml
"""
import html, json, re, shutil, sys, tomllib
from pathlib import Path
from string import Template
from urllib.parse import quote
import mapkit
from mapkit import curve, on_line, plate

ROOT = Path(__file__).resolve().parent; DIST = ROOT / 'dist'
read = lambda p: tomllib.loads(p.read_text(encoding='utf-8'))
e = lambda s: html.escape(str(s), quote=True)
site = read(ROOT / 'content/site.toml')
people = {p.stem: read(p) for p in sorted((ROOT / 'content/people').glob('*.toml'))}
relatives = {p.stem: read(p) for p in sorted((ROOT / 'content/relatives').glob('*.toml'))}
everyone = people | relatives
stories = {p.stem: read(p) for p in sorted((ROOT / 'content/stories').glob('*.toml'))}
milne = json.loads((ROOT / 'static/maps/milne-bay.json').read_text(encoding='utf-8'))
world = json.loads((ROOT / 'static/maps/world.json').read_text(encoding='utf-8'))

STOPS = {'open': 'Still looking', 'waiting': 'Waiting for a record', 'stuck': 'Stuck for now', 'closed': 'The trail ends here'}   # how a line that goes no further stands

# ---------- checks: stop the build rather than publish a mistake ----------
bad = [f'{i}: used for two different things' for i in (set(people) & set(relatives)) | (set(everyone) & set(stories))]
for i, p in relatives.items():
    parents = [p[k] for k in ('father', 'mother') if p.get(k)]
    if not parents or any(k not in everyone for k in parents): sys.exit(f'Not built: {i}: needs a father or mother with a file')
    k = parents[0]
    while k in relatives: k = relatives[k].get('father') or relatives[k]['mother']
    p['branch'] = people[k]['branch']; p.setdefault('standing', 'recorded')
for i, p in everyone.items():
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
        if p.get(k) and p[k] not in (people if i in people else everyone): bad.append(f'{i}: no file for {k} {p[k]}')
    if p.get('story') and p['story'] not in stories: bad.append(f'{i}: no story {p["story"]}')
    if i in people:   # a line that stops says why
        s = p.get('stops'); short = not (p.get('father') and p.get('mother'))
        if short and not (s and s.get('status') in STOPS and s.get('why')): bad.append(f'{i}: a parent is missing, so it needs a [stops] block with a status and a why')
        if s and not short: bad.append(f'{i}: has both parents, so take out its [stops] block')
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
for n, s in [*stories.items(), *everyone.items()]:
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
def paras(t): return ''.join(f'<p>{re.sub(r"\[\[(.+?)\|([a-z0-9-]+)\]\]", link, e(x.strip()))}</p>' for x in t.strip().split('\n\n'))   # [[words|id]] links to a story or a person
def link(m):
    if m[2] in everyone: return f'<a href="tree.html#{m[2]}">{m[1]}</a>'
    if m[2] not in stories: sys.exit(f'Not built: no story or person called {m[2]}')
    return f'<a href="{m[2]}.html">{m[1]}</a>'
def know(x):
    """A small question the reader can open, with how we know and where to read it."""
    if not x.get('know'): return ''
    see = ''.join(f'<a href="{f}.html{f"#page-{pg[0]}" if pg else ""}">{e(text)}</a>' for text, f, *pg in x.get('see', []))
    shown = f'<figure><a class="zoom" href="static/img/{x["clip"]}"><img src="static/img/{x["clip"]}" alt="{e(x["clip_alt"])}" loading="lazy"></a><figcaption>{e(x["clip_credit"])}</figcaption></figure>' if x.get('clip') else ''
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
KIN = [('Cornwall', 'cornwall'), ('Ireland', 'ireland'), ('North-east England', 'tyne'), ('Denmark', 'denmark'), ('Australia', 'australia'), ('Elsewhere', 'other')]
where = read(ROOT / 'content/whereabouts.toml')
def origin(i):
    """The part of the world where the records first find someone."""
    at = where['stops'][i][0].split(',')[0].split()[1].rstrip('?') if i in where['stops'] else ''
    if at in ('clare', 'dublin', 'limerick', 'westmeath', 'mayo', 'tyrone') or people[i]['place'] == 'Ireland': return 'ireland'
    if at in ('cornwall', 'tyne'): return at
    if at == 'hjorring': return 'denmark'
    return 'australia' if where['place'].get(at, [''])[0] == 'new' else 'other'
def kinband(me):
    """The whole tree lying on its side: one dot for each ancestor, set by year of birth, oldest at the left."""
    ids = {y for i in me['roots'] for y in ancestors(i)}; year = {}; y = {}; slot = 0
    def date(i, guess):
        known = re.findall(r'\d{4}', people[i]['born']); n = int(known[0]) if known else guess
        year[i] = min(n, year.get(i, n))
        for k in ('father', 'mother'):
            if people[i].get(k): date(people[i][k], year[i] - 30)
    def place(i):
        nonlocal slot
        up = [people[i][k] for k in ('father', 'mother') if people[i].get(k)]; new = [k for k in up if k not in y]
        for k in new:
            if k not in y: place(k)
        if new: y[i] = sum(y[k] for k in new) / len(new)
        else: y[i] = slot; slot += 1
    for i in me['roots']: date(i, 1900); place(i); slot += 9   # a gap between the four families
    first = min(year.values()) // 50 * 50; last = max(year.values()) + 4
    X = lambda n: (n - first) / (last - first) * 1000; Y = lambda n: 12 + n / max(slot - 10, 1) * 276
    twigs = dots = ''
    for c, k in KIN:
        mine = [i for i in ids if origin(i) == k]
        for i in sorted(mine):
            x, h = X(year[i]), Y(y[i])
            for j in sorted(ids):
                if i in (people[j].get('father'), people[j].get('mother')):
                    a, b = X(year[j]), Y(y[j]); m = (x + a) / 2
                    twigs += f'<path class="k-{k}" d="M{x:.1f} {h:.1f}C{m:.1f} {h:.1f} {m:.1f} {b:.1f} {a:.1f} {b:.1f}"/>'
        if mine: dots += f'<path class="k-{k}" d="' + ''.join(f'M{X(year[i]):.1f} {Y(y[i]):.1f}h0' for i in sorted(mine)) + '"/>'
    ticks = ''.join(f'<i style="left:{X(n) / 10:.2f}%">{n}</i>' for n in range(first, last - 20, 50))
    names = ''.join(f'<b style="top:{Y(y[i]) / 3:.1f}%">{e(site["branches"][people[i]["branch"]])}</b>' for i in me['roots'])
    count = {k: sum(origin(i) == k for i in ids) for _, k in KIN}
    key = ''.join(f'<li class="k-{k}"><b>{count[k]}</b> {c}</li>' for c, k in KIN if count[k])
    return f'''<section class="kinband" id="family-tree"><div class="kin-head"><h2>{len(ids)} ancestors, {e(me["treehead"])}</h2><p>{e(me["station"])}</p><a class="btn" href="tree.html">Open the family tree</a></div>
<div class="kin-draw"><a class="kin-plot" href="tree.html" aria-label="The family tree in miniature, with a dot for each of {len(ids)} ancestors. Open the family tree"><svg viewBox="0 0 1000 300" preserveAspectRatio="none" aria-hidden="true"><g class="twigs">{twigs}</g><g class="dots">{dots}</g></svg><span class="kin-years" aria-hidden="true">{ticks}</span><span class="kin-names" aria-hidden="true">{names}</span></a>
<ul class="kin-key">{key}</ul><p class="kin-note">Each dot is an ancestor, placed by year of birth, or our estimate where we don’t know it. The colour shows where we first find them.</p></div></section>'''
def front(side):
    me = site['side'][side] if side else site; mine = lambda x: not side or x.get('side', side) == side
    routes = fleet = buttons = album = ''
    album_n = 0; total_places = sum(1 for v in site['voyage'] if 'scene' in v)
    total_live = sum(1 for s in site['story'] if s.get('file'))
    for n, v in enumerate(v for v in site['voyage'] if not side or v['branch'] in me['branches']):
        if scene := v.get('scene'):
            album_n += 1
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
        fleet += f'<g class="vessel" data-n="{n}" tabindex="0" role="button" aria-label="{e(v["who"])}, {v["year"]}" transform="translate({x:.1f} {y:.1f})"><title>{e(v["who"])}</title><g><rect x="-36" y="-46" width="72" height="68"/><use href="#{v["kind"]}" x="-36" y="-43" width="72" height="45.6"/><text y="19">{v["year"]}</text></g></g>'
        shown = f'<img src="static/img/{v["image"]}" alt="{e(v["alt"])}" loading="lazy"><figcaption>{e(v["caption"])}</figcaption>' if v.get('image') else f'<svg class="drawn" viewBox="-14 -6 148 92" role="img" aria-label="Drawing of a sailing ship"><path class="swell" d="M-14 74Q-4 71 6 74T26 74T46 74T66 74T86 74T106 74T126 74T146 74M0 79Q8 77 16 79T32 79M60 80Q70 78 80 80T100 80"/><use href="#{v["kind"]}" width="120" height="76"/></svg><figcaption>{"A drawing. We haven’t found a picture of her." if v.get("ship") else "A drawing of the kind of ship he came on."}</figcaption>'
        buttons += f'''<li><details name="voyage" data-n="{n}"><summary><b>{v["year"]}</b> <span>{e(v["who"])}</span>{f' <i>{e(v["ship"])}</i>' if v.get("ship") else ""}</summary>
<div class="ticket"><figure>{shown}</figure><div><h2>{e(v["who"])}{f', on the <i>{e(v["ship"])}</i>' if v.get("ship") else ""}</h2><p class="leg">{e(v["from"])} to {e(v["to"])}, {v["year"]}</p><p>{e(v["text"])}</p><p>{e(v["facts"])}</p><a href="tree.html#{v["person"]}">Find them in the tree</a></div></div></details></li>'''
    tales = [s for s in site['story'] if mine(s)]
    pairs = [me['roots'][i:i + 2] for i in range(0, len(me['roots']), 2)]; couples = list(pairs)   # couples to look for, oldest last
    for _ in range(2 if side else 1):
        pairs = [[people[i]['father'], people[i]['mother']] for c in pairs for i in c if people[i].get('father') and people[i].get('mother')]; couples += pairs
    couples = ''.join(f'<li><a href="tree.html#{a}">{e(people[a]["name"])}</a> and <a href="tree.html#{b}">{e(people[b]["name"])}</a></li>' for a, b in couples)
    live_list = [s for s in tales if s.get('file')]
    live = ''.join(f'''<a class="lead {stories[s["file"]]["look"]}" href="{s["file"]}.html"><img src="static/img/{s["image"]}" alt="{e(s["alt"])}"><div><p class="who">{e(s["who"])}</p><h3>{e(s["title"])}</h3><p>{e(s["text"])}</p><span class="go">{e(s["go"])}</span></div></a>''' for s in live_list)
    soon = ''.join(f'<li><p class="who">{e(s["who"])}</p><h3>{e(s["title"])}</h3><p>{e(s["text"])}</p></li>' for s in tales if not s.get('file'))
    album_note = f'<p class="side-note">Showing {album_n} of {total_places} family places ({e(me["menu"])} side). <a href="index.html">Show both sides</a></p>' if side and album_n < total_places else ''
    stories_note = f'<p class="side-note">Showing the {e(me["menu"])} side ({len(live_list)} of {total_live} stories). <a href="index.html#stories">Show both sides</a></p>' if side else ''
    page(f'{side or "index"}.html', 'index.html', me['title'], me['intro'], 'front', side,
         album=f'<section class="voyage-album"><h2>Places in the family story</h2>{album_note}<div>{album}</div></section>' if album else '',
         stories_note=stories_note, kin=kinband(me),
         w=chart_w, h=chart_h, land=world['land'], grid=grid, routes=routes, fleet=fleet, ships=(ROOT / 'templates/ships.svg').read_text(encoding='utf-8'), buttons=buttons, site=e(me['title']), intro=e(me['intro']),
         live=live, soon=f'<div class="soon"><h2>Still being written</h2><ul>{soon}</ul></div>' if soon else '', couples=couples, treehead=e(me['treehead']), treetext=e(me['treetext']),
         count=len({y for i in me['roots'] for y in ancestors(i)}), questions=questions(q for q in site['question'] if mine(q)))
for side in (None, *site['side']): front(side)

# ---------- tree ----------
def when(p): return life(p) + (f' · Mrs {p["married"]}' if p.get('married') else '')
def by_age(ids): return sorted(ids, key=lambda i: int((re.findall(r'\d{4}', everyone[i]['born']) or [9999])[0]))
def children(i): return by_age(j for j, q in everyone.items() if i in (q.get('father'), q.get('mother')))
def siblings(i): return by_age({j for k in ('father', 'mother') if everyone[i].get(k) for j in children(everyone[i][k])} - {i})
def anchor(i):
    """The person on the tree whose place a relative's card opens beside."""
    return route(i)[0]
def route(i):
    """From the direct ancestor down to this person: Henry, Ivy, William."""
    return [i] if i in people else route(relatives[i].get('father') or relatives[i]['mother']) + [i]
def connection(i):
    """How a relative joins the direct line, in words."""
    if i in people: return 'Direct ancestor'
    r = route(i); n = len(r) - 1; top = [everyone[r[1]][k] for k in ('father', 'mother') if everyone[r[1]].get(k) in people]
    return f'{"Great-" * max(n - 2, 0)}{"grand" if n > 1 else ""}child of '.capitalize() + ' and '.join(people[k]['name'] for k in top) + (', a direct ancestor' if len(top) == 1 else ', direct ancestors')
def offshoots(i, first=True):
    """Boxes for the relatives who come down from this person, inside the tree."""
    kids = [j for j in children(i) if j in relatives and route(j)[-2] == i]
    if not kids: return ''
    boxes = ''.join(f'<div class="twig"><a class="person rel {everyone[j]["branch"]}" id="{j}" href="#{j}"><b>{e(everyone[j]["name"])}</b><span>{e(when(everyone[j]))}</span></a>{offshoots(j, False)}</div>' for j in kids)
    return f'<details class="offshoot"><summary>{len(kids)} other {"child" if len(kids) == 1 else "children"}</summary>{boxes}</details>' if first else boxes
drawn = set()
def card(i, depth):
    p = people[i]
    if i in drawn:   # cousins who married share ancestors: draw them once, and point to them from the second place
        return f'<div class="node"><div class="stem"><a class="person again {p["branch"]} {p["standing"]}" href="#{i}"><b>{e(p["name"])}</b><span>{e(life(p))}</span><em>Also an ancestor on another line. See them there.</em></a></div></div>'
    drawn.add(i); kids = [p.get('father'), p.get('mother')]
    n = len(siblings(i)); more = f'<em>{f"and {n} brothers and sisters" if n > 1 else "and a brother or sister"}</em>' if n else ''
    up = ''.join(f'<li>{card(k, depth + 1)}</li>' for k in kids if k)
    btn = f'<button class="open" aria-expanded="{"true" if depth < 2 else "false"}" aria-label="Show the parents of {e(p["name"])}"></button>' if up else ''
    return f'<div class="node"><div class="stem"><a class="person {p["branch"]} {p["standing"]}" id="{i}" href="#{i}"><b>{e(p["name"])}</b><span>{e(life(p))}</span>{more}{f'<em class="stop {p["stops"]["status"]}">{STOPS[p["stops"]["status"]]}</em>' if p.get('stops') else ''}</a>{offshoots(i)}</div>{btn}</div>' + (f'<ul{"" if depth < 2 else " hidden"}>{up}</ul>' if up else '')
for side in (None, *site['side']):
    me = site['side'][side] if side else site; ids = {y for i in me['roots'] for y in ancestors(i)}; drawn.clear()
    if not side and set(people) - ids: sys.exit(f'Not in the tree: {set(people) - ids}')
    data = {i: {'name': p['name'], 'life': when(p), 'place': p['place'], 'branch': p['branch'], 'standing': p['standing'], 'text': p['text'],
                'parents': [[everyone[p[k]]['name'], p[k]] for k in ('father', 'mother') if p.get(k)],
                'children': [[everyone[j]['name'], j, when(everyone[j])] for j in children(i) if anchor(j) in ids], 'siblings': [[everyone[j]['name'], j, when(everyone[j])] for j in siblings(i)], 'route': [[everyone[j]['name'], j] for j in route(i)], 'connection': connection(i),
                'story': [stories[p['story']]['title'], p['story'] + '.html'] if p.get('story') else None,
                'picture': p.get('picture'), 'evidence': p.get('evidence'), 'stops': [STOPS[p['stops']['status']], p['stops']['why']] if p.get('stops') else None, 'mail': mail(f'About {p["name"]}')} for i, p in everyone.items() if anchor(i) in ids}
    page(f'{side}-tree.html' if side else 'tree.html', 'tree.html', 'The family tree · ' + me['title'], f'{len(ids)} ancestors, {me["treehead"]}.', 'pedigree', side,
         tree=''.join(f'<li>{card(i, 0)}</li>' for i in me['roots']), data=json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))

# ---------- where the lines stop ----------
def generation(i, ids=None, n=1):
    ids = ids or site['roots']
    return n if i in ids else generation(i, {people[j][k] for j in ids for k in ('father', 'mother') if people[j].get(k)}, n + 1)
ends = sorted((i for i, p in people.items() if p.get('stops')), key=lambda i: (generation(i), people[i]['name']))
def ending(i):
    p = people[i]; gone = [k for k in ('father', 'mother') if not p.get(k)]
    return f'<li class="{p["branch"]}"><h3><a href="tree.html#{i}">{e(p["name"])}</a></h3><p class="when">{e(life(p))} · {e(p["place"])}</p><p class="gone">{"Parents" if len(gone) == 2 else gone[0].capitalize()} not known</p><div>{paras(p["stops"]["why"])}</div></li>'
groups = ''
for k, head, about in (('open', 'Still looking', 'There is more to search, and we know where.'), ('waiting', 'Waiting for a record', 'We know which record to read next. It is on order, closed until a date, costs money, or is in an archive we haven’t been able to open.'), ('stuck', 'Stuck for now', 'We’ve searched everything we can reach. Either nothing turned up, or several people fit and nothing picks one out. We don’t know of a record that would settle it.'), ('closed', 'The trail ends here', 'The record was never made, hasn’t survived, or starts too late.')):
    if mine := [i for i in ends if people[i]['stops']['status'] == k]: groups += f'<section><h2>{head} <span>{len(mine)}</span></h2><p>{about}</p><ul>{"".join(map(ending, mine))}</ul></section>'
page('line-ends.html', 'line-ends.html', 'Where the lines stop · ' + site['title'], f'{len(ends)} ancestors whose parents we can’t name yet, and why.', 'ends', count=len(ends), groups=groups)

# ---------- stories (map stages rendered via mapkit.py) ----------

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
<div><figure><a class="zoom" href="static/img/{m["image"]}"><img src="static/img/{m["image"]}" alt="{e(m["alt"])}" loading="lazy"></a><figcaption>{e(m["credit"])}</figcaption></figure>{paras(m["text"])}<a class="more" href="{m["story"]}.html">Read: {e(stories[m["story"]]["title"])}</a></div></details></li>''' for i, m in enumerate(s['hurt'], 1))
    return out

# ---------- the year map: who was where ----------
WINDOWS = {'old': (-14, 48.9, 14.5, 58.4), 'new': (134.5, -39.6, 159, -15.2)}   # west, south, east, north
JUMPS = [(1570, 'A wedding at Camborne'), (1774, 'The Tyne and Hjørring'), (1841, 'The first ship'), (1854, 'Three ships in a year'), (1885, 'Gold at Ravenswood'), (1915, 'Gallipoli'), (1942, 'Milne Bay'), (1965, 'The end of the map')]
def whereabouts(s):
    if s['template'] != 'everybody': return {}
    w = read(ROOT / 'content/whereabouts.toml'); places = w['place']; first, final = w['range']; folk, news = [], {}
    if odd := (set(w['stops']) | set(w['missing'])) ^ set(people): sys.exit(f'whereabouts.toml and people/ disagree about {odd}')
    listed = [(i, people[i]['name'], people[i]['branch'], f'tree.html#{i}', t) for i, t in w['stops'].items()]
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
    svg, V, known = mapkit.build_stage(s, milne) if s.get('step') else ('', {}, set())
    steps = ''
    for x in s.get('step', []):
        for l in x['show']:
            if l != 'base' and l not in known: sys.exit(f'{n}: unknown map layer {l}')
        if x['view'] not in V['views']: sys.exit(f'{n}: unknown view {x["view"]}')
        img = f'<figure><a href="static/img/{x["image"]}"><img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy"></a><figcaption>{e(x["credit"])}</figcaption></figure>' if x.get('image') else ''
        if s['look'].split()[0] in ('tunnel', 'snake', 'lantern', 'serge', 'dispensary'): top = f'<p class="date"><span>Date</span>{e(x["date"])}</p><p><span>Place</span>{e(x["place"])}</p>'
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
        img = f'<a class="zoom" href="static/img/{x["image"]}"><img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy"></a>' if x.get('image') else ''; cap = f'<figcaption>{e(x["caption"])}</figcaption>' if x.get('caption') else ''
        fig = f'<figure>{img}{cap if img else ""}{f"<table class=ledger><caption>{e(x["ledger_title"])}</caption><tbody>{rows_}</tbody></table>" if rows_ else ""}{"" if img else cap}</figure>' if img or rows_ else ''
        after += f'<section class="{"plain" if not fig else ""}"><div><h2>{e(x["title"])}</h2>{"<p class=tag>Family memory</p>" if x.get("kind") == "family" else ""}{paras(x["text"])}{know(x)}</div>{fig}</section>'
    src = ''.join(f'<li><a href="{e(x["url"])}">{e(x["label"])}</a></li>' if x.get('url') else f'<li>{e(x["label"])}</li>' for x in s['source'])
    rows = ''   # a story told as two lives side by side: who is one of the two, or both
    for i, x in enumerate(s.get('row', []), 1):
        fig = f'<figure><a class="zoom" href="static/img/{x["image"]}"><img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy"></a><figcaption>{e(x["credit"])}</figcaption></figure>' if x.get('image') else ''
        rows += f'<li class="{x["who"]}{" pictured" if fig else ""}" style="--n:{i}"><div><p class="when">{e(x["date"])}</p><h3>{e(x["title"])}</h3>{paras(x["text"])}{know(x)}</div>{fig}</li>'
    strands, now = '', {}   # three lives as ribbons: a man keeps his last place until a row moves him
    for x in s.get('strand', []):
        lanes = ''
        for k in ('ea', 'cecil', 'roy'):
            moved = k in x; now[k] = x.get(k, now.get(k)); lanes += f'<span class="{now[k][0]}{" on" if k in x["mark"] else ""}">{e(now[k][1]) if moved else ""}</span>'
        cols = [('ea', 'cecil', 'roy').index(k) for k in x['mark']]
        fig = f'<figure><a class="zoom" href="static/img/{x["image"]}"><img src="static/img/{x["image"]}" alt="{e(x["alt"])}" loading="lazy"></a><figcaption>{e(x["credit"])}</figcaption></figure>' if x.get('image') else ''
        strands += f'<li><div class="lanes" style="--a:{min(cols)};--b:{max(cols)}">{lanes}</div><div class="tell"><p class="when">{e(x["date"])}</p><h2>{e(x["title"])}</h2>{paras(x["text"])}{know(x)}{fig}</div></li>'
    side = entry[n].get('side'); cards = [x for x in site['story'] if x.get('file')]; k = [x['file'] for x in cards].index(n)
    other = next((x for x in cards[k + 1:] + cards[:k] if not side or x.get('side', side) == side), None)
    onward = f'<p class="onward">Next story: <a href="{other["file"]}.html">{e(other["title"])}</a></p>' if other else ''
    page(n + '.html', s['template'] + '.html', f'{s["title"]} · {(site["side"][side] if side else site)["title"]}', s['standfirst'], s['look'], side, entry[n]['image'], heading=e(s['title']), standfirst=e(s['standfirst']), map=svg,
         views=json.dumps(V), steps=steps, rows=rows, strands=strands, onward=onward, after=after, sources=src, questions=questions(s['question']), person=s['person'], **{f'hero_{k}': e(v) for k, v in s.get('hero', {}).items()}, route=' <span aria-hidden="true">›</span> '.join(f'<a href="tree.html#{j}">{e(everyone[j]["name"])}</a>' for j in route(s['person'])) if s.get('person') in everyone else '', **wounds(s), **whereabouts(s), **{'note_' + x['id']: know(x) for x in s.get('note', [])})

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
