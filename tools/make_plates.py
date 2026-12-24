"""Draw the contour-map plates used by the stories. Only needed when the geography changes.

Usage: python tools/make_plates.py <folder with the dem-*.npz, *-osm.json and ne10.json source files>
Heights: Terrain Tiles on AWS (SRTM and others). Coasts, roads and woods: OpenStreetMap (ODbL). Small-scale land: Natural Earth.
Each plate has a size, a projection [lon0, lat0, kx, ky] and SVG paths.
"""
import json, math, sys
from pathlib import Path
import contourpy, numpy as np
from scipy.ndimage import gaussian_filter
from shapely.geometry import LineString, Polygon, box, shape
from shapely.ops import linemerge, polygonize, unary_union

SRC = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent.parent / 'static/maps'
osm = lambda n: json.loads((SRC / n).read_text(encoding='utf-8'))['elements']
line = lambda e: LineString([(p['lon'], p['lat']) for p in e['geometry']])
parts = lambda g: [] if g.is_empty else list(getattr(g, 'geoms', [g]))

class Plate:
    def __init__(self, name, w, s, e, n, metres):
        self.name, self.b = name, (w, s, e, n)
        self.kx = 111320 * math.cos(math.radians((s + n) / 2)) / metres; self.ky = 111200 / metres
        self.box = box(w, s, e, n); self.out = {'size': [round(v) for v in self.xy(e, s)], 'proj': [w, n, self.kx, self.ky]}
    def xy(self, lon, lat): return (lon - self.b[0]) * self.kx, (self.b[3] - lat) * self.ky
    def path(self, geoms, tol=.6, least=0):
        d = ''
        for g in geoms:
            for p in parts(g.intersection(self.box)):
                if p.geom_type not in ('Polygon', 'LineString', 'LinearRing') or p.length == 0: continue
                rings = [p.exterior, *p.interiors] if p.geom_type == 'Polygon' else [p]
                for r in rings:
                    q = LineString([self.xy(*c[:2]) for c in r.coords]).simplify(tol)
                    if q.length < least: continue
                    d += 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in q.coords) + ('Z' if p.geom_type == 'Polygon' else '')
        return d
    def contours(self, step, bold, smooth, keep=None, tol=.6, least=25):
        z = np.load(SRC / f'dem-{self.name}.npz'); e, k = z['e'], int(z['z'])
        e = gaussian_filter(e, smooth); n = 2 ** k * 256
        lon = lambda x: (x + int(z['x0']) * 256 + .5) / n * 360 - 180
        lat = lambda y: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + int(z['y0']) * 256 + .5) / n))))
        gen = contourpy.contour_generator(z=e); fine, heavy = [], []
        for h in range(int(max(step, math.ceil(e.min() / step) * step)), int(e.max()), step):
            for c in gen.lines(h):
                if len(c) < 6: continue
                g = LineString([(lon(x), lat(y)) for x, y in c])
                if keep is not None: g = g.intersection(keep)
                (heavy if h % bold == 0 else fine).append(g)
        self.out['contour'] = self.path(fine, tol, least); self.out['contour5'] = self.path(heavy, tol, least)
    def save(self):
        f = OUT / f'{self.name}.json'; f.write_text(json.dumps(self.out, ensure_ascii=False), encoding='utf-8'); print(f.name, f.stat().st_size // 1024, 'KB', self.out['size'])

# ---------- Anzac, 5 m to the unit ----------
a = Plate('anzac', 26.232, 40.213, 26.322, 40.260, 5)
coast = linemerge([line(e) for e in osm('anzac-osm.json')])
faces = polygonize(unary_union([coast.intersection(a.box), a.box.boundary]))
land = [f for f in faces if f.contains(shape({'type': 'Point', 'coordinates': (26.30, 40.235)}))]
a.out['land'] = a.path(land); a.contours(10, 50, 1.1, unary_union(land)); a.save()

# ---------- Trescault, 10 m to the unit ----------
t = Plate('trescault', 2.945, 50.028, 3.165, 50.142, 10); els = osm('tresc-osm.json')
tag = lambda e, k: e.get('tags', {}).get(k, '')
ways = [e for e in els if e['type'] == 'way']
t.contours(10, 50, 3, least=40)
t.out['road'] = t.path([line(e) for e in ways if tag(e, 'highway') in ('primary', 'secondary', 'tertiary', 'unclassified')])
t.out['wood'] = t.path([Polygon(line(e)) for e in ways if (tag(e, 'landuse') == 'forest' or tag(e, 'natural') == 'wood') and len(e['geometry']) > 3 and Polygon(line(e)).area > 4e-6]
    + [Polygon([(p['lon'], p['lat']) for p in m['geometry']]) for e in els if e['type'] == 'relation' for m in e['members'] if m.get('role') == 'outer' and len(m.get('geometry', [])) > 3], 1)
t.out['village'] = t.path([Polygon(line(e)).buffer(0) for e in ways if tag(e, 'landuse') == 'residential' and len(e['geometry']) > 3], 1)
t.out['water'] = t.path([line(e) for e in ways if tag(e, 'waterway') in ('river', 'canal')])
# British trench-map references on Sheet 57c, fitted to sixteen villages (good to about 200 m)
def grid(ref):
    L, n, q, x, y = ref.split(); n = int(n) - 1; row, col = divmod('ABCDEFGHIJKLMNOPQRSTUVWX'.index(L), 6)
    f = lambda v: float(v) / (10 if len(v) == 2 else 1) * 50
    X = (col * 6000 + n % 6 * 1000 + (500 if q in 'bd' else 0) + f(x)) * .9144 - 22034
    Y = ([0, 5000, 11000, 17000][row] + n // 6 * 1000 + (500 if q in 'cd' else 0) + 500 - f(y)) * .9144 - 11961
    return 3.05 + X / (111320 * math.cos(math.radians(50.08))), 50.08 - Y / 111240
JAN = {1: 'Q6c34 Q6c11 Q8c35 Q17d66 Q18b98 Q17b49 Q23d28 Q23d49 Q6b12 Q11b74 Q29a69 Q17d88 Q30d98 Q18a18 Q11d83 R8b78',
 2: 'J35a35 J10a73 W4a16 Q25c18 W2b05 W5b65 W4b48 Q28c22 J36a58 J35b33 Q21b56 J34a87 P22a60 Q27b44 Q28c20 P12d12 Q7a53 J36b27 Q5b53 W4b28 W5b00 J15a33 W2c99',
 3: 'K29a48 K29a98 K29b25 K8b38 K9a96 K26a85 K26c25 K26c16 K25a57 K24a47 K25d37 K25c15 J30d95 K31a05 K32a37 K19c13 J28c18 J24a90 J24d58 J30a66 P9b99 K25c35 L20c56 L25b25 L19d61 L20c43 L19d07 K27c56 K25b20 K27d37 K35c19 K34b79',
 4: 'K34b97 K36c16 Q6a25 Q6a41 Q6a38 K36a60 L31d86 P31c98 K35c89 R3d63 Q12a95'}
MAR3 = 'Q4b37 Q5c72 Q2a75 Q12a85 Q7a42 Q4b77 Q10b43 Q4a10 Q2c57 L33a77 L32d18 Q3a55 Q2a63 Q11d84 Q11a73 Q2b85'
import re
def pts(s):
    out = []
    for r in s.split():
        L, n, q, x, y = re.match(r'([A-Z])(\d+)([a-d])(\d)(\d)$', r).groups(); out.append([round(v, 1) for v in t.xy(*grid(f'{L} {n} {q} {x} {y}'))])
    return out
t.out['dugouts'] = {k: pts(v) for k, v in JAN.items()}; t.out['march3'] = pts(MAR3)
t.out['camp'] = pts('P20d99')[0]
t.out['front'] = [[round(v, 5) for v in grid(r)] for r in ('K 1 a 0 8', 'K 10 a 7 3', 'K 10 b 7 4', 'K 12 c 5 5', 'L 13 b 5 5', 'L 20 a 8 8', 'L 27 b 5 5', 'L 34 d 5 5', 'R 10 a 5 5', 'R 16 d 5 5', 'R 28 b 5 5', 'X 4 b 5 5')]
# the 1,000-yard grid and its lettered squares
yd = lambda x, y: t.xy(3.05 + (x * .9144 - 22034) / (111320 * math.cos(math.radians(50.08))), 50.08 - (y * .9144 - 11961) / 111240)
seg = lambda p, q: 'M%.0f %.0fL%.0f %.0f' % (*yd(*p), *yd(*q))
rows = [0, 5000, 11000, 17000, 22000]
t.out['grid'] = ''.join(seg((x, 5000), (x, 22000)) for x in range(18000, 36001, 1000)) + ''.join(seg((18000, y), (36000, y)) for y in range(5000, 22001, 1000))
t.out['grid6'] = ''.join(seg((x, 5000), (x, 22000)) for x in (18000, 24000, 30000, 36000)) + ''.join(seg((18000, y), (36000, y)) for y in rows[1:])
t.out['letters'] = [['JKLPQRVWX'[r * 3 + c], *[round(v) for v in yd(18000 + c * 6000 + 3000, rows[r + 1] + (rows[r + 2] - rows[r + 1]) / 2)]] for r in range(3) for c in range(3)]
t.out['numbers'] = [[str(r * 6 + c + 1), *[round(v) for v in yd(18000 + C * 6000 + c * 1000 + 500, rows[R + 1] + r * 1000 + 500)]] for R in range(3) for C in range(3) for r in range((rows[R + 2] - rows[R + 1]) // 1000) for c in range(6)]
print({k: len(v) for k, v in t.out['dugouts'].items()}, len(t.out['march3'])); t.save()

# ---------- Hébuterne and Hamel, 10 m to the unit, and Ypres, 20 m ----------
for name, b, m in (('hebuterne', (2.580, 50.095, 2.700, 50.155), 10), ('hamel', (2.490, 49.868, 2.620, 49.920), 10), ('ypres', (2.800, 50.790, 3.060, 50.910), 20)):
    els = osm(f'{name}-osm.json'); ways = [e for e in els if e['type'] == 'way']; q = Plate(name, *b, m); q.contours(10 if name == 'hamel' else 5, 50, 3, least=40)
    q.out['road'] = q.path([line(e) for e in ways if tag(e, 'highway') in ('primary', 'secondary', 'tertiary', 'unclassified')])
    q.out['wood'] = q.path([Polygon(line(e)).buffer(0) for e in ways if (tag(e, 'landuse') == 'forest' or tag(e, 'natural') == 'wood') and len(e['geometry']) > 3 and Polygon(line(e)).area > 2e-6]
        + [Polygon([(p['lon'], p['lat']) for p in m['geometry']]).buffer(0) for e in els if e['type'] == 'relation' for m in e['members'] if m.get('role') == 'outer' and len(m.get('geometry', [])) > 3], 1)
    q.out['village'] = q.path([Polygon(line(e)).buffer(0) for e in ways if tag(e, 'landuse') == 'residential' and len(e['geometry']) > 3], 1)
    q.out['water'] = q.path([line(e) for e in ways if tag(e, 'waterway') in ('river', 'canal')]); q.save()

# ---------- The Somme, 50 m to the unit ----------
m = Plate('somme', 2.10, 49.72, 3.34, 50.35, 50); m.contours(20, 100, 6, tol=.8, least=90)
m.out['water'] = m.path([line(e) for e in osm('somme-osm.json')], .5, 3); m.save()

# ---------- Milne Bay heights, on the projection make_maps.py uses ----------
b = Plate('milne', 150.20, -10.47, 150.80, -10.22, 10); b.kx, b.ky = 111320 * math.cos(math.radians(10.3)) / 10, 11060
b.contours(100, 500, 1.6, tol=2, least=60); b.save()

# ---------- The oceans ----------
# The whole world without Antarctica, so no edge is ever cut. 'open' lets a view run past the plate into plain sea.
o = Plate('oceans', -180, -60, 180, 84, 1); o.kx, o.ky = 7, 7.56; o.out = {'size': [round(v) for v in o.xy(180, -60)], 'proj': [-180, 84, 7, 7.56], 'open': True}
o.out['land'] = o.path([g for f in json.loads((SRC / 'ne50.json').read_text(encoding='utf-8'))['features'] for g in parts(shape(f['geometry']).buffer(0))], .5, 9); o.save()

# ---------- Ravenswood, 5 m to the unit ----------
r = Plate('ravenswood', 146.845, -20.135, 146.935, -20.065, 5); r.contours(10, 50, 2.2, least=40); els = osm('raven-osm.json')
r.out['road'] = r.path([line(e) for e in els if e['type'] == 'way' and tag(e, 'highway') in ('residential', 'secondary', 'tertiary') and 'Loop' not in tag(e, 'name') and 'Bypass' not in tag(e, 'name')])
r.out['water'] = r.path([line(e) for e in els if e['type'] == 'way' and 'waterway' in e.get('tags', {})])
r.out['rail'] = r.path([line(e) for e in els if e['type'] == 'way' and tag(e, 'railway')]); r.save()

# ---------- Carnarvon Range, 100 m to the unit, and the gorge, 20 m ----------
for name, b, m, step, bold, sm in (('carnarvon', (146.1, -26.8, 150.7, -23.95), 100, 100, 500, 1), ('gorge', (147.96, -25.19, 148.39, -24.86), 20, 40, 200, 2.2)):
    ways = [e for e in osm('carnwide-osm.json' if m == 100 else 'carn-osm.json') if e['type'] == 'way']
    q = Plate(name, *b, m); q.contours(step, bold, sm, least=30)
    q.out['water'] = q.path([line(e) for e in ways if tag(e, 'waterway') and (m == 20 or tag(e, 'waterway') == 'river' or 'Carnarvon' in tag(e, 'name'))])
    q.out['road'] = q.path([line(e) for e in ways if tag(e, 'highway') in ('trunk', 'primary')], 1) if m == 100 else ''
    q.save()

# ---------- Small scale: Britain and France, the Coral Sea ----------
ne = [shape(f['geometry']).buffer(0) for f in json.loads((SRC / 'ne10.json').read_text(encoding='utf-8'))['features']]
for name, b, m, tol, small in (('channel', (-18, 45.5, 9.5, 58), 600, .7, 12), ('goldfields', (126, -45, 166, -11), 2000, .5, 9), ('coral-sea', (128, -38, 172, 1), 2000, .6, 9), ('queensland', (136, -31, 157, -9), 1000, .5, 6)):
    p = Plate(name, *b, m); p.out['land'] = p.path([g for f in ne for g in parts(f.intersection(p.box))], tol, small); p.save()

# ---------- Moreton Bay, 50 m to the unit: coast, the Cleveland line and the rivers ----------
b = Plate('moreton', 152.45, -27.80, 153.60, -27.20, 50); els = [e for e in osm('moreton-osm.json') if e.get('geometry')]
shore = [line(e) for e in els if tag(e, 'natural') == 'coastline']; dry = []
from shapely import STRtree
near = STRtree(shore)
for f in polygonize(unary_union([*[c.intersection(b.box) for c in shore], b.box.boundary])):
    q = f.representative_point(); c = shore[near.nearest(q)]; k = c.project(q); a, z = c.interpolate(max(k - 1e-5, 0)), c.interpolate(k + 1e-5)
    if (z.x - a.x) * (q.y - a.y) - (z.y - a.y) * (q.x - a.x) > 0: dry.append(f)   # OpenStreetMap keeps land on the left
b.out['land'] = b.path(dry, .6, 8); b.out['water'] = b.path([line(e) for e in els if tag(e, 'waterway') == 'river'], 1)
b.out['rail'] = b.path([line(e) for e in els if tag(e, 'railway')], .6); b.save()
