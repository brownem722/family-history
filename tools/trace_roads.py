"""Trace the roads and railway for Daniel O'Brien's 1937 journey. Prints the [[layer]] points for content/stories/lantern-man.toml.

Usage: python tools/trace_roads.py <folder with roads.json and rail.json from OpenStreetMap (Overpass, "out geom tags")> <folder with dem-gorge.npz and dem-carnarvon.npz>
The rides on horseback and the way out from the lake have no road, so they take the easiest ground between the places Daniel names.
Merivale homestead isn't in the place names register. It is put at the Merivale Road turn-off, which fits Daniel's mileages (16 from Westgrove, 30 to Clydes Creek).
"""
import collections, heapq, json, math, sys
from pathlib import Path
from shapely.geometry import LineString

SRC = Path(sys.argv[1])
km = lambda a, b: math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110.8)
def graph(name, cost):
    G = collections.defaultdict(list)
    for e in json.loads((SRC / name).read_text(encoding='utf-8'))['elements']:
        c = cost(e['tags']); P = [(round(p['lon'], 6), round(p['lat'], 6)) for p in e['geometry']]
        for a, b in zip(P, P[1:]) if c else []: d = km(a, b); G[a].append((b, d * c, d)); G[b].append((a, d * c, d))
    best = set(); left = set(G)
    while left:   # keep the biggest joined-up network
        s = left.pop(); got = {s}; todo = [s]
        while todo:
            for b, *_ in G[todo.pop()]:
                if b not in got: got.add(b); todo.append(b)
        left -= got; best = max(best, got, key=len)
    return {k: G[k] for k in best}
def trace(G, tol, *stops):
    S = [min(G, key=lambda n: km(n, p)) for p in stops]; line, miles = [S[0]], 0
    for s, t in zip(S, S[1:]):
        D, back, heap = {s: 0}, {}, [(0, s)]
        while heap:
            d, u = heapq.heappop(heap)
            if u == t: break
            if d > D[u]: continue
            for b, c, l in G[u]:
                if d + c < D.get(b, 9e9): D[b] = d + c; back[b] = (u, l); heapq.heappush(heap, (d + c, b))
        leg = [t]
        while leg[-1] != s: u, l = back[leg[-1]]; miles += l / 1.609; leg.append(u)
        line += leg[::-1][1:]
    return [[round(x, 4), round(y, 4)] for x, y in LineString(line).simplify(tol).coords], round(miles)

COST = {'trunk': 1, 'primary': 1, 'secondary': 1, 'tertiary': 1, 'unclassified': 1.05, 'residential': 1.2, 'track': 1.25, 'service': 1.5}
road = graph('roads.json', lambda t: COST.get(t['highway'])); rail = graph('rail.json', lambda t: 1 if t['railway'] in ('rail', 'narrow_gauge') else 1.6)
roma, injune, westgrove, merivale, clydes = (148.787, -26.573), (148.565, -25.844), (148.482, -25.585), (148.2671, -25.5266), (148.133, -25.137)
lake, highway, rolleston, springsure = (148.67, -25.0), (148.5293, -24.8718), (148.624, -24.462), (148.089, -24.117)
LEGS = {'train': (rail, .008, (153.02, -27.466), (148.79, -26.573)), 'car': (road, .0015, roma, injune), 'station': (road, .0015, injune, westgrove, merivale, clydes),
        'back-stations': (road, .0015, clydes, merivale, westgrove), 'back-lake': (road, .0015, westgrove, lake), 'back-rolleston': (road, .0015, highway, rolleston), 'back-springsure': (road, .0015, rolleston, springsure)}
def ride(plate, shrink, tol, *stops):
    """The easiest way over the ground: distance, made dearer by slope."""
    import numpy as np
    from scipy.ndimage import gaussian_filter
    z = np.load(Path(sys.argv[2]) / f'dem-{plate}.npz'); n = 2 ** int(z['z']) * 256; x0, y0 = int(z['x0']) * 256, int(z['y0']) * 256
    H = gaussian_filter(z['e'].astype(float), shrink / 2)[::shrink, ::shrink]
    lonlat = lambda c: ((c[1] * shrink + x0 + .5) / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (c[0] * shrink + y0 + .5) / n)))))
    cell = lambda p: (round(((1 - math.asinh(math.tan(math.radians(p[1]))) / math.pi) / 2 * n - y0) / shrink), round(((p[0] + 180) / 360 * n - x0) / shrink))
    size = 156543.03 / 2 ** int(z['z']) * math.cos(math.radians(25)) * shrink; line = []
    for s, t in zip(stops, stops[1:]):
        a, b = cell(s), cell(t); D, back, heap = {a: 0}, {}, [(0, a)]
        while heap:
            d, u = heapq.heappop(heap)
            if u == b: break
            if d > D[u]: continue
            for i, j in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                v = (u[0] + i, u[1] + j)
                if not (0 <= v[0] < H.shape[0] and 0 <= v[1] < H.shape[1]): continue
                w = math.hypot(i, j) * size; c = w * (1 + (abs(H[v] - H[u]) / w / .06) ** 2)
                if d + c < D.get(v, 9e18): D[v] = d + c; back[v] = u; heapq.heappush(heap, (d + c, v))
        leg = [b]
        while leg[-1] != a: leg.append(back[leg[-1]])
        line += [s, *map(lonlat, leg[::-1][1:-1])]
    line.append(stops[-1]); return [[round(x, 4), round(y, 4)] for x, y in LineString(line).simplify(tol).coords], round(sum(km(a, b) for a, b in zip(line, line[1:])) / 1.609)

mouth, head = (148.2434, -25.0566), (148.0698, -24.9316)
RIDES = {'horses': ('gorge', 4, .0009, clydes, (148.222, -25.151), (148.258, -25.132), (148.297, -25.086), mouth), 'back-percy': ('gorge', 4, .0009, head, (148.07, -25.012), clydes), 'back-warrinilla': ('carnarvon', 2, .003, (148.6838, -24.9954), highway)}
if __name__ == '__main__':
    print(json.dumps({k: trace(*v) for k, v in LEGS.items()} | {k: ride(*v) for k, v in RIDES.items()}))
