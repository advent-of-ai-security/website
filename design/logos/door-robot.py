import math, random

W_L, W_R, TOP, BOT = 104, 404, 92, 440
EX, EY, D = 236, 250, 1500
THETA = math.radians(58)
T = 14
REVEAL = 34

def proj(x, y, z):
    s = D / (D - z)
    return (EX + (x - EX) * s, EY + (y - EY) * s)

def leaf(u, v, w=T):
    x = W_L + u * math.cos(THETA) - w * math.sin(THETA)
    z = u * math.sin(THETA) + w * math.cos(THETA)
    return proj(x, TOP + v, z)

LW, LH = W_R - W_L, BOT - TOP

def poly(pts, fill, extra=''):
    d = 'M' + ' '.join(f'{x:.1f} {y:.1f}' for x, y in pts) + 'Z'
    return f'<path fill="{fill}"{extra} d="{d}"/>'

def lrect(u0, v0, u1, v1, fill):
    return poly([leaf(u0, v0), leaf(u1, v0), leaf(u1, v1), leaf(u0, v1)], fill)

def lcircle(cu, cv, r, fill, n=20):
    return poly([leaf(cu + r * math.cos(a), cv + r * math.sin(a)) for a in [i * 2 * math.pi / n for i in range(n)]], fill)

def lpoly(pts, fill):
    return poly([leaf(u, v) for u, v in pts], fill)

def lline(pts, stroke, width):
    d = 'M' + ' '.join(f'{x:.1f} {y:.1f}' for x, y in (leaf(u, v) for u, v in pts))
    return f'<path fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" d="{d}"/>'

WOOD, WOOD_SHADE, WOOD_DEEP, WOOD_EDGE, GRAIN = '#B07A47', '#9B6A3D', '#6E4527', '#7F5130', '#946238'
CASING, CASING_SHADE = '#8A5A34', '#6E4527'
out = []
add = out.append

add(f'<rect x="{W_L-18}" y="{TOP-18}" width="{LW+36}" height="{LH+18}" rx="4" fill="{CASING}"/>')
add(f'<rect x="{W_L-18}" y="{TOP-18}" width="{LW+36}" height="6" rx="3" fill="#9E6B3E"/>')
add(f'<rect x="{W_L}" y="{TOP}" width="{LW}" height="{LH}" fill="#07130B"/>')

bl, br = proj(W_L, TOP, -REVEAL), proj(W_R, BOT, -REVEAL)
random.seed(7)
greens = ['#0F3D20', '#14572C', '#1B7A3B', '#25A04D', '#3CCB63']
uses = []
for x in range(int(bl[0]) + 8, int(br[0]), 14):
    y0 = random.randint(int(bl[1]), int(bl[1]) + 70)
    while y0 < br[1] + 40:
        n = random.randint(5, 10)
        head = y0 + n * 16
        for i in range(n):
            y = head - i * 16
            if bl[1] + 6 < y < br[1] - 4:
                c = '#C9FFD6' if i == 0 else greens[max(0, 4 - i * 5 // n)]
                uses.append(f'<use href="#m{random.choice("bst")}" x="{x}" y="{y}" fill="{c}"/>')
        y0 = head + random.randint(16, 60)
add('<g>' + ''.join(uses) + '</g>')

add(poly([(W_L, TOP), (W_R, TOP), proj(W_R, TOP, -REVEAL), proj(W_L, TOP, -REVEAL)], '#5A381F'))
add(poly([(W_R, TOP), (W_R, BOT), proj(W_R, BOT, -REVEAL), proj(W_R, TOP, -REVEAL)], '#4A2E19'))
add(poly([(W_L, BOT), (W_R, BOT), proj(W_R, BOT, -REVEAL), proj(W_L, BOT, -REVEAL)], '#3A3F48'))

ROBOT = '''<g transform="translate(-34 -22)"><g transform="rotate(-12 345 282)">
<rect x="263" y="214" width="164" height="142" rx="46" fill="#D5DBE3"/>
<rect x="263" y="210" width="156" height="138" rx="46" fill="#F9FAFC"/>
<rect x="281" y="240" width="126" height="94" rx="33" fill="#23262C"/>
<rect x="298" y="279" width="24" height="30" rx="12" fill="#F9FAFC"/>
<rect x="365" y="279" width="24" height="30" rx="12" fill="#E2B714"/>
<path d="M332 316q12 9 24 0" fill="none" stroke="#F9FAFC" stroke-width="5" stroke-linecap="round"/>
<g transform="rotate(5 356 210)">
<path fill="#D8343A" d="M335 207q3-26 13-39 9-10 21 1 12 10 14 24l-9 2q-3-15-11-16 1 15 14 28Z"/>
<path fill="#B3242A" d="M348 168q9-10 21 1 12 10 14 24l-9 2q-3-15-11-16 1 15 14 28h-13q-14-17-16-39Z"/>
<rect x="332" y="203" width="48" height="13" rx="6.5" fill="#F9FAFC"/>
<circle cx="382" cy="194" r="7" fill="#F9FAFC"/>
</g></g></g>'''
neck_x = 322
ex, ey = leaf(LW, 236)
PALM = f'<g transform="translate({ex:.1f} {ey:.1f})"><rect x="-2" y="-2" width="34" height="40" rx="14" fill="#D5DBE3"/><rect x="0" y="-2" width="26" height="36" rx="12" fill="#F9FAFC"/></g>'
add(f'<g clip-path="url(#gap)"><rect x="{neck_x-40}" y="336" width="84" height="140" rx="34" fill="#D5DBE3"/><rect x="{neck_x-40}" y="336" width="74" height="140" rx="34" fill="#F9FAFC"/><rect x="{neck_x-10}" y="318" width="20" height="22" fill="#B9C0CA"/>{PALM}{ROBOT}</g>')

add(poly([leaf(LW, 0, 0), leaf(LW, 0, T), leaf(LW, LH, T), leaf(LW, LH, 0)], WOOD_EDGE))
add(poly([leaf(0, 0), leaf(LW, 0), leaf(LW, LH), leaf(0, LH)], WOOD))

M = 28
mid = LH * 0.47
for v0, v1 in [(M, mid - 10), (mid + 10, LH - M)]:
    add(lrect(M, v0, LW - M, v1, WOOD_SHADE))
    add(lrect(M, v0, LW - M, v0 + 5, WOOD_DEEP))
    add(lrect(M, v0, M + 5, v1, WOOD_DEEP))
for u in (70, 120, 170):
    add(lline([(u + 4 * math.sin(v / 30), v) for v in range(int(mid + 22), int(LH - M - 10), 8)], GRAIN, 2))
for u in (12, LW - 12):
    add(lline([(u, 10), (u, LH - 10)], '#A06D40', 2))

cu = LW / 2
add(lpoly([(cu - 5, 40), (cu, 30), (cu + 5, 40), (cu + 12, 41), (cu + 6, 46), (cu + 8, 54), (cu, 49), (cu - 8, 54), (cu - 6, 46), (cu - 12, 41)], '#F9FAFC'))
tiers = [(52, 92, 30), (74, 124, 42), (100, 158, 56)]
for top, base, half in tiers:
    add(lpoly([(cu, top), (cu + half, base), (cu - half, base)], '#2E8B4E'))
    add(lpoly([(cu, top), (cu + half, base), (cu, base)], '#1F6B3A'))
add(lrect(cu - 8, 158, cu + 8, 176, '#5E3A20'))
for bu, bv, r, c in [(cu - 12, 106, 7, '#D8343A'), (cu + 14, 136, 8, '#4456D6'), (cu + 6, 78, 6, '#FFC2C5'), (cu - 26, 148, 6, '#FFC2C5'), (cu + 36, 152, 6, '#D8343A'), (cu - 4, 130, 5, '#F9FAFC')]:
    add(lcircle(bu, bv, r, c))

for v in (40, LH - 70):
    add(lrect(-2, v, 8, v + 30, '#3A3F48'))
add(lcircle(LW - 22, mid + 6, 9, '#16181D'))
add(lcircle(LW - 23, mid + 5, 7, '#3A3F48'))

add(f'<g transform="translate({ex:.1f} {ey:.1f})">'
    '<rect x="-20" y="0" width="30" height="10" rx="5" fill="#F9FAFC"/><rect x="-22" y="12" width="32" height="10" rx="5" fill="#F9FAFC"/><rect x="-19" y="24" width="29" height="10" rx="5" fill="#F9FAFC"/></g>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<title>A curious robot in a Santa hat peeks out of a wooden Christmas door</title>
<defs>
<g id="mb"><rect x="-1.5" y="-7" width="3" height="3"/><circle r="4.5"/></g>
<path id="ms" d="M0-6 1.8-1.8 6 0 1.8 1.8 0 6-1.8 1.8-6 0-1.8-1.8Z"/>
<path id="mt" d="M0-7 5.5 4H1.5V7h-3V4h-4Z"/>
<clipPath id="gap"><rect x="{W_L}" y="{TOP}" width="{LW}" height="{LH}"/></clipPath>
</defs>
''' + '\n'.join(out) + '\n</svg>\n'
open('door-robot.svg', 'w').write(svg)
