"""Draws the four kinds of ship on the front-page chart into templates/ships.svg.

Each is 120 wide with its waterline at y=72, sailing right. Run again only to change the drawings.
"""
from pathlib import Path

def p(d, c): return f'<path class="{c}" d="{d}"/>'
def line(*pts): return 'M' + 'L'.join(f'{x:g} {y:g}' for x, y in pts)
def sail(x, y0, y1, w0, w1):
    """A square sail filling to the right, seen a little from astern."""
    b = (y1 - y0) * .32
    return p(f'M{x-w0:g} {y0:g}H{x+w0:g}Q{x+w1+b:g} {(y0+y1)/2:g} {x+w1:g} {y1:g}Q{x:g} {y1-b:g} {x-w1:g} {y1:g}Q{x-w1+b:g} {(y0+y1)/2:g} {x-w0:g} {y0:g}Z', 'c')
def square(x, top, foot, wide):
    """A mast with four square sails."""
    h = (foot - top - 3) / 10; ys = [top + 3, top + 3 + 1.7*h, top + 3 + 4*h, top + 3 + 6.8*h, foot]; ws = [wide*k for k in (.38, .52, .7, .86, 1)]
    return p(line((x, top - 3), (x, 62)), 'r') + ''.join(sail(x, ys[i] + .5, ys[i+1] - .5, ws[i], ws[i+1]) for i in range(4))
hull = p('M13 58.5L17 60H92L104 56.5Q99 64 95 72H22Q16 68 13 58.5Z', 'h') + p(line((18, 63.2), (97, 63.2)), 's')
jibs = p(line((102, 57), (119, 49)), 'r') + p('M85 20L116 50Q100 47 90 52Q91 36 85 20Z', 'c') + p('M84 34L107 54Q96 51 87 55Q88 45 84 34Z', 'c')
spanker = lambda x: p(f'M{x-1} 32L{x-14} 27Q{x-17} 42 {x-19} 54L{x-1} 55Z', 'c')
flag = lambda x, y: p(f'M{x} {y}l-8 1.6 8 2.4Z', 'h')
ship = jibs + spanker(33) + square(33, 18, 54, 9) + square(57, 9, 56, 12.5) + square(81, 14, 55, 11.5) + hull
barque = jibs + p(line((32, 18), (32, 62)), 'r') + p('M31 33L18 27Q15 42 13 54L31 55Z', 'c') + p('M31 20L21 27L31 32Z', 'c') + square(56, 9, 56, 12.5) + square(80, 14, 55, 11.5) + hull
smoke = lambda x, y: p(f'M{x} {y}C{x-7} {y-7} {x-15} {y-1} {x-23} {y-6}S{x-38} {y-6} {x-46} {y-11}C{x-37} {y-4} {x-31} {y+1} {x-22} {y}S{x-7} {y+4} {x} {y}Z', 'm')
def steamhull(a, b): return p(f'M{a} 60.5Q{a+2} 59 {a+6} 60H{b-9}L{b} 58.5L{b-4} 72H{a+9}Q{a+2} 67 {a} 60.5Z', 'h') + p(line((a + 5, 63.6), (b - 3, 63.6)), 's')
yard = lambda x, y, w: p(line((x - w, y + .8), (x + w, y - .8)), 'r')
steamer = smoke(60, 40) + p(line((34, 60), (32, 20)), 'r') + p(line((86, 60), (85, 13)), 'r') + yard(85, 26, 9) + yard(85.4, 37, 12) + p(line((85, 15), (108, 58)) + line((85, 15), (62, 58)) + line((32, 22), (12, 59)) + line((32, 22), (50, 58)), 'f') + p('M56 59L55 41H62L63 59Z', 'h') + p('M46 60V55.5H74V60Z', 'c') + steamhull(8, 112) + flag(85, 13)
liner = smoke(58, 39) + smoke(68, 37) + ''.join(p(line((x + 2, 60), (x, y)), 'r') for x, y in ((24, 26), (43, 21), (76, 19), (97, 22))) + p(line((97, 23), (115, 57)) + line((24, 27), (6, 58)) + line((43, 22), (28, 58)) + line((76, 20), (92, 57)), 'f') + p('M56 57L54.5 40H60L61.5 57ZM66 57L64.5 38H70L71.5 57Z', 'h') + p('M30 60V56.8H46V54.5H84V56.8H94V60Z', 'c') + steamhull(3, 118) + flag(24, 26)
out = '<svg class="defs" aria-hidden="true"><defs>' + ''.join(f'<symbol id="{n}" viewBox="0 0 120 76" overflow="visible">{d}</symbol>' for n, d in (('ship', ship), ('barque', barque), ('steamer', steamer), ('liner', liner))) + '</defs></svg>\n'
Path(__file__).parent.parent.joinpath('templates/ships.svg').write_text(out, encoding='utf-8')
