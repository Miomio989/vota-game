"""Builds the 'Drowned Grove' map: layout + collision (map.json, blocked.png), baked ground chunks and animated pond water.
Usage: python build_world.py <assets_dir>"""
import sys, os, json, math, time
import numpy as np
from PIL import Image
from mbse3d import tfbm, tnoise, CAMV, nrm

N = 64; RES = 4; TW, TH = 96, 48; X0 = N * TW // 2; CH = 512
SEED = 2024
# composed spaces (session 03): grove intimacy -> menhir avenue vista -> plaza reveal; graveyard hollow off the path
PLAZA = dict(cx=49, cy=15, r=8.0)          # the Sunken Choir: ritual stone ring + abyss pit
GRAVE = dict(cx=12, cy=42, r=6.0)          # Widow's Hollow: graves + violet flowers + wraiths
AREAS = [dict(name='The Drowned Grove', x=26, y=48, r=13),
         dict(name="Widow's Hollow", x=GRAVE['cx'], y=GRAVE['cy'], r=8),
         dict(name='Menhir Avenue', x=37, y=30, r=9),
         dict(name='The Sunken Choir', x=PLAZA['cx'], y=PLAZA['cy'], r=10)]
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ------------------------------------------------------------------ noise fields (world grid, 4 samples / m)
G = N * RES
NZ = [tfbm(G, G, (3, 3), 5, 11), tfbm(G, G, (7, 7), 4, 12), tfbm(G, G, (16, 16), 3, 13)]
def bil(arr, x, y):
    fx = np.clip(x * RES - .5, 0, G - 1.001); fy = np.clip(y * RES - .5, 0, G - 1.001); x0 = fx.astype(int); y0 = fy.astype(int); tx = fx - x0; ty = fy - y0
    return arr[y0, x0] * (1 - tx) * (1 - ty) + arr[y0, x0 + 1] * tx * (1 - ty) + arr[y0 + 1, x0] * (1 - tx) * ty + arr[y0 + 1, x0 + 1] * tx * ty

PONDS = [dict(cx=17, cy=33, rx=5.0, ry=3.4, rot=.5), dict(cx=40, cy=29, rx=4.2, ry=5.2, rot=-.3), dict(cx=29, cy=14, rx=3.2, ry=2.4, rot=.9), dict(cx=10, cy=12, rx=2.2, ry=1.8, rot=0), dict(cx=45, cy=47, rx=2.8, ry=2.0, rot=.2), dict(cx=30, cy=38, rx=1.4, ry=1.1, rot=0)]
def pond_depth(x, y, P=None):
    """>0 inside water (1 at centre), noisy shoreline."""
    best = -9 * np.ones_like(x)
    for p in (PONDS if P is None else [P]):
        dx, dy = x - p['cx'], y - p['cy']; c, s = math.cos(p['rot']), math.sin(p['rot'])
        u = (dx * c + dy * s) / p['rx']; v = (-dx * s + dy * c) / p['ry']
        r = np.sqrt(u * u + v * v); nz = bil(NZ[1], x, y) - .5; nz2 = bil(NZ[2], x, y) - .5
        best = np.maximum(best, 1 - r * (1 + .35 * nz * 1.6 + .12 * nz2))
    return best

RUINS = [dict(t='ruin_a', x=39, y=17, w=5.0, d=4.0), dict(t='ruin_b', x=14, y=21, w=3.6, d=3.6), dict(t='ruin_c', x=41, y=41, w=4.6, d=2.6)]
START = (26.0, 50.0)
SHRINES = [(27.5, 47.0), (43.0, 21.0)]      # grove shrine (save/heal) + plaza approach shrine

def layout():
    rng = np.random.RandomState(SEED); objs = []; blocked = np.zeros((G, G), bool)
    gx, gy = np.meshgrid((np.arange(G) + .5) / RES, (np.arange(G) + .5) / RES)
    pdp = pond_depth(gx, gy); blocked |= pdp > .16
    def add_circle(x, y, r):
        ys, xs = np.ogrid[0:G, 0:G]; blocked[((xs + .5) / RES - x) ** 2 + ((ys + .5) / RES - y) ** 2 < r * r] = True
    def free(x, y, r, pad=0.0):
        if not (2 <= x <= N - 2 and 2 <= y <= N - 2): return False
        if math.hypot(x - START[0], y - START[1]) < 5.5: return False
        if pond_depth(np.array([x]), np.array([y]))[0] > -.22 - r * .12: return False
        for o in objs:
            if o['r'] and math.hypot(o['x'] - x, o['y'] - y) < o['r'] + r + pad: return False
        for R in RUINS:
            if abs(x - R['x']) < R['w'] / 2 + r + 1 and abs(y - R['y']) < R['d'] / 2 + r + 1: return False
        return True
    def place(t, n, rad, variants, tries=400, pad=.4, region=None, blocks=True, edge=False):
        k = 0
        for _ in range(tries):
            if k >= n: break
            if region: x, y = region(rng)
            else: x, y = rng.uniform(2, N - 2), rng.uniform(2, N - 2)
            if free(x, y, rad, pad):
                objs.append(dict(type=t, variant=int(rng.randint(variants)), x=round(x, 2), y=round(y, 2), r=rad if blocks else 0)); k += 1
                if blocks and rad > 0: add_circle(x, y, rad * .8)
    for R in RUINS:
        objs.append(dict(type=R['t'], variant=0, x=R['x'], y=R['y'], r=0, w=R['w'], d=R['d']))
        x0, x1, y0, y1 = R['x'] - R['w'] / 2, R['x'] + R['w'] / 2, R['y'] - R['d'] / 2, R['y'] + R['d'] / 2
        ys, xs = np.mgrid[0:G, 0:G]; X = (xs + .5) / RES; Y = (ys + .5) / RES
        inside = (X > x0 - .15) & (X < x1 + .15) & (Y > y0 - .15) & (Y < y1 + .15); inner = (X > x0 + .55) & (X < x1 - .55) & (Y > y0 + .55) & (Y < y1 - .55)
        door = (np.abs(X - R['x']) < .9) & (Y > R['y']); blocked |= inside & ~inner & ~door
        objs.append(dict(type='sigil', variant=0, x=round(R['x'] - R['w'] / 2 - 1.6, 2), y=round(R['y'] + R['d'] / 2 + .8, 2), r=.45)); add_circle(objs[-1]['x'], objs[-1]['y'], .4)
    near_pond = lambda r: (lambda rr: (lambda p: (p['cx'] + (p['rx'] + rr.uniform(1.4, 3.2)) * math.cos(a := rr.uniform(0, 6.28)), p['cy'] + (p['ry'] + rr.uniform(1.4, 3.2)) * math.sin(a)))(PONDS[rr.randint(len(PONDS) - 1)]))
    place('willow', 9, 1.0, 4, region=near_pond(rng), pad=2.8)
    ring = lambda rr: (lambda a, d: (N / 2 + (N / 2 - d) * math.cos(a) * 1.0, N / 2 + (N / 2 - d) * math.sin(a) * 1.0))(rr.uniform(0, 6.283), rr.uniform(1.5, 4.5))
    place('deadtree', 44, .55, 4, tries=1500, pad=1.4, region=lambda rr: (lambda x, y: (x, y))(*ring(rr)))
    place('deadtree', 20, .55, 4, tries=900, pad=3.0)
    place('boulder', 15, .55, 4, pad=1.0); place('log', 6, .7, 2, pad=1.2); place('thicket', 7, .8, 3, pad=1.5)
    place('sigil', 1, .45, 2, pad=3, region=lambda rr: (rr.uniform(20, 34), rr.uniform(22, 30)))
    place('reeds', 46, 0, 4, blocks=False, region=near_pond(rng), pad=.35, tries=900)
    place('mushrooms', 26, 0, 3, blocks=False, pad=.9, tries=900); place('fern', 50, 0, 3, blocks=False, pad=.6, tries=900)
    # patrol / ambush spawns
    enemies = []
    def spawn(t, n, mind, region=None):
        k = 0; tries = 0
        while k < n and tries < 2000:
            tries += 1; x, y = region(rng) if region else (rng.uniform(4, N - 4), rng.uniform(4, N - 4))
            if math.hypot(x - START[0], y - START[1]) < mind or blocked[int(y * RES) % G, int(x * RES) % G]: continue
            if any(math.hypot(e['x'] - x, e['y'] - y) < (3.5 if t == 'mosquito' else 7) for e in enemies): continue
            if t == 'gnarlroot':
                if not free(x, y, .8, .5): continue
                add_circle(x, y, .85); objs.append(dict(type='gnarl_base', variant=0, x=round(x, 2), y=round(y, 2), r=0))
            enemies.append(dict(type=t, x=round(x, 2), y=round(y, 2))); k += 1
    spawn('gnarlroot', 8, 13); spawn('mosquito', 16, 10)
    # --- session 03 content -------------------------------------------------
    for (sx, sy) in SHRINES:                                  # marble shrines (save / heal)
        objs.append(dict(type='shrine', variant=0, x=sx, y=sy, r=.7)); add_circle(sx, sy, .6)
    # menhir avenue: paired rune stones guiding grove -> plaza
    av = np.linspace(0, 1, 7)
    for t in av:
        ax = 30 + (46 - 30) * t; ay = 38 + (20 - 38) * t
        dx, dy = (46 - 30), (20 - 38); L = math.hypot(dx, dy); px, py = -dy / L, dx / L
        for sgn in (-1, 1):
            mx, my = ax + px * 2.4 * sgn, ay + py * 2.4 * sgn
            if free(mx, my, .5, .3): objs.append(dict(type='menhir', variant=int(rng.randint(2)), x=round(mx, 2), y=round(my, 2), r=.5)); add_circle(mx, my, .45)
    # the Sunken Choir: statue ring around the abyss pit
    for k in range(8):
        a = k * math.pi / 4 + .2; sx = PLAZA['cx'] + 6.4 * math.cos(a); sy = PLAZA['cy'] + 6.4 * math.sin(a)
        objs.append(dict(type='statue', variant=k % 2, x=round(sx, 2), y=round(sy, 2), r=.55)); add_circle(sx, sy, .5)
    blocked |= ((gx - PLAZA['cx']) ** 2 + (gy - PLAZA['cy']) ** 2) < 2.3 ** 2     # the pit itself
    # Widow's Hollow: graves + wraiths
    for k in range(11):
        a = rng.uniform(0, 6.28); r = rng.uniform(1, GRAVE['r'] - 1)
        gxx, gyy = GRAVE['cx'] + math.cos(a) * r, GRAVE['cy'] + math.sin(a) * r
        if free(gxx, gyy, .6, .4): objs.append(dict(type='grave', variant=int(rng.randint(2)), x=round(gxx, 2), y=round(gyy, 2), r=0))
    def spawn_at(t, x, y):
        enemies.append(dict(type=t, x=round(x, 2), y=round(y, 2)))
    for k in range(5):                                        # wraiths haunting the hollow
        a = rng.uniform(0, 6.28); r = rng.uniform(1.5, GRAVE['r'] - 1)
        spawn_at('wraith', GRAVE['cx'] + math.cos(a) * r, GRAVE['cy'] + math.sin(a) * r)
    for k in range(3):                                        # choristers guarding the plaza
        a = k * 2.09 + .5; spawn_at('wraith', PLAZA['cx'] + 4.4 * math.cos(a), PLAZA['cy'] + 4.4 * math.sin(a))
    enemies.append(dict(type='herald', x=PLAZA['cx'], y=PLAZA['cy']))            # the boss over the pit
    objs.sort(key=lambda o: (o['x'] + o['y']))
    return objs, enemies, blocked

# ------------------------------------------------------------------ ground bake
def load(n): return np.asarray(Image.open(os.path.join(ASSETS, 'textures', n + '.png')).convert('RGB'), np.float64) / 255
def tex_s(t, u, v):
    h, w = t.shape[:2]; x = u * w - .5; y = v * h - .5; x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    return t[y0 % h, x0 % w] * (1 - fx) * (1 - fy) + t[y0 % h, (x0 + 1) % w] * fx * (1 - fy) + t[(y0 + 1) % h, x0 % w] * (1 - fx) * fy + t[(y0 + 1) % h, (x0 + 1) % w] * fx * fy

def ground_chunks(objs, out):
    mud, moss = load('ground_mud'), load('ground_moss'); plaza_t = load('plaza_stone')
    os.makedirs(out, exist_ok=True)
    shade = np.ones((G, G)); gx, gy = np.meshgrid((np.arange(G) + .5) / RES, (np.arange(G) + .5) / RES)
    glow = np.zeros((G, G)); goldglow = np.zeros((G, G))
    for o in objs:
        if o['type'] in ('willow',): shade -= .55 * np.exp(-((gx - o['x']) ** 2 + (gy - o['y']) ** 2) / (2 * 2.1 ** 2))
        elif o['type'] == 'deadtree': shade -= .28 * np.exp(-((gx - o['x']) ** 2 + (gy - o['y']) ** 2) / (2 * 1.3 ** 2))
        elif o['type'].startswith('ruin'): shade -= .2 * np.exp(-((gx - o['x']) ** 2 + (gy - o['y']) ** 2) / (2 * 2.2 ** 2)); glow += np.exp(-((gx - o['x']) ** 2 + (gy - o['y']) ** 2) / (2 * 3.4 ** 2))
        elif o['type'] == 'sigil': glow += .9 * np.exp(-((gx - o['x']) ** 2 + (gy - o['y']) ** 2) / (2 * 2.2 ** 2))
        elif o['type'] == 'menhir': goldglow += .8 * np.exp(-((gx - o['x']) ** 2 + (gy - o['y']) ** 2) / (2 * 1.5 ** 2))
        elif o['type'] == 'shrine': goldglow += .7 * np.exp(-((gx - o['x']) ** 2 + (gy - o['y']) ** 2) / (2 * 1.8 ** 2))
    shade = np.clip(shade, .22, 1)
    # path network: grove -> avenue -> plaza, and a spur to the graveyard hollow
    paths = [[START, (26, 44), (28, 38), (32, 33), (37, 28), (42, 23), (46, 19)],
             [(28, 44), (22, 44), (16, 43), (12, 42)]]
    pw = np.zeros((G, G))
    for pts in paths:
        pts = np.array(pts, float); tt = np.linspace(0, 1, 200)
        sp = np.stack([np.interp(tt * (len(pts) - 1), np.arange(len(pts)), pts[:, k]) for k in range(2)], 1)
        for (px, py) in sp[::2]: pw = np.maximum(pw, np.exp(-((gx - px) ** 2 + (gy - py) ** 2) / (2 * .9 ** 2)))
    # plaza stone disc + abyss pit + graveyard soil (world-space masks)
    prad = np.sqrt((gx - PLAZA['cx']) ** 2 + (gy - PLAZA['cy']) ** 2)
    plaza_m = sstep(PLAZA['r'], PLAZA['r'] - 1.6, prad); pit_m = sstep(2.6, 1.6, prad)
    grave_m = sstep(GRAVE['r'], GRAVE['r'] - 2.0, np.sqrt((gx - GRAVE['cx']) ** 2 + (gy - GRAVE['cy']) ** 2))
    goldglow += plaza_m * np.clip(1 - np.abs(prad - 3.2) / 1.4, 0, 1) * .9      # golden crack ring around the pit
    W_, H_ = N * TW, N * TH; nx, ny = (W_ + CH - 1) // CH, (H_ + CH - 1) // CH; made = []; t0 = time.time()
    for cy in range(ny):
        for cx in range(nx):
            px, py = np.meshgrid(np.arange(CH) + cx * CH + .5, np.arange(CH) + cy * CH + .5)
            a = (px - X0) / (TW / 2); b = py / (TH / 2); x = (a + b) / 2; y = (b - a) / 2
            inside = (x > -3) & (x < N + 3) & (y > -3) & (y < N + 3)
            if not inside.any(): continue
            xc = np.clip(x, 0, N - .01); yc = np.clip(y, 0, N - .01)
            n0 = bil(NZ[0], xc, yc); n1 = bil(NZ[1], xc, yc); n2 = bil(NZ[2], xc, yc); d = pond_depth(xc, yc)
            mw = sstep(.46, .62, n0 * .7 + n1 * .3 + .08 * (n2 - .5)); wet = sstep(-.55, .08, d); path = bil(pw, xc, yc)
            mw = mw * (1 - path * .9) * (1 - wet * .75)
            a1 = tex_s(mud, xc / 6.0, yc / 6.0); a2 = tex_s(mud, (xc * .83 + yc * .55) / 2.7 + .37, (-xc * .55 + yc * .83) / 2.7 + .11)
            b1 = tex_s(moss, xc / 5.5 + .2, yc / 5.5 + .6); b2 = tex_s(moss, (xc * .83 + yc * .55) / 2.5, (-xc * .55 + yc * .83) / 2.5)
            mm = (a1 * .6 + a2 * .4); ms = (b1 * .6 + b2 * .4)
            col = mm * (1 - mw[..., None]) + ms * mw[..., None]
            col = col * (1 + .5 * path[..., None] * np.array([.35, .25, .1])) * np.array([1.0, .97, .92])
            gray = col.mean(2, keepdims=True); col = gray + (col - gray) * .74                       # muted, moody palette
            col = col * np.array([.86, .93, 1.0]) * 1.05
            pl = bil(plaza_m, xc, yc); pt = bil(pit_m, xc, yc); gv = bil(grave_m, xc, yc)
            if plaza_t is not None:
                pst = tex_s(plaza_t, xc / 4.0, yc / 4.0)
                col = col * (1 - pl[..., None]) + pst * pl[..., None] * np.array([1.0, .96, .9])
            col = col * (1 - gv[..., None] * .6) + gv[..., None] * .6 * np.array([.16, .13, .15])
            col = col * (1 - pt[..., None]) + pt[..., None] * np.array([.02, .015, .03])
            col = col * (1 - .5 * wet[..., None]) * (1 - .0) + wet[..., None] * np.array([.0, .02, .03])
            bed = sstep(-.05, .5, d); col = col * (1 - bed[..., None]) + np.array([.03, .06, .06]) * bed[..., None]
            sh = bil(shade, xc, yc); col = col * (.4 + .6 * sh[..., None]) * (.9 + .2 * n2[..., None])
            gl = bil(np.clip(glow, 0, 1.5), xc, yc); col = col + gl[..., None] * np.array([.20, .015, .045]) * (.6 + .6 * n1[..., None])
            gg = bil(np.clip(goldglow, 0, 1.5), xc, yc); col = col + gg[..., None] * np.array([.22, .15, .05]) * (.6 + .6 * n1[..., None])
            edge = np.clip(np.minimum(np.minimum(x, y), np.minimum(N - x, N - y)) / 7 + .05, 0, 1)
            col = col * (.32 + .68 * edge[..., None] ** .8)
            col = np.where(inside[..., None], col, np.array([.03, .035, .045])); col = np.clip(col, 0, 1)
            if (col.mean(2) < .045).all() and not inside.any(): continue
            Image.fromarray((col * 255).astype(np.uint8)).save(os.path.join(out, 'ground_%d_%d.jpg' % (cx, cy)), quality=90); made.append((cx, cy))
        print('ground row', cy, round(time.time() - t0, 1), flush=True)
    return dict(chunk=CH, nx=nx, ny=ny, files=made, width=W_, height=H_, x0=X0)

# ------------------------------------------------------------------ animated water
def water(out):
    meta = []; rng = np.random.RandomState(5)
    for i, p in enumerate(PONDS):
        R = max(p['rx'], p['ry']) + 1.3; sx0 = X0 + (p['cx'] - p['cy']) * TW / 2; sy0 = (p['cx'] + p['cy']) * TH / 2
        bw, bh = int(R * 2 * TW / math.sqrt(2) * 1.0) + 8, int(R * 2 * TH / math.sqrt(2) * 1.0) + 8; bw += bw % 2; bh += bh % 2
        px, py = np.meshgrid(np.arange(bw) + .5 - bw / 2, np.arange(bh) + .5 - bh / 2); a = px / (TW / 2); b = (py) / (TH / 2) + 0
        x = p['cx'] + (a + b) / 2; y = p['cy'] + (b - a) / 2
        d = pond_depth(np.clip(x, 0, N - .01), np.clip(y, 0, N - .01), p)
        alpha = sstep(.0, .10, d) * .93; shore = np.exp(-((d - .02) / .05) ** 2)
        rr = np.random.RandomState(40 + i); pads = np.zeros_like(d); pad_c = np.zeros(d.shape + (3,))
        for k in range(int(8 + p['rx'] * 3)):
            ang = rr.uniform(0, 6.28); rad = rr.uniform(0, .7) * min(p['rx'], p['ry']); lx = p['cx'] + math.cos(ang) * rad; ly = p['cy'] + math.sin(ang) * rad; sz = rr.uniform(.22, .45)
            q = ((x - lx) ** 2 + (y - ly) ** 2) / sz ** 2; notch = (np.abs(np.arctan2(y - ly, x - lx) - rr.uniform(0, 6)) < .22)
            m = (q < 1) & ~notch & (d > .2); pads = np.maximum(pads, m); pad_c[m] = np.array([.12, .26, .11])[None] * rr.uniform(.8, 1.3) * (1 + .5 * (1 - q[m]))[:, None]
        frames = []
        for f in range(8):
            ph = 2 * math.pi * f / 8; hx = np.zeros_like(x); hy = np.zeros_like(x)
            for (kx, ky, w, amp, p0) in [(2.3, 1.1, 1, .035, 0), (-1.7, 2.9, 2, .02, 1.3), (3.9, -2.2, 1, .014, 2.1), (.9, -3.4, 3, .01, .4), (5.4, 4.1, 2, .006, 3.3)]:
                c = amp * np.cos(kx * x + ky * y - w * ph + p0) * 1.0; hx += -kx * c * 1; hy += -ky * c * 1
            nvec = np.stack([-hx * 3.2, -hy * 3.2, np.ones_like(hx)], -1); nvec /= np.linalg.norm(nvec, axis=-1, keepdims=True)
            V = CAMV; ndv = np.clip(nvec @ V, 0, 1); F = .03 + .97 * (1 - ndv) ** 4
            refl = 2 * ndv[..., None] * nvec - V; el = refl[..., 2]
            sky = np.array([.06, .10, .16]) * (1 - el[..., None]) + np.array([.34, .22, .44]) * np.clip(el[..., None], 0, 1) + np.array([.10, .20, .20]) * np.clip(1 - np.abs(el[..., None] - .3) * 4, 0, 1)
            moon = nrm(np.array([-.45, .25, .5])); mg = np.clip(refl @ moon, 0, 1); sky = sky + (mg ** 90)[..., None] * np.array([1.4, .12, .14]) + (mg ** 14)[..., None] * np.array([.35, .04, .06])
            deep = np.array([.015, .055, .06]) * (1 + .5 * (1 - np.clip(d, 0, 1)))[..., None] + np.array([.05, .09, .05]) * np.exp(-np.clip(d, 0, 1) * 7)[..., None]
            col = deep * (1 - F[..., None]) + sky * F[..., None]
            Hh = nrm(CAMV + np.array([-.45, .5, .6])); sp = np.clip(nvec @ Hh, 0, 1) ** 120; col = col + sp[..., None] * np.array([1.0, .85, .7]) * .6
            col = col + shore[..., None] * np.array([.05, .08, .06])
            col = col * (1 - pads[..., None]) + pad_c * pads[..., None] * (.8 + .1 * np.cos(ph + x * 3))[..., None]
            al = np.maximum(alpha, pads * alpha.clip(.0, 1)); col = np.clip(col, 0, 1)
            frames.append(np.concatenate([col, al[..., None]], -1))
        strip = np.concatenate(frames, 1); Image.fromarray((strip * 255 + .5).astype(np.uint8), 'RGBA').save(os.path.join(out, 'water_%d.png' % i), optimize=True)
        meta.append(dict(file='water_%d.png' % i, frames=8, w=bw, h=bh, sx=sx0, sy=sy0, fps=6)); print('water', i, bw, bh, flush=True)
    return meta

if __name__ == '__main__':
    ASSETS = sys.argv[1]; out = os.path.join(ASSETS, 'world'); os.makedirs(out, exist_ok=True)
    objs, enemies, blocked = layout()
    Image.fromarray((~blocked * 255).astype(np.uint8)).save(os.path.join(out, 'walkable.png'))
    meta = dict(size=N, res=RES, tile=[TW, TH], x0=X0, start=START, objects=objs, enemies=enemies, ponds=PONDS, areas=AREAS, shrines=SHRINES, plaza=PLAZA)
    meta['ground'] = ground_chunks(objs, out); meta['water'] = water(out)
    json.dump(meta, open(os.path.join(out, 'map.json'), 'w'))
    print('map built:', len(objs), 'objects', len(enemies), 'enemies')
