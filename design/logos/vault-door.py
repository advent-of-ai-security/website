import math, random, sys

FAV = "--favicon" in sys.argv

X0, X1, Y0, Y1 = 96, 360, 112, 400
R = 44
EX, EY, D = 40, 250, 1100
THETA = math.radians(68)
T = 30
REVEAL = 40
W, H = X1 - X0, Y1 - Y0

def proj(x, y, z):
    s = D / (D - z)
    return (EX + (x - EX) * s, EY + (y - EY) * s)

def leaf(u, v, w=T):
    x = X0 + u * math.cos(THETA) - w * math.sin(THETA)
    z = u * math.sin(THETA) + w * math.cos(THETA)
    return proj(x, Y0 + v, z)

def rrect(x0, y0, x1, y1, r, n=8):
    pts = []
    for cx, cy, a0 in [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]:
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def circle(cx, cy, r, n=28):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]

def path(pts, fill, extra=''):
    return f'<path fill="{fill}"{extra} d="M' + ' '.join(f'{x:.1f} {y:.1f}' for x, y in pts) + 'Z"/>'

def hull(pts):
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in pts))
    def half(ps):
        h = []
        for p in ps:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    lo, up = half(pts), half(pts[::-1])
    return lo[:-1] + up[:-1]

def on_leaf(pts, w=T):
    return [leaf(u, v, w) for u, v in pts]

STEEL, STEEL_SHADE, STEEL_DEEP, STEEL_DARK, STEEL_LIGHT = '#D5DBE3', '#B9C0CA', '#8A909B', '#5B626D', '#E2E7ED'
out = []
add = out.append

add(path(rrect(X0 - 22, Y0 - 22, X1 + 22, Y1 + 22, R + 22), STEEL_DEEP))
add(path(rrect(X0 - 16, Y0 - 16, X1 + 16, Y1 + 16, R + 16), STEEL_SHADE))
opening = rrect(X0, Y0, X1, Y1, R)
add(path(opening, STEEL_DARK))
back = [proj(x, y, -REVEAL) for x, y in opening]
add(path(back, '#07130B'))

bx0, by0 = proj(X0, Y0, -REVEAL)
bx1, by1 = proj(X1, Y1, -REVEAL)
random.seed(7)
greens = ['#0F3D20', '#14572C', '#1B7A3B', '#25A04D', '#3CCB63']
uses = []
COL, ROW, SC = (28, 30, 2.1) if FAV else (14, 16, 1)
for x in range(int(bx0) + 10, int(bx1) - 4, COL):
    y0 = random.randint(int(by0) - 40, int(by0) + 40)
    while y0 < by1 + 60:
        n = random.randint(2, 4) if FAV else random.randint(5, 10)
        head = y0 + n * ROW
        for i in range(n):
            y = head - i * ROW
            c = '#C9FFD6' if i == 0 else greens[max(1 if FAV else 0, 4 - i * 5 // n)]
            uses.append(f'<use href="#m{random.choice("bst")}" transform="translate({x} {y}) scale({SC})" fill="{c}"/>')
        y0 = head + random.randint(ROW, ROW * 3)
add('<g clip-path="url(#back)">' + ''.join(uses) + '</g>')

face = rrect(0, 0, W, H, R)
for v in () if FAV else (H * 0.25, H * 0.5, H * 0.75):
    box = [(W, v - 9), (W + 22, v - 9), (W + 22, v + 9), (W, v + 9)]
    add(path(hull(on_leaf(box, T * 0.3) + on_leaf(box, T * 0.75)), STEEL_DEEP))
    add(path(on_leaf(box, T * 0.75), STEEL_SHADE))
add(path(hull(on_leaf(face, 0) + on_leaf(face, T)), STEEL_DEEP))
add(path(on_leaf(face), STEEL))
if not FAV:
    add(path(on_leaf(rrect(18, 18, W - 18, H - 18, R - 14)), STEEL_SHADE))
    add(path(on_leaf(rrect(26, 26, W - 26, H - 26, R - 20)), STEEL))
for v in () if FAV else (52, H - 92):
    add(path(hull(on_leaf([(-14, v), (6, v), (6, v + 40), (-14, v + 40)], 2) + on_leaf([(-14, v), (6, v), (6, v + 40), (-14, v + 40)], T - 2)), STEEL_DARK))

cu, cv = W / 2, H / 2
WR = 64
RING, SPOKE, KNOB = (14, 10, 16) if FAV else (7, 5, 10)
add(path(on_leaf(circle(cu, cv, 30), T + 1), STEEL_SHADE))
ring_o, ring_i = on_leaf(circle(cu, cv, WR + RING), T + 10), on_leaf(circle(cu, cv, WR - RING), T + 10)
add(f'<path fill="{STEEL_DEEP}" fill-rule="evenodd" d="M' + ' '.join(f'{x:.1f} {y:.1f}' for x, y in ring_o) + 'Z M' + ' '.join(f'{x:.1f} {y:.1f}' for x, y in ring_i[::-1]) + 'Z"/>')
ends = []
for k in range(4):
    a = math.radians(45 + 90 * k)
    du, dv = math.cos(a), math.sin(a)
    pu, pv = -dv * SPOKE, du * SPOKE
    spoke = [(cu + pu, cv + pv), (cu + du * (WR + 22) + pu, cv + dv * (WR + 22) + pv), (cu + du * (WR + 22) - pu, cv + dv * (WR + 22) - pv), (cu - pu, cv - pv)]
    add(path(on_leaf(spoke, T + 10), STEEL_DARK))
    eu, ev = cu + du * (WR + 26), cv + dv * (WR + 26)
    add(path(on_leaf(circle(eu, ev, KNOB), T + 10), STEEL_DARK))
    if not FAV:
        add(path(on_leaf(circle(eu - 2, ev - 2, 6), T + 10), STEEL_DEEP))
    ends.append(leaf(eu, ev + 8, T + 10))
add(path(on_leaf(circle(cu, cv, 18), T + 12), STEEL_DARK))
add(path(on_leaf(circle(cu - 3, cv - 3, 10), T + 12), STEEL_DEEP))

drops = [(ends[0], 44, '#D8343A', 22), (ends[1], 58, '#4456D6', 22)] if FAV else [(ends[3], 26, '#D8343A', 15), (ends[2], 52, '#4456D6', 16), (ends[1], 34, '#FFC2C5', 14), (ends[0], 64, '#D8343A', 13)]
for (x, y), length, color, r in drops:
    by = y + length
    add(f'<path stroke="{STEEL_DARK}" stroke-width="{6 if FAV else 2.5}" d="M{x:.1f} {y:.1f}V{by - r - 4:.1f}"/>')
    add(f'<rect x="{x - 4.5:.1f}" y="{by - r - 7:.1f}" width="9" height="8" rx="2" fill="{STEEL_DEEP}"/>')
    add(f'<circle cx="{x:.1f}" cy="{by:.1f}" r="{r}" fill="{color}"/>')
    if not FAV:
        add(f'<circle cx="{x - r * 0.35:.1f}" cy="{by - r * 0.35:.1f}" r="{r * 0.22:.1f}" fill="#F9FAFC" opacity=".7"/>')

svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<title>An open vault door with Christmas ornaments hanging from its wheel</title>
<defs>
<g id="mb"><rect x="-1.5" y="-7" width="3" height="3"/><circle r="4.5"/></g>
<path id="ms" d="M0-6 1.8-1.8 6 0 1.8 1.8 0 6-1.8 1.8-6 0-1.8-1.8Z"/>
<path id="mt" d="M0-7 5.5 4H1.5V7h-3V4h-4Z"/>
<clipPath id="back">''' + path(back, '#000') + '''</clipPath>
</defs>
<g transform="''' + ('translate(256 256) scale(1.24) translate(-224 -258)' if FAV else 'translate(28 -6)') + '''">
''' + '\n'.join(out) + '\n</g>\n</svg>\n'
open('vault-door-favicon.svg' if FAV else 'vault-door.svg', 'w').write(svg)
