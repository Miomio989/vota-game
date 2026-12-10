"""Paints the environment textures with APainty (https://github.com/Miomio989/APainty): digital-oil / flat-oil / sponge /
splatter / fur brushwork emitted as stroke scripts, wrapped across the canvas edges so the result tiles seamlessly.
Usage: python paint_textures.py <apainty_dir> <out_dir>"""
import sys, os, subprocess, math, random, colorsys
SZ = 512
def hexc(c): return '#%02x%02x%02x' % tuple(max(0, min(255, int(v))) for v in c)
def vary(c, rnd, dv=.12, dh=.03, ds=.1):
    h, l, s = colorsys.rgb_to_hls(*[x / 255 for x in c])
    h = (h + rnd.uniform(-dh, dh)) % 1; l = max(0, min(1, l + rnd.uniform(-dv, dv))); s = max(0, min(1, s + rnd.uniform(-ds, ds)))
    return [x * 255 for x in colorsys.hls_to_rgb(h, l, s)]
def wrap_strokes(pts, r):
    """emit the stroke plus wrapped copies when it nears the border (seamless tiling)."""
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; out = []
    for dx in (-SZ, 0, SZ):
        for dy in (-SZ, 0, SZ):
            if max(xs) + dx < -r or min(xs) + dx > SZ + r or max(ys) + dy < -r or min(ys) + dy > SZ + r: continue
            out.append(' '.join('%d,%d' % (x + dx, y + dy) for x, y in pts))
    return out
def stroke(lines, pts, brush, size, color, opacity=1.0, extra=''):
    for p in wrap_strokes(pts, size):
        lines.append('stroke pts="%s" brush=%s size=%d color=%s opacity=%.2f %s' % (p, brush, size, hexc(color), opacity, extra))

def paint(name, base, passes, seed, out_dir, apd):
    rnd = random.Random(seed); L = ['new %dx%d bg=%s force=1' % (SZ, SZ, hexc(base)), 'layer new name=paint']
    for (n, brush, sz, pal, op, length, ang, curve, extra) in passes:
        for i in range(n):
            x, y = rnd.uniform(0, SZ), rnd.uniform(0, SZ); a = ang(rnd); c = vary(rnd.choice(pal), rnd)
            pts = []; ln = rnd.uniform(*length)
            for k in range(4):
                t = k / 3; ca = a + curve * rnd.uniform(-1, 1) * t
                pts.append((x + math.cos(ca) * ln * t, y + math.sin(ca) * ln * t))
            stroke(L, pts, brush, int(sz * rnd.uniform(.6, 1.4)), c, op * rnd.uniform(.7, 1.0), extra)
    new_cmd = L.pop(0).split(); L.append('export %s' % os.path.join(out_dir, name + '.png'))
    path = os.path.join(out_dir, '..', '..', 'tools', 'paint', name + '.apt'); os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'w').write('\n'.join(L) + '\n')
    env = dict(os.environ, APAINTY_PROJECT='/tmp/apt_' + name)
    subprocess.run(['node', os.path.join(apd, 'bin', 'apainty.js')] + new_cmd, capture_output=True, text=True, env=env, timeout=120)
    r = subprocess.run(['node', os.path.join(apd, 'bin', 'apainty.js'), 'run', path], capture_output=True, text=True, env=env, timeout=900)
    if r.returncode: print(name, 'ERR', r.stdout[-300:], r.stderr[-500:])
    return r.returncode

H = lambda lo, hi: (lambda r: r.uniform(lo, hi))

def scroll_pts(rnd, x, y, a, L):
    """Baroque S-scroll with a spiralled tail, as a pressure-ramped point list."""
    pts = []; n = 26
    for k in range(n):
        t = k / (n - 1)
        if t < .62:                       # S body
            u = t / .62; r = L * u
            px = x + math.cos(a) * r - math.sin(a) * (L * .22 * math.sin(u * math.pi * 2))
            py = y + math.sin(a) * r + math.cos(a) * (L * .22 * math.sin(u * math.pi * 2))
        else:                             # spiral tail
            u = (t - .62) / .38; ang = a + u * 4.6; rad = L * .16 * (1 - u * .8)
            cx = x + math.cos(a) * L - math.sin(a) * 0; cy = y + math.sin(a) * L
            px = cx + math.cos(ang) * rad; py = cy + math.sin(ang) * rad
        pts.append((px, py, round(.35 + .6 * math.sin(min(t * 1.25, 1) * math.pi), 2)))
    return pts

def paint_silk(name, base, seed, out_dir, apd):
    """Ivory silk with hand-placed gold baroque scrollwork + pearl accents (Archonite leotard)."""
    rnd = random.Random(seed); L = ['new %dx%d bg=%s force=1' % (SZ, SZ, hexc(base)), 'layer new name=sheen']
    for i in range(46):                   # soft silk sheen bands
        x, y = rnd.uniform(0, SZ), rnd.uniform(0, SZ); a = rnd.uniform(-.5, .5) + (0 if i % 2 else 1.57)
        pts = [(x + math.cos(a) * t * 260, y + math.sin(a) * t * 260) for t in (0, .33, .66, 1)]
        c = (250, 246, 234) if i % 2 else (214, 204, 184)
        stroke(L, pts, 'oilflat', rnd.randint(30, 60), c, .16)
    L.append('layer new name=scrollwork')
    for i in range(30):                   # paired heraldic scrolls on a diagonal lattice
        gx = (i % 5) * 102 + 51; gy = (i // 5) * 86 + 40
        x = gx + rnd.uniform(-14, 14); y = gy + rnd.uniform(-12, 12)
        a = rnd.uniform(0, 6.28); Ln = rnd.uniform(46, 72)
        gold = vary((188, 142, 58), rnd, .08, .02, .08)
        for sgn in (1, -1):
            pts = scroll_pts(rnd, x, y, a + (0 if sgn > 0 else math.pi), Ln)
            for q in wrap_strokes([(p[0], p[1]) for p in pts], 10):
                pp = ' '.join('%d,%d,%.2f' % (px, py, pr) for (px, py), (_, _, pr) in zip([tuple(map(float, s.split(','))) for s in q.split()], pts))
                L.append('stroke pts="%s" brush=oil size=%d color=%s opacity=%.2f taper=.25,.35' % (pp, rnd.randint(5, 8), hexc(gold), rnd.uniform(.5, .75)))
        for k in range(3):                # pearls at the scroll heart
            px, py = x + rnd.uniform(-9, 9), y + rnd.uniform(-9, 9)
            for dx in (-SZ, 0, SZ):
                for dy in (-SZ, 0, SZ):
                    if -8 < px + dx < SZ + 8 and -8 < py + dy < SZ + 8:
                        L.append('stroke pts="%d,%d %d,%d %d,%d" brush=oilflat size=7 color=#f4eee2 opacity=.85' % (px + dx - 2, py + dy, px + dx, py + dy - 1, px + dx + 2, py + dy))
    L.append('layer new name=threads')
    for i in range(64):                   # fine gold lattice threads
        x, y = rnd.uniform(0, SZ), rnd.uniform(0, SZ); a = (i % 2) * 1.57 + .785
        pts = [(x + math.cos(a) * t * 150, y + math.sin(a) * t * 150) for t in (0, .5, 1)]
        stroke(L, pts, 'oil', 2, (176, 138, 70), .22)
    new_cmd = L.pop(0).split(); L.append('export %s' % os.path.join(out_dir, name + '.png'))
    path = os.path.join(out_dir, '..', '..', 'tools', 'paint', name + '.apt'); os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'w').write('\n'.join(L) + '\n')
    env = dict(os.environ, APAINTY_PROJECT='/tmp/apt_' + name)
    subprocess.run(['node', os.path.join(apd, 'bin', 'apainty.js')] + new_cmd, capture_output=True, text=True, env=env, timeout=120)
    r = subprocess.run(['node', os.path.join(apd, 'bin', 'apainty.js'), 'run', path], capture_output=True, text=True, env=env, timeout=900)
    if r.returncode: print(name, 'ERR', r.stdout[-300:], r.stderr[-500:])
    return r.returncode

def textures(out_dir, apd, only=None):
    P = {
     'ground_mud': ((44, 33, 26), [
        (70, 'oilflat', 46, [(58, 44, 33), (70, 52, 38), (40, 32, 28), (82, 62, 44)], .55, (90, 200), H(-.4, .4), .5, ''),
        (160, 'oil', 20, [(54, 66, 34), (74, 88, 40), (46, 58, 40), (92, 104, 52)], .55, (40, 130), H(-1.2, 1.2), 1.2, ''),
        (34, 'oil', 12, [(104, 78, 44), (116, 62, 38), (96, 58, 36)], .42, (14, 46), H(0, 6.28), 1.2, ''),   # leaf litter
        (70, 'sponge', 22, [(30, 24, 22), (76, 88, 56), (60, 74, 54)], .3, (6, 20), H(0, 6.28), 1, ''),
        (30, 'splatter', 8, [(24, 20, 20), (90, 100, 64)], .4, (4, 10), H(0, 6.28), 1, '')], 11),
     'ground_moss': ((52, 70, 36), [
        (80, 'oilflat', 42, [(40, 58, 36), (52, 72, 40), (34, 50, 40), (62, 82, 46)], .55, (80, 180), H(-.5, .5), .6, ''),
        (240, 'fur', 22, [(66, 98, 52), (82, 112, 58), (56, 88, 54), (104, 124, 66)], .55, (30, 90), H(-2.2, -.9), .5, ''),
        (90, 'oil', 14, [(160, 140, 60), (120, 78, 40), (74, 60, 44)], .55, (16, 50), H(0, 6.28), 1.5, ''),
        (70, 'sponge', 16, [(34, 48, 36), (132, 160, 96)], .3, (6, 20), H(0, 6.28), 1, '')], 23),
     'bark': ((62, 46, 36), [
        (120, 'oilflat', 26, [(78, 58, 44), (96, 74, 56), (58, 42, 34), (112, 90, 70)], .6, (140, 380), H(1.45, 1.7), .12, ''),
        (240, 'oil', 10, [(38, 28, 24), (30, 22, 20), (52, 38, 30)], .65, (60, 220), H(1.5, 1.65), .15, ''),
        (90, 'oil', 8, [(150, 128, 98), (132, 112, 84), (172, 150, 112)], .4, (30, 120), H(1.45, 1.7), .2, ''),
        (80, 'sponge', 20, [(110, 138, 82), (84, 112, 70), (150, 170, 110)], .45, (8, 26), H(0, 6.28), 1, ''),   # lichen
        (60, 'splatter', 8, [(22, 18, 18)], .6, (4, 10), H(0, 6.28), 1, '')], 37),
     'stone_timber': ((88, 84, 78), [
        (80, 'oilflat', 52, [(104, 100, 92), (80, 78, 72), (122, 116, 104), (68, 70, 66)], .6, (60, 160), H(-.3, .3), .4, ''),
        (110, 'oil', 14, [(60, 72, 50), (84, 100, 62), (46, 56, 44)], .5, (20, 80), H(0, 6.28), 1.2, ''),
        (36, 'oil', 5, [(40, 38, 38), (54, 50, 48)], .45, (40, 120), H(-.5, .5), .5, ''),   # cracks / mortar lines
        (70, 'sponge', 22, [(160, 156, 140), (50, 48, 46)], .3, (8, 26), H(0, 6.28), 1, '')], 41),
     'ivory_leather': ((226, 219, 203), [
        (60, 'oilflat', 44, [(238, 232, 218), (214, 205, 186), (228, 218, 198), (206, 196, 178)], .5, (70, 190), H(1.2, 1.9), .3, ''),
        (150, 'sponge', 12, [(200, 190, 170), (240, 236, 224), (188, 178, 158)], .22, (4, 14), H(0, 6.28), 1, ''),
        (46, 'oil', 3, [(172, 158, 132), (196, 184, 160)], .3, (30, 90), H(-.35, .35), .8, ''),   # creases
        (40, 'splatter', 4, [(150, 136, 112)], .25, (2, 6), H(0, 6.28), 1, '')], 53),
     'marble_shrine': ((212, 208, 198), [
        (70, 'oilflat', 52, [(228, 226, 216), (196, 194, 186), (238, 236, 228), (182, 184, 178)], .55, (70, 200), H(-.4, .4), .5, ''),
        (44, 'oil', 4, [(120, 126, 120), (96, 104, 100), (140, 144, 138)], .4, (90, 260), H(0, 6.28), 1.6, ''),   # veins
        (60, 'sponge', 20, [(104, 148, 138), (88, 132, 124), (150, 178, 164)], .26, (6, 24), H(0, 6.28), 1, ''),  # verdigris patina
        (36, 'splatter', 6, [(70, 78, 74), (160, 150, 120)], .35, (3, 9), H(0, 6.28), 1, '')], 61),
     'plaza_stone': ((92, 88, 84), [
        (80, 'oilflat', 50, [(108, 104, 98), (80, 78, 74), (120, 114, 106), (66, 66, 64)], .6, (60, 170), H(-.3, .3), .4, ''),
        (90, 'oil', 10, [(46, 44, 44), (36, 36, 38)], .5, (50, 160), H(0, 6.28), 1.1, ''),   # cracks
        (60, 'sponge', 18, [(64, 84, 70), (94, 108, 84)], .3, (6, 22), H(0, 6.28), 1, ''),
        (26, 'splatter', 5, [(196, 152, 64)], .3, (2, 6), H(0, 6.28), 1, '')], 71)}   # gold flecks
    for k, (base, passes, seed) in P.items():
        if only and k not in only: continue
        import time; t = time.time(); rc = paint(k, base, passes, seed, out_dir, apd); print(k, rc, round(time.time() - t, 1), flush=True)
    if not only or 'leotard_silk' in only:
        import time; t = time.time(); rc = paint_silk('leotard_silk', (236, 230, 214), 83, out_dir, apd); print('leotard_silk', rc, round(time.time() - t, 1), flush=True)
if __name__ == '__main__':
    textures(sys.argv[2], sys.argv[1], sys.argv[3:] or None)
