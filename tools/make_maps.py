"""Draw the two base maps. Only needed when the geography changes; needs shapely and the source data.

Usage: python tools/make_maps.py <folder with osm.json, roads.json, ne50.json>
Milne Bay: OpenStreetMap (ODbL), with 1942 names placed from the map in the official history.
World: Natural Earth 1:50m land (public domain).
"""
import json, math, sys
from pathlib import Path
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import linemerge, polygonize, unary_union

SRC = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent.parent / 'static' / 'maps'
load = lambda n: json.loads((SRC / n).read_text(encoding='utf-8'))

# ---------- Milne Bay ----------
LON0, LAT0 = 150.20, -10.22
KX = 111320 * math.cos(math.radians(10.3)) / 10; KY = 110600 / 10   # one unit = 10 metres
xy = lambda lon, lat: ((lon - LON0) * KX, (LAT0 - lat) * KY)
AREA = box(150.20, -10.47, 150.80, -10.22)

def d(coords, close=False):
    pts = [xy(*c[:2]) for c in coords]
    return 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts) + ('Z' if close else '')

osm = load('osm.json')['elements']
ways = lambda f: [(e.get('tags', {}), LineString([(p['lon'], p['lat']) for p in e['geometry']])) for e in osm if e['type'] == 'way' and f(e.get('tags', {}))]
coast = linemerge([g for t, g in ways(lambda t: t.get('natural') == 'coastline')])
faces = list(polygonize(unary_union([g.intersection(AREA) for g in coast.geoms] + [AREA.boundary])))
rings = [g for g in coast.geoms if g.is_ring]
inland = Point(150.25, -10.30); south = Point(150.40, -10.44)
from shapely.geometry import Polygon
islands = [Polygon(r) for r in rings]
land = [f for f in faces if f.contains(inland) or f.contains(south) or any(i.buffer(1e-6).contains(f) for i in islands)]
assert any(f.contains(inland) for f in land)
main = max(land, key=lambda f: f.area)
tol = 0.00004
land = [g for f in land for g in (lambda s: getattr(s, "geoms", [s]))(f.buffer(-.0002).buffer(.0002).intersection(AREA)) if not g.is_empty]   # drops modern wharves
main = max(land, key=lambda f: f.area)
landpath = ''.join(d(f.simplify(tol).exterior.coords, True) for f in land)

rivers = {}
for t, g in ways(lambda t: 'waterway' in t):
    if t.get('name') in ('Gama River', 'Haumo River', 'Goilanai River', 'Yaluwa River', 'Garia Hani Creek', 'Ahioma Creek', 'Maiwara River', 'Karui River'):
        c = g.intersection(AREA)
        if not c.is_empty: rivers[t['name']] = rivers.get(t['name'], '') + ''.join(d(p.simplify(tol).coords) for p in getattr(c, 'geoms', [c]))
road = linemerge([LineString([(p['lon'], p['lat']) for p in e['geometry']]) for e in load('roads.json')['elements'] if e['tags'].get('name') == 'Charles Abel Highway'])
roadpath = ''.join(d(p.simplify(tol).coords) for p in getattr(road, 'geoms', [road]))
strip1 = next(g for t, g in ways(lambda t: t.get('aeroway') == 'runway'))

def shore(lon):
    """Latitude of the north shore at a longitude."""
    hit = LineString([(lon, -10.23), (lon, -10.36)]).intersection(main)
    return max(getattr(hit, 'geoms', [hit]), key=lambda s: s.length).bounds[1]

mot = 150.4158   # Motieau Creek mouth, measured from the official history map
ml = shore(mot)
places = {'giligili': (150.3604, -10.3183), 'strip3': (150.3875, -10.3009), 'rabi': (150.4085, shore(150.4085)),
          'gama': (150.4122, -10.3021), 'motieau': (mot, ml), 'mission': (150.4330, -10.3083),
          'creek_east': (150.4365, shore(150.4365)), 'far': (150.4402, shore(150.4402)),
          'waga': (150.4630, -10.3178), 'lilihoa': (150.4963, -10.3224), 'ahioma': (150.5129, -10.3205), 'ships': (150.527, -10.362)}
(OUT / 'milne-bay.json').write_text(json.dumps({
    'size': [round(v) for v in xy(150.80, -10.47)], 'land': landpath, 'rivers': rivers, 'track': roadpath,
    'motieau': d([(mot, ml), (mot + .0022, ml + .0021), (mot + .0046, ml + .0040)]),
    'strip1': d(strip1.coords), 'strip3': d([(150.3799, -10.2982), (150.3950, -10.3035)]),
    'places': {k: [round(v) for v in xy(*p)] for k, p in places.items()}}), encoding='utf-8')

# ---------- World ----------
W0, N0, S = -30, 62, 7.0
wxy = lambda lon, lat: ((lon - W0) * S, (N0 - lat) * S * 1.08)
WB = box(W0, -50, 172, N0); path = ''
for f in load('ne50.json')['features']:
    g = shape(f['geometry']).buffer(0).intersection(WB)
    for p in getattr(g, 'geoms', [g]):
        if p.geom_type == 'Polygon' and p.area > .12:
            p = p.simplify(.09)
            for r in [p.exterior, *p.interiors]:
                path += 'M' + 'L'.join('%.1f %.1f' % wxy(*c) for c in r.coords) + 'Z'
(OUT / 'world.json').write_text(json.dumps({'size': [round(v) for v in wxy(172, -50)], 'origin': [W0, N0, S, S * 1.08], 'land': path}), encoding='utf-8')
for f in OUT.glob('*.json'): print(f.name, f.stat().st_size)
print(places)
