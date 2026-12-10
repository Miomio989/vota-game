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
        (70, 'sponge', 22, [(160, 156, 140), (50, 48, 46)], .3, (8, 26), H(0, 6.28), 1, '')], 41)}
    for k, (base, passes, seed) in P.items():
        if only and k not in only: continue
        import time; t = time.time(); rc = paint(k, base, passes, seed, out_dir, apd); print(k, rc, round(time.time() - t, 1), flush=True)
if __name__ == '__main__':
    textures(sys.argv[2], sys.argv[1], sys.argv[3:] or None)
