"""UI asset generator: embossed bronze/gold metalwork lit from a height field (not flat vector fills).
Orb frames (HP 'Vitae' / MP 'Faith'), liquid textures, skill-bar plate with Greek-key meander, slot rings, icons, bars, cursor."""
import sys, os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from mbse3d import tfbm, _box_blur, ramp

def blur(a, r): return _box_blur(_box_blur(_box_blur(a, r), r), r) if r >= 1 else a
def sstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def metal(h, mask, scale=1.0, tone=0.0, patina=0.5, spec=1.0, seed=1):
    """Light a height field h (0..1, larger = higher) -> RGBA bronze/gold. Light from the upper-left."""
    gy, gx = np.gradient(h * scale * 14)
    nx, ny, nz = -gx, -gy, np.ones_like(h); l = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2); nx, ny, nz = nx / l, ny / l, nz / l
    L = np.array([-.55, -.6, .58]); L /= np.linalg.norm(L)
    ndl = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    hv = L + np.array([0, 0, 1.0]); hv /= np.linalg.norm(hv); sp = np.clip(nx * hv[0] + ny * hv[1] + nz * hv[2], 0, 1) ** 36 * spec
    cav = np.clip((blur(h, 4) - h) * 5, 0, 1); n = tfbm(h.shape[1], h.shape[0], (24, 24), 4, seed)
    t = np.clip(ndl * .95 + .05, 0, 1) * (1 - .45 * cav) * (.9 + .2 * n) + tone
    col = ramp(t ** .85, [(0, (.04, .025, .02)), (.30, (.26, .14, .06)), (.55, (.62, .40, .15)), (.8, (.95, .72, .30)), (1.0, (1., .93, .65))])
    pat = (cav * patina * (n > .45))[..., None]; col = col * (1 - pat * .55) + np.array([.05, .16, .13]) * pat * .55
    col = col + sp[..., None] * np.array([1., .9, .6]) * .7
    return np.dstack([np.clip(col, 0, 1), mask])

def ring_height(S, r0, r1, bead_n=0, tick_n=0, bead_r=0):
    ys, xs = np.mgrid[0:S, 0:S] + .5; cx = cy = S / 2; dx, dy = xs - cx, ys - cy; r = np.hypot(dx, dy); a = np.arctan2(dy, dx)
    t = np.clip((r - r0) / (r1 - r0), 0, 1); prof = np.sin(t * math.pi) ** .7                       # domed cross-section
    h = prof * (r >= r0) * (r <= r1)
    if bead_n: h = h + .35 * (np.cos(a * bead_n) * .5 + .5) ** 2 * prof * (r > r0 + (r1 - r0) * .25) * (r < r1 - (r1 - r0) * .1)
    if tick_n: h = h - .22 * (np.cos(a * tick_n) > .9) * ((r > r0 + 3) & (r < r0 + 9))
    return h, r, a

def orb_frame(path, gem, S=272, inner=88):
    h1, r, a = ring_height(S, inner, inner + 30, bead_n=28)
    h2, _, _ = ring_height(S, inner - 7, inner + 1, tick_n=72)          # inner engraved lip with astrolabe ticks
    h3, _, _ = ring_height(S, inner + 30, inner + 38)
    h = np.maximum(np.maximum(h1 * .95, h2 * 1.1), h3 * .8) + .0
    ys, xs = np.mgrid[0:S, 0:S] + .5; cx = cy = S / 2
    # gems at N/E/S/W and palmette fans at the diagonals
    gem_alpha = np.zeros((S, S)); gc = np.zeros((S, S, 3))
    for k in range(4):
        ang = k * math.pi / 2 + math.pi / 4 * 0; gx_, gy_ = cx + math.cos(ang) * (inner + 15), cy + math.sin(ang) * (inner + 15)
        d = np.hypot(xs - gx_, ys - gy_); m = d < 11; dome = np.sqrt(np.clip(1 - (d / 11) ** 2, 0, 1)); h = np.where(d < 14, np.maximum(h, .55 + .2 * (d < 12)), h)
        gem_alpha = np.maximum(gem_alpha, m * 1.0); gc[m] = np.array(gem) * (.35 + .9 * dome[m][:, None]) + (dome[m][:, None] ** 14) * .6
    for k in range(4):
        ang = k * math.pi / 2 + math.pi / 4; px_, py_ = cx + math.cos(ang) * (inner + 20), cy + math.sin(ang) * (inner + 20)
        for j in range(-3, 4):
            ang2 = ang + j * .17; ex, ey = cx + math.cos(ang2) * (inner + 20 + 14 - abs(j) * 2), cy + math.sin(ang2) * (inner + 20 + 14 - abs(j) * 2)
            for tt in np.linspace(0, 1, 18):
                qx, qy = px_ + (ex - px_) * tt, py_ + (ey - py_) * tt; d = np.hypot(xs - qx, ys - qy); h = np.maximum(h, np.clip(1 - d / (3.2 - tt * 1.4), 0, 1) * .9)
    mask = (blur((h > .02).astype(float), 1) > .5).astype(float)
    img = metal(blur(h, 1), mask, scale=1.0, patina=.7, seed=3)
    img[..., :3] = img[..., :3] * (1 - gem_alpha[..., None]) + gc * gem_alpha[..., None]
    # soft drop shadow underneath
    sh = blur(mask, 6); out = np.zeros((S + 0, S, 4)); out[..., :3] = 0; out[..., 3] = sh * .55
    out = out * (1 - img[..., 3:4]) + img * img[..., 3:4] * 1.0; out[..., 3] = np.clip(out[..., 3] + 0, 0, 1)
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGBA').save(path)

def liquid(path, base, hi, S=184, seed=2):
    ys, xs = np.mgrid[0:S, 0:S] / S; n = tfbm(S, S, (3, 3), 5, seed); n2 = tfbm(S, S, (6, 2), 4, seed + 3)
    r = np.hypot(xs - .5, ys - .5) * 2; shade = np.clip(1 - r ** 2, 0, 1)
    swirl = .5 + .5 * np.sin((ys * 7 + n * 5) * 3.2 + xs * 3)
    t = np.clip(.25 + .5 * shade + .28 * (n - .5) + .12 * swirl * shade + .30 * np.clip(1 - (ys + .15), 0, 1) * 0 + .18 * (ys > .0) * 0, 0, 1)
    col = np.array(base)[None, None] * (.4 + .9 * t[..., None]) + np.array(hi)[None, None] * (np.clip(t - .62, 0, 1) * 1.6)[..., None]
    col = col * (.78 + .5 * (1 - ys)[..., None] * .35 + .2)
    mask = (r < 1.0).astype(float); Image.fromarray((np.dstack([np.clip(col, 0, 1), mask]) * 255).astype(np.uint8), 'RGBA').save(path)

def glass(path, S=184):
    ys, xs = np.mgrid[0:S, 0:S] + .5; c = S / 2; r = np.hypot(xs - c, ys - c) / c
    hl = np.exp(-(((xs - c * .62) / (c * .36)) ** 2 + ((ys - c * .42) / (c * .20)) ** 2)) * .75 * (r < .95)     # upper-left glint
    hl2 = np.exp(-(((xs - c * 1.28) / (c * .12)) ** 2 + ((ys - c * 1.45) / (c * .10)) ** 2)) * .35
    rim = sstep(.82, 1.0, r) * (r < 1.0) * .5; fres = sstep(.55, 1.0, r) * (r < 1.0) * .3
    a = np.clip(hl + hl2 + rim * .0, 0, 1); col = np.ones((S, S, 3)); out = np.dstack([col, np.clip(a, 0, .9)])
    # dark inner shadow for depth
    out2 = np.zeros((S, S, 4)); out2[..., 3] = fres * .85 * (r < 1); out2[..., :3] = [.0, .0, .02]
    res = out2 * (1 - out[..., 3:4]) + out * out[..., 3:4]; res[..., 3] = np.clip(out[..., 3] + out2[..., 3] * (1 - out[..., 3]), 0, 1)
    Image.fromarray((np.clip(res, 0, 1) * 255).astype(np.uint8), 'RGBA').save(path)

def meander(h, x0, x1, y, size, thick):
    """Greek key (meander) emboss strip."""
    pat = Image.new('L', (h.shape[1], h.shape[0]), 0); d = ImageDraw.Draw(pat); x = x0
    while x + size <= x1:
        s = size; pts = [(x, y + s), (x, y), (x + s, y), (x + s, y + s * .72), (x + s * .28, y + s * .72), (x + s * .28, y + s * .36), (x + s * .62, y + s * .36)]
        d.line(pts, fill=255, width=thick, joint='curve'); x += s * 1.25
    return np.asarray(pat, np.float64) / 255

def bar_plate(path, stone, W=640, Hh=112, nslots=5):
    ys, xs = np.mgrid[0:Hh, 0:W] + .5
    # shape: a long plate whose ends arch up Romanesque-style
    arch = (np.cos(np.clip((xs - W / 2) / (W / 2), -1, 1) * math.pi) * .5 + .5) ** 2.2 * 0
    top = 22 + 6 * np.sin(xs / W * math.pi) * 0 + 16 * (1 - sstep(0, 70, xs)) + 16 * (1 - sstep(0, 70, W - xs))
    mask = ((ys > top) & (ys < Hh - 6) & (xs > 6) & (xs < W - 6)).astype(float)
    # rounded ends
    mask = np.minimum(mask, (np.hypot(np.maximum(0, 40 - xs), (ys - Hh / 2) * .5) < 34).astype(float) + (xs > 40)); mask = np.minimum(mask, (np.hypot(np.maximum(0, xs - (W - 40)), (ys - Hh / 2) * .5) < 34).astype(float) + (xs < W - 40))
    h = blur(mask, 2) * .55; edge = blur(mask, 5); h = h + (1 - np.abs(edge - .5) * 2).clip(0, 1) * .3 * (mask > 0)
    h = np.where(mask > 0, h + .12, 0)
    h = np.maximum(h, meander(h, 90, W - 90, 30, 13, 3) * .8)
    # slots
    sl_c = []; gap = (W - 260) / (nslots - 1)
    for k in range(nslots):
        cx = 130 + k * gap; cy = 66; sl_c.append(cx)
        d = np.hypot(xs - cx, ys - cy); h = np.where(d < 27, .05 + .0 * d, h); ring = np.sin(np.clip((d - 27) / 8, 0, 1) * math.pi) * (d > 27) * (d < 35); h = np.maximum(h, ring * .95)
    plate = metal(blur(h, 1), mask, scale=.9, patina=.55, seed=9)
    st = np.asarray(Image.fromarray((stone * 255).astype(np.uint8)).resize((W, Hh)), np.float64) / 255 * .55 * np.array([.8, .72, .7])
    inside = (mask > 0) & (h < .2)
    plate[..., :3] = np.where(inside[..., None], st * .8 + np.array([.05, .02, .03]), plate[..., :3])
    for cx in sl_c:
        d = np.hypot(xs - cx, ys - 66); m = d < 27; plate[..., :3][m] = np.array([.025, .02, .03]) * (1 + (d[m] / 27) ** 3 * 2)[:, None]
    sh = blur(mask, 7); out = np.zeros((Hh, W, 4)); out[..., 3] = sh * .5
    out = out * (1 - plate[..., 3:4]) + plate * plate[..., 3:4]; out[..., 3] = np.maximum(out[..., 3], 0)
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGBA').save(path); return sl_c

def icon_spear(path, S=52):
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for rr, al in ((20, 40), (14, 70), (9, 100)): d.ellipse([S / 2 - rr, S / 2 - rr, S / 2 + rr, S / 2 + rr], fill=(255, 190, 80, al))
    d.line([(8, S - 8), (S - 14, 14)], fill=(110, 70, 35, 255), width=3); d.line([(8, S - 8), (S - 14, 14)], fill=(190, 140, 70, 255), width=1)
    d.polygon([(S - 10, 8), (S - 18, 12), (S - 14, 20), (S - 16, 16)], fill=(255, 226, 140, 255)); d.polygon([(S - 8, 6), (S - 19, 11), (S - 13, 21)], fill=(255, 216, 120, 255), outline=(120, 70, 20, 255))
    for k in range(3): d.line([(S - 4 - k * 5, 24 + k * 6), (S - 14 - k * 5, 30 + k * 6)], fill=(255, 240, 200, 120 - k * 30), width=1)
    im = im.filter(ImageFilter.GaussianBlur(.5)); im.save(path)

def enemy_bar(path_f, path_fill, W=96, H=12):
    ys, xs = np.mgrid[0:H, 0:W] + .5; mask = ((xs > 2) & (xs < W - 2) & (ys > 1) & (ys < H - 1)).astype(float)
    h = blur(mask, 1) * .5 + np.clip(1 - np.hypot((xs - W / 2) / (W / 2), (ys - H / 2) / (H / 2)) ** 8, 0, 1) * 0
    fr = metal(blur(h, 1), mask, patina=.3); inner = ((xs > 5) & (xs < W - 5) & (ys > 3) & (ys < H - 3))
    fr[..., :3] = np.where(inner[..., None], np.array([.04, .02, .03]), fr[..., :3]); fr[..., 3] = np.where(inner, .92, fr[..., 3])
    Image.fromarray((np.clip(fr, 0, 1) * 255).astype(np.uint8), 'RGBA').save(path_f)
    f = np.zeros((H - 6, W - 10, 4)); yy = np.linspace(0, 1, H - 6)[:, None]; f[..., 0] = .8 - .35 * yy; f[..., 1] = .06 + .05 * yy; f[..., 2] = .08; f[..., 0] += .35 * np.exp(-((yy - .2) / .15) ** 2); f[..., 3] = 1
    Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8), 'RGBA').save(path_fill)

def cursor(path, S=32):
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    pts = [(2, 2), (2, 24), (8, 18), (13, 29), (17, 27), (12, 17), (21, 17)]
    d.polygon([(x + 1, y + 1) for x, y in pts], fill=(0, 0, 0, 120)); d.polygon(pts, fill=(236, 190, 90, 255), outline=(60, 30, 10, 255))
    d.line([(4, 6), (4, 19)], fill=(255, 240, 190, 255), width=1); im.save(path)

if __name__ == '__main__':
    out = os.path.join(sys.argv[1], 'ui'); os.makedirs(out, exist_ok=True)
    stone = np.asarray(Image.open(os.path.join(sys.argv[1], 'textures', 'stone_timber.png')).convert('RGB'), np.float64) / 255
    orb_frame(os.path.join(out, 'orb_frame_hp.png'), (.9, .08, .1)); orb_frame(os.path.join(out, 'orb_frame_mp.png'), (.1, .45, 1.0))
    liquid(os.path.join(out, 'liquid_hp.png'), (.85, .05, .07), (1., .5, .3), seed=2); liquid(os.path.join(out, 'liquid_mp.png'), (.12, .32, .85), (.7, .9, 1.), seed=5)
    glass(os.path.join(out, 'orb_glass.png')); slots = bar_plate(os.path.join(out, 'bar_plate.png'), stone)
    icon_spear(os.path.join(out, 'icon_spear.png')); enemy_bar(os.path.join(out, 'enemy_bar.png'), os.path.join(out, 'enemy_bar_fill.png')); cursor(os.path.join(out, 'cursor.png'))
    import json; json.dump(dict(slots=slots), open(os.path.join(out, 'ui.json'), 'w'))
    print('ui done')
