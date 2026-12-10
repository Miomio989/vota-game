"""Archonite (player hero) - 3D model, rig, physics and materials.  v0.00.00.3 remake.
Design follows concept-key-art plates 4/5: ivory silk LEOTARD (one piece, high-cut leg line,
gold baroque scrollwork, meander belt), ivory thigh-high heeled boots with gold straps,
openwork gold mantle + crimson chlamys, champagne-blonde hair, meander diadem, pearls.
Model space: +X forward, +Y left, +Z up, metres. Standing height ~1.74 m (with heeled boots)."""
import numpy as np, math, os
from PIL import Image, ImageDraw, ImageFilter
from mbse3d import *

# ----------------------------------------------------------------- skeleton (rest pose)
def _v(*a): return np.array(a, float)
J = dict(pelvis=_v(0, 0, .98), spine=_v(0, 0, 1.10), chest=_v(0, 0, 1.25), head=_v(0, 0, 1.50))
def hip(s): return _v(0, s * .085, .97)
def knee(s): return _v(.015, s * .085, .53)
def ankle(s): return _v(0, s * .085, .15)
def toe(s): return _v(.19, s * .085, .03)
def shoulder(s): return _v(0, s * .18, 1.40)
def elbow(s): return _v(0, s * .215, 1.12)
def wrist(s): return _v(0, s * .235, .87)
L1_LEG, L2_LEG = np.linalg.norm(knee(1) - hip(1)), np.linalg.norm(ankle(1) - knee(1))
L1_ARM, L2_ARM = np.linalg.norm(elbow(1) - shoulder(1)), np.linalg.norm(wrist(1) - elbow(1))
B_PELVIS, B_SPINE, B_CHEST, B_HEAD = 0, 1, 2, 3
def bid(kind, s):   # kind: thigh shin foot uarm farm hand ; s=+1 left, -1 right
    base = {'thigh': 4, 'shin': 5, 'foot': 6, 'uarm': 10, 'farm': 11, 'hand': 12}[kind]
    return base + (0 if s > 0 else 3)
BSEG = [None] * 16
BSEG[0] = (_v(0, 0, .93), _v(0, 0, 1.10)); BSEG[1] = (_v(0, 0, 1.10), _v(0, 0, 1.26)); BSEG[2] = (_v(0, 0, 1.26), _v(0, 0, 1.46)); BSEG[3] = (_v(0, 0, 1.50), _v(0, 0, 1.74))
for s in (1, -1):
    BSEG[bid('thigh', s)] = (hip(s), knee(s)); BSEG[bid('shin', s)] = (knee(s), ankle(s)); BSEG[bid('foot', s)] = (ankle(s), toe(s))
    BSEG[bid('uarm', s)] = (shoulder(s), elbow(s)); BSEG[bid('farm', s)] = (elbow(s), wrist(s)); BSEG[bid('hand', s)] = (wrist(s), wrist(s) + _v(0, 0, -.1))
HAND_REST = lambda s: frame(wrist(s), (0, 0, -1), (1, 0, 0))

# ----------------------------------------------------------------- palette & materials
SKIN = np.array([.97, .79, .67]); IVORY = np.array([.96, .94, .88]); GOLD = np.array([1.0, .76, .30])
CRIMSON = np.array([.50, .07, .12]); HAIR = np.array([.87, .68, .38]); HAIR_TIP = np.array([.98, .86, .58])
WOOD = np.array([.30, .20, .13]); PEARL = np.array([.98, .96, .90]); DARKGEM = np.array([.07, .05, .10])
M_SKIN, M_FAB, M_GOLD, M_LEATHER, M_HAIR, M_CAPE, M_WOOD, M_BLADE, M_GEM, M_FACE, M_PEARL, M_BOOT, M_DGEM, M_MEANDER = range(14)
TEXDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'textures')

def _load_tex(n, S=None):
    p = os.path.join(TEXDIR, n + '.png')
    if os.path.exists(p):
        im = Image.open(p).convert('RGB')
        if S: im = im.resize((S, S), Image.LANCZOS)
        return np.asarray(im, np.float64) / 255.0
    return None

def face_texture(W=1024, Hh=512):
    """Hand-laid painted face: smoky gold/charcoal eye make-up, winged liner, lash fans,
    sculpted brows, glossed lips, contour + highlights, beauty mark (key art plate 4)."""
    S = 2; im = Image.new('RGB', (W * S, Hh * S), tuple((SKIN * 255).astype(int))); d = ImageDraw.Draw(im, 'RGBA')
    px = lambda u, v: (u * W * S, v * Hh * S)
    # --- soft contour layer (blurred)
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    def le(u, v, ru, rv, col):
        x, y = px(u, v); ld.ellipse([x - ru * S, y - rv * S, x + ru * S, y + rv * S], fill=col)
    le(.5, .40, 150, 90, (255, 236, 220, 46))                       # forehead light
    le(.5, .70, 60, 40, (255, 230, 214, 40))                        # chin light
    for sgn in (-1, 1):
        le(.5 + sgn * .088, .545, 62, 30, (232, 128, 132, 58))      # blush
        le(.5 + sgn * .075, .505, 46, 14, (255, 240, 228, 40))      # cheekbone highlight
        le(.5 + sgn * .066, .462, 52, 22, (150, 96, 92, 64))        # socket warm shadow
        le(.5 + sgn * .066, .443, 46, 13, (196, 152, 84, 84))       # gold lid shadow
        le(.5 + sgn * .092, .455, 26, 16, (70, 44, 58, 90))         # smoky outer V
        le(.5 + sgn * .022, .565, 10, 26, (210, 140, 120, 40))      # nose side shade
    le(.5, .60, 8, 12, (255, 238, 226, 60))                         # nose tip light
    le(.5, .645, 26, 8, (190, 110, 110, 50))                        # under-lip shadow
    lay = lay.filter(ImageFilter.GaussianBlur(13 * S)); im.paste(lay, (0, 0), lay); d = ImageDraw.Draw(im, 'RGBA')
    for sgn in (-1, 1):
        cx = .5 + sgn * .066; ey = .470; x, y = px(cx, ey)
        w, h = 34 * S, 10.5 * S
        d.ellipse([x - w, y - h, x + w, y + h], fill=(244, 238, 230, 255))                     # sclera (ivory)
        d.ellipse([x - 12 * S, y - 12 * S, x + 12 * S, y + 12 * S], fill=(52, 62, 96, 255))    # limbal ring
        d.ellipse([x - 10.5 * S, y - 10.5 * S, x + 10.5 * S, y + 10.5 * S], fill=(96, 110, 178, 255))
        for k in range(16):                                                                  # iris striations
            a = k / 16 * 2 * math.pi
            d.line([(x + math.cos(a) * 4 * S, y + math.sin(a) * 4 * S), (x + math.cos(a) * 10 * S, y + math.sin(a) * 10 * S)], fill=(66, 78, 130, 200), width=max(1, S))
        d.ellipse([x - 6 * S, y - 6 * S, x + 6 * S, y + 6 * S], fill=(20, 16, 34, 255))        # pupil
        d.ellipse([x - 8 * S, y - 9 * S, x - 3 * S, y - 4 * S], fill=(255, 255, 255, 235))     # key catchlight
        d.ellipse([x + 4 * S, y + 3 * S, x + 7 * S, y + 6 * S], fill=(210, 226, 255, 120))     # fill catchlight
        d.pieslice([x - w, y - h * 2.2, x + w, y + h * 1.2], 180, 360, fill=(120, 80, 80, 70)) # lid cast shadow
        outer = sgn
        d.line([(x - w * .96, y + 1 * S), (x - w * .5, y - h * 1.18), (x + w * .5, y - h * 1.18), (x + w * .99, y - .5 * S)], fill=(12, 7, 12, 255), width=int(5.5 * S))
        d.line([(x + outer * w * .92, y - .5 * S), (x + outer * w * 1.55, y - h * 1.35)], fill=(12, 7, 12, 255), width=int(4 * S))   # wing
        d.line([(x - w * .8, y + h * .95), (x + w * .82, y + h * .95)], fill=(46, 22, 32, 170), width=int(2.2 * S))
        for k in range(11):                                                                  # tapered lash fan
            t = k / 10; lx = x + (t - .5) * 2 * w * .94
            ln = (7 + 7 * t) * S; ang = -.5 - .55 * t
            tipx = lx + outer * math.cos(ang) * ln * .9; tipy = y - h * 1.12 - math.sin(-ang) * ln
            d.polygon([(lx - 1.4 * S, y - h * 1.05), (lx + 1.4 * S, y - h * 1.05), (tipx, tipy)], fill=(10, 6, 12, 255))
        bx, by = px(cx + sgn * .004, .418)                                                   # sculpted brow
        d.polygon([(bx - 40 * S, by + 5 * S), (bx - 10 * S, by - 6 * S), (bx + 18 * S, by - 5 * S), (bx + 38 * S, by + 3 * S),
                   (bx + 16 * S, by - 1 * S), (bx - 8 * S, by - 1 * S), (bx - 38 * S, by + 7 * S)], fill=(128, 94, 44, 235))
    lx, ly = px(.5, .632)                                                                    # lips
    d.polygon([(lx - 40 * S, ly), (lx - 17 * S, ly - 10 * S), (lx - 5 * S, ly - 6 * S), (lx, ly - 8 * S), (lx + 5 * S, ly - 6 * S), (lx + 17 * S, ly - 10 * S), (lx + 40 * S, ly)], fill=(150, 28, 52, 255))
    d.polygon([(lx - 40 * S, ly), (lx + 40 * S, ly), (lx + 15 * S, ly + 15 * S), (lx - 15 * S, ly + 15 * S)], fill=(186, 44, 70, 255))
    d.line([(lx - 39 * S, ly), (lx + 39 * S, ly + 1 * S)], fill=(84, 12, 30, 255), width=int(2.2 * S))
    d.ellipse([lx - 11 * S, ly + 3 * S, lx + 11 * S, ly + 10 * S], fill=(244, 150, 160, 130))  # gloss
    d.ellipse([lx - 44 * S, ly - 3 * S, lx - 36 * S, ly + 4 * S], fill=(120, 40, 50, 120))
    d.ellipse([lx + 36 * S, ly - 3 * S, lx + 44 * S, ly + 4 * S], fill=(120, 40, 50, 120))
    nx, ny = px(.5, .558)
    for sgn in (-1, 1): d.ellipse([nx + sgn * 9 * S - 3 * S, ny - 1 * S, nx + sgn * 9 * S + 3 * S, ny + 3 * S], fill=(120, 60, 60, 100))
    mx, my = px(.5 - .052, .508); d.ellipse([mx - 2.2 * S, my - 2.2 * S, mx + 2.2 * S, my + 2.2 * S], fill=(92, 58, 48, 255))   # beauty mark
    im = im.resize((W, Hh), Image.LANCZOS)
    a = np.asarray(im, np.float64) / 255.0
    n = tfbm(W, Hh, (24, 12), 4, 5)[..., None]; a = a * (0.97 + 0.06 * n)
    return a

def meander_texture(S=256):
    """Greek-key band, keys stacked along V (for belt / diadem tubes). Gold ground, umber key."""
    im = Image.new('RGB', (S, S), (212, 164, 74)); d = ImageDraw.Draw(im)
    n = 4; u = S / n; t = u / 5
    for k in range(n):
        y0 = k * u
        pts = [(0.15 * S, y0 + .18 * u), (.85 * S, y0 + .18 * u), (.85 * S, y0 + .82 * u), (.38 * S, y0 + .82 * u),
               (.38 * S, y0 + .45 * u), (.62 * S, y0 + .45 * u), (.62 * S, y0 + .62 * u)]
        d.line(pts, fill=(96, 62, 22), width=int(t))
    a = np.asarray(im, np.float64) / 255.0
    return a

def hair_texture(S=256):
    ys, xs = np.mgrid[0:S, 0:S] / S
    n = tfbm(S, S, (3, 10), 4, 2)
    strand = 0.80 + 0.13 * np.sin(xs * 2 * np.pi * 18 + n * 7) + 0.07 * np.sin(xs * 2 * np.pi * 47 + n * 3)
    t = strand[..., None] * np.ones(3); return t, strand

def make_materials():
    silk = _load_tex('leotard_silk'); leather = _load_tex('ivory_leather')
    ht, hb = hair_texture(); n = tfbm(128, 128, (6, 6), 4, 9)
    silk_b = silk.mean(2) if silk is not None else n
    lea_b = leather.mean(2) if leather is not None else n
    mats = [None] * 14
    mats[M_SKIN] = Mat(spec=.16, shin=16, trans=.10, rim=1.0, sat=1.05)
    mats[M_FAB] = Mat(tex=silk, tscale=(1.7, 1.7), bump=silk_b, bumpk=.30, spec=.40, shin=36, rim=.9) if silk is not None else Mat(spec=.34, shin=34, rim=.9)
    mats[M_GOLD] = Mat(spec=1.0, shin=64, metal=1.0, rim=.8, bump=silk_b, bumpk=.14, tscale=(3, 3))
    mats[M_LEATHER] = Mat(spec=.38, shin=22, rim=1.0, bump=n, bumpk=.25, tscale=(4, 4))
    mats[M_HAIR] = Mat(tex=ht, tscale=(1, 2), bump=hb, bumpk=.22, spec=.62, shin=38, rim=1.25, trans=.10, sat=1.08)
    mats[M_CAPE] = Mat(spec=.24, shin=16, rim=1.0, trans=.12, bump=n, bumpk=.2, tscale=(8, 8))
    mats[M_WOOD] = Mat(spec=.25, shin=24, bump=n, bumpk=.5, tscale=(1, 12))
    mats[M_BLADE] = Mat(spec=1.0, shin=90, metal=1.0, rim=1.2, bump=silk_b, bumpk=.22, tscale=(2, 2))
    mats[M_GEM] = Mat(spec=1.0, shin=120, emis=[.05, .25, .75], rim=1.5)
    mats[M_FACE] = Mat(tex=face_texture(), spec=.14, shin=14, trans=.10, rim=1.0, sat=1.04)
    mats[M_PEARL] = Mat(spec=1.0, shin=90, trans=.28, rim=1.2, sat=.92)
    mats[M_BOOT] = Mat(tex=leather, tscale=(2.0, 2.6), bump=lea_b, bumpk=.30, spec=.46, shin=42, rim=.95) if leather is not None else Mat(spec=.46, shin=42, rim=.95)
    mats[M_DGEM] = Mat(spec=1.0, shin=130, rim=1.6, emis=[.03, .01, .06])
    mt = meander_texture()
    mats[M_MEANDER] = Mat(tex=mt, tscale=(1, 2), bump=mt.mean(2), bumpk=.4, spec=1.0, shin=64, metal=1.0, rim=.8)
    return mats

# ----------------------------------------------------------------- mesh construction
def build_meshes():
    """Returns dict of rest-pose skinned Meshes (+ rigid pieces)."""
    parts = {}
    sm = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    # --- torso: continuous loft; feminine hourglass; ONE-PIECE LEOTARD (no skirt straps)
    zt = np.array([.88, .93, .98, 1.04, 1.10, 1.16, 1.22, 1.28, 1.34, 1.40, 1.45, 1.49, 1.53])
    ry = np.array([.148, .160, .158, .132, .106, .110, .120, .132, .150, .166, .120, .060, .050])
    rx = np.array([.096, .102, .098, .082, .071, .076, .086, .092, .087, .074, .064, .056, .050])
    zz = np.linspace(.88, 1.53, 52); P = np.stack([0.006 * np.sin((zz - .9) * 5), 0 * zz, zz], 1)
    torso = tube(P, np.interp(zz, zt, rx), np.interp(zz, zt, ry), sides=44, caps=3, power=.88, ao=np.clip((zz - .86) * 3, .5, 1))
    V = torso.V
    bust = .041 * np.exp(-((V[:, 2] - 1.302) / .052) ** 2) * np.exp(-((np.abs(V[:, 1]) - .057) / .037) ** 2) * (V[:, 0] > 0)
    glute = .028 * np.exp(-((V[:, 2] - .952) / .06) ** 2) * np.exp(-((np.abs(V[:, 1]) - .07) / .05) ** 2) * (V[:, 0] < 0)
    torso.V = V + np.stack([bust - glute, 0 * bust, 0 * bust], 1); torso.smooth_normals()
    x, y, z = torso.V.T; ay = np.abs(y)
    thr_f = 1.150 + 2.6 * ay - .092 * np.exp(-((ay - .057) / .030) ** 2)   # sweetheart: cups covered, deep V centre
    thr_b = 1.225 + 1.1 * ay
    legcut = .885 + .148 * sm(ay / .158)                        # high-cut leg line over the hips
    mf = sm((z - thr_f) / .012) * sm(x / .02 + .5); mb = sm((z - thr_b) / .012) * sm(-x / .02 + .5)
    below = sm((legcut - z) / .010)                             # skin below the leotard cut
    skin = np.maximum(np.maximum(np.maximum(mf, mb), sm((z - 1.455) / .02)), below)
    trimN = np.exp(-((z - np.where(x > 0, thr_f, thr_b)) / .0080) ** 2) * (1 - skin) * (ay < .15)
    trimL = np.exp(-((z - legcut) / .0075) ** 2) * (1 - np.maximum(mf, mb)) * sm((z - .86) / .02)
    trim = np.clip(trimN + trimL, 0, 1)
    col = IVORY[None] * (1 - skin[:, None]) + SKIN[None] * skin[:, None]
    col = col * (1 - trim[:, None]) + GOLD[None] * trim[:, None]
    torso.C = col
    fmask = skin[torso.F].mean(1); tmask = trim[torso.F].mean(1)
    torso.fm = np.where(tmask > .45, M_GOLD, np.where(fmask > .5, M_SKIN, M_FAB))
    auto_skin(torso, BSEG, [0, 1, 2, 3], sigma=.12); parts['torso'] = torso

    # --- neck + sculpted head
    neck = tube(np.array([[0, 0, 1.45], [.006, 0, 1.52], [.014, 0, 1.585]]), .040, .037, sides=18, caps=0, color=SKIN, hint=(1, 0, 0)); neck.setmat(M_SKIN)
    auto_skin(neck, BSEG, [2, 3], .08); parts['neck'] = neck
    def hdisp(d):
        lat = np.arctan2(d[:, 1], d[:, 0]); el = d[:, 2]; k = np.ones(len(d)); front = np.clip(d[:, 0], 0, 1)
        g = lambda a, b, sa, sb: np.exp(-(((lat - a) / sa) ** 2 + ((el - b) / sb) ** 2))
        k += .185 * g(0, -.12, .105, .14) + .05 * g(0, .05, .10, .2)                # nose + bridge
        k -= .032 * (g(.40, .08, .20, .13) + g(-.40, .08, .20, .13))                # eye sockets (softened)
        k += .017 * (g(.40, .07, .12, .08) + g(-.40, .07, .12, .08))                # eyeball bulge
        k += .032 * (g(.35, .26, .42, .09) + g(-.35, .26, .42, .09))                # brow ridge
        k += .043 * (g(.62, -.16, .22, .18) + g(-.62, -.16, .22, .18))              # cheekbones
        k += .048 * g(0, -.42, .16, .08) + .058 * g(0, -.74, .15, .12) - .018 * g(0, -.55, .3, .04)
        k += .012 * g(0, -.335, .06, .05)                                           # philtrum ridge
        k *= 1 - .27 * sm((-el - .10) / .7) * np.abs(d[:, 1]) * 1.4                 # jaw taper
        k *= 1 + .03 * (-d[:, 0] > .3) * sm(d[:, 2] + .2)                           # cranium
        return k
    head = ellipsoid((0, 0, 1.63), (.098, .081, .113), nu=72, nv=56, disp=hdisp, back_seam=True)
    head.setmat(M_FACE); rigid_skin(head, B_HEAD); parts['head'] = head
    # hair cap: crown volume + swept part
    def cap_disp(d):
        return 1.085 + .022 * np.sin(np.arctan2(d[:, 1], d[:, 0]) * 7) * (d[:, 2] > 0) + .034 * np.clip(-d[:, 0], 0, 1) * (d[:, 2] < .3) + .02 * sm(d[:, 2])
    cap = ellipsoid((-.004, 0, 1.636), (.098, .081, .113), nu=72, nv=56, disp=lambda d: cap_disp(d) * hdisp(d), back_seam=True)
    dd = cap.V - np.array([-.004, 0, 1.636]); dn = nrm(dd * [1 / .098, 1 / .081, 1 / .113]); fc = dn[cap.F].mean(1)
    keep = ((fc[:, 0] < .30) & (fc[:, 2] > -.62)) | (fc[:, 2] > .50 + .12 * np.abs(fc[:, 1]) / .8)
    cap.F = cap.F[keep]; cap.fm = np.full(len(cap.F), M_HAIR); cap.C[:] = HAIR
    cap.C = cap.C * (0.90 + 0.18 * np.clip(.5 + .5 * np.sin(np.arctan2(cap.V[:, 1], cap.V[:, 0]) * 9 + cap.V[:, 2] * 40), 0, 1))[:, None]
    cap.smooth_normals(); rigid_skin(cap, B_HEAD); parts['cap'] = cap
    # meander diadem + pearl earrings (key art plate 5)
    a = np.linspace(0, 2 * math.pi, 65); ring = np.stack([-.004 + .102 * np.cos(a), .086 * np.sin(a), 1.694 + .004 * np.sin(a * 2)], 1)
    circ = tube(ring, .0046, .0072, sides=8, caps=0, color=np.ones(3), hint=(0, 0, 1), power=.6); circ.setmat(M_MEANDER)
    ros = ellipsoid((.100, 0, 1.697), (.008, .011, .011), 12, 10, color=GOLD); ros.setmat(M_GOLD)
    for m_ in (circ, ros): rigid_skin(m_, B_HEAD)
    parts['diadem'] = circ; parts['rosette'] = ros
    for sgn in (1, -1):
        hook = tube(np.array([[.012, sgn * .080, 1.615], [.014, sgn * .084, 1.596]]), .0016, .0016, sides=6, caps=1, color=GOLD); hook.setmat(M_GOLD)
        prl = ellipsoid((.014, sgn * .085, 1.585), (.0062, .0062, .0085), 12, 10, color=PEARL); prl.setmat(M_PEARL)
        for m_ in (hook, prl): rigid_skin(m_, B_HEAD)
        parts['earring%d' % sgn] = merge([hook, prl])
    # Baroque standing collar (lace-ruff fan behind the neck)
    col_ = lathe([(.05, 1.47), (.085, 1.52), (.112, 1.572), (.122, 1.602)], sides=40, color=IVORY)
    keepc = np.array([col_.V[col_.F[:, 0], 0], col_.V[col_.F[:, 1], 0], col_.V[col_.F[:, 2], 0]]).mean(0) < -.02
    col_.F = col_.F[keepc]; col_.fm = np.full(len(col_.F), M_FAB); col_.C = np.where(col_.V[:, 2:3] > 1.588, GOLD[None], IVORY[None])
    rigid_skin(col_, B_CHEST); parts['collar'] = col_

    # --- legs: continuous skin tube hip->ankle (leotard is high-cut: thighs are BARE skin)
    LEG_Z = [.14, .16, .22, .32, .42, .50, .56, .70, .85, .95, .99]; LEG_R = [.034, .034, .041, .049, .0505, .052, .0565, .0705, .080, .078, .070]
    for s in (1, -1):
        zz = np.linspace(.99, .14, 66)
        px_ = np.interp(zz, [.99, .53, .15], [-.004, .015, 0.0]); path = np.stack([px_, s * .085 + 0 * zz, zz], 1)
        rr_x = np.interp(zz[::-1], LEG_Z, LEG_R)[::-1]; rr_y = rr_x * .92
        leg = tube(path, rr_x, rr_y, sides=22, caps=3, ao=np.clip(zz / 1.0, .55, 1), color=SKIN)
        leg.setmat(M_SKIN)
        auto_skin(leg, BSEG, [B_PELVIS, bid('thigh', s), bid('shin', s), bid('foot', s)], .10); parts['leg%d' % s] = leg
        # ivory thigh-high boot shell + gold cuff, straps, buckles
        zz2 = np.linspace(.70, .125, 44); p2 = np.stack([np.interp(zz2, [.70, .53, .15], [.006, .02, .0]), s * .085 + 0 * zz2, zz2], 1)
        bx = np.interp(zz2[::-1], LEG_Z, LEG_R)[::-1] + .008
        boot = tube(p2, bx, bx * .93, sides=24, caps=0, ao=np.clip(zz2 * 2, .55, 1), color=IVORY)
        boot.setmat(M_BOOT)
        zb = boot.V[:, 2]; cuff = np.exp(-((zb - .693) / .011) ** 2)
        boot.C = IVORY[None] * (1 - cuff[:, None]) + GOLD[None] * cuff[:, None]
        boot.fm = np.where(cuff[boot.F].mean(1) > .5, M_GOLD, M_BOOT)
        auto_skin(boot, BSEG, [bid('thigh', s), bid('shin', s), bid('foot', s)], .09); parts['boot%d' % s] = boot
        straps = []
        for zs in (.60, .40):
            rr = float(np.interp(zs, LEG_Z, LEG_R)) + .014; xs = float(np.interp(zs, [.70, .53, .15], [.006, .02, .0]))
            aa = np.linspace(0, 2 * math.pi, 33)
            rp = np.stack([xs + rr * np.cos(aa) * 1.0, s * .085 + rr * .93 * np.sin(aa), zs + .012 * np.cos(aa + 1.2)], 1)
            st = tube(rp, .0045, .0065, sides=8, caps=0, color=GOLD, hint=(0, 0, 1), power=.7); st.setmat(M_GOLD); straps.append(st)
            bk = ellipsoid((xs + .004, s * (.085 + rr * .93 + .004), zs), (.006, .004, .009), 10, 8, color=GOLD); bk.setmat(M_GOLD); straps.append(bk)
        for m_ in straps: auto_skin(m_, BSEG, [bid('thigh', s), bid('shin', s)], .06)
        parts['straps%d' % s] = merge(straps)
        # heeled shoe: ivory loft ankle->toe, gold toe cap + block heel
        fp = np.array([[-.01, 0, .135], [.035, 0, .105], [.09, 0, .074], [.14, 0, .048], [.19, 0, .034], [.222, 0, .03]]); fp[:, 1] = s * .085
        foot = tube(fp, np.array([.052, .043, .033, .024, .018, .011]), np.array([.036, .037, .041, .044, .037, .021]), sides=18, hint=(0, 0, 1), caps=3, ao=.8, color=IVORY)
        toecap = sm((foot.V[:, 0] - .15) / .05)
        foot.C = IVORY[None] * (1 - toecap[:, None]) + GOLD[None] * toecap[:, None]
        foot.fm = np.where(toecap[foot.F].mean(1) > .5, M_GOLD, M_BOOT)
        auto_skin(foot, BSEG, [bid('shin', s), bid('foot', s)], .06)
        hp = np.array([[-.03, s * .085, .125], [-.038, s * .085, .06], [-.04, s * .085, .008]])
        heel = tube(hp, np.array([.021, .017, .012]), np.array([.021, .017, .012]), sides=14, hint=(1, 0, 0), caps=2, color=GOLD * .92); heel.setmat(M_GOLD)
        rigid_skin(heel, bid('foot', s)); parts['foot%d' % s] = foot; parts['heel%d' % s] = heel

    # --- arms: skin tube, filigree bracer, openwork mantle pauldron
    for s in (1, -1):
        pts = np.array([shoulder(s) + _v(0, -s * .02, .005), shoulder(s) + _v(0, s * .015, -.04), elbow(s), wrist(s) + _v(0, 0, .02)])
        t = np.linspace(0, 1, 40); seg = np.array([0, 1 / 3., 2 / 3., 1.])
        path = np.stack([np.interp(t, seg, pts[:, k]) for k in range(3)], 1)
        k_ = np.ones(5) / 5; path = np.stack([np.convolve(np.pad(path[:, k], 2, mode='edge'), k_, 'valid') for k in range(3)], 1)
        u = np.linspace(0, 1, 40)
        rxa = np.interp(u, [0, .15, .45, .55, .8, 1], [.046, .043, .033, .029, .024, .019]); rya = rxa * .96
        arm = tube(path, rxa, rya, sides=18, caps=3, color=SKIN, ao=.85); arm.setmat(M_SKIN)
        auto_skin(arm, BSEG, [B_CHEST, bid('uarm', s), bid('farm', s), bid('hand', s)], .07); parts['arm%d' % s] = arm
        pb = np.array([elbow(s) + _v(0, 0, -.06), wrist(s) + _v(0, 0, .03)])
        brace = tube(np.stack([np.linspace(pb[0][k], pb[1][k], 12) for k in range(3)], 1), np.linspace(.033, .026, 12), np.linspace(.033, .026, 12), sides=16, caps=0, color=GOLD)
        brace.setmat(M_GOLD); auto_skin(brace, BSEG, [bid('farm', s)], .05); parts['brace%d' % s] = brace
        hand = _make_hand(s); hand.V = (HAND_REST(s) @ np.c_[hand.V, np.ones(len(hand.V))].T).T[:, :3]
        hand.N = nrm(hand.N @ HAND_REST(s)[:3, :3].T); hand.setmat(M_SKIN); rigid_skin(hand, bid('hand', s)); parts['hand%d' % s] = hand
        # openwork mantle: two overlapping lames + scroll flourishes + pearl studs
        sc = shoulder(s) + _v(0, s * .022, .008)
        pa = lathe([(.0, .050), (.024, .047), (.046, .036), (.060, .016), (.067, -.006), (.064, -.020), (.056, -.025)], sides=28, color=GOLD)
        pa.V = pa.V + sc; pa.setmat(M_GOLD)
        pa2 = lathe([(.030, -.020), (.052, -.030), (.060, -.046), (.055, -.058)], sides=24, color=GOLD * .94)
        pa2.V = pa2.V + sc; pa2.setmat(M_GOLD)
        curls = []
        for k in range(3):
            aa = np.linspace(0, 1, 16); ang0 = s * (.4 + k * .8)
            rr = .052 - .012 * aa; zz = .040 - .052 * aa
            cp = np.stack([sc[0] + rr * np.cos(ang0 + aa * 2.4) * .9, sc[1] + rr * np.sin(ang0 + aa * 2.4), sc[2] + zz + .006 * np.sin(aa * 6)], 1)
            cu = tube(cp, np.linspace(.0055, .0028, 16), np.linspace(.0055, .0028, 16), sides=7, caps=2, color=GOLD, hint=(0, 0, 1)); cu.setmat(M_GOLD); curls.append(cu)
        for k in range(3):
            ang0 = s * (.7 + k * .9); pr = ellipsoid(sc + _v(.055 * math.cos(ang0), .055 * math.sin(ang0), -.012), (.005, .005, .005), 10, 8, color=PEARL); pr.setmat(M_PEARL); curls.append(pr)
        mantle = merge([pa, pa2] + curls); rigid_skin(mantle, B_CHEST); parts['pauldron%d' % s] = mantle

    # --- meander belt + brooch + pearl neckline strand
    a = np.linspace(0, 2 * math.pi, 65); bz = 1.075
    brx = np.interp(bz, zt, rx) + .007; bry = np.interp(bz, zt, ry) + .007
    ring = np.stack([brx * np.cos(a), bry * np.sin(a), bz + 0 * a], 1)
    beltm = tube(ring, .0075, .0125, sides=8, caps=0, color=np.ones(3), hint=(0, 0, 1), power=.6); beltm.setmat(M_MEANDER)
    auto_skin(beltm, BSEG, [B_PELVIS, B_SPINE], .06); parts['belt'] = beltm
    med = ellipsoid((brx + .004, 0, bz), (.012, .028, .034), 18, 14, color=GOLD); med.setmat(M_GOLD); rigid_skin(med, B_SPINE)
    gem2 = ellipsoid((brx + .013, 0, bz), (.006, .012, .016), 12, 10, color=DARKGEM); gem2.setmat(M_DGEM); rigid_skin(gem2, B_SPINE)
    parts['medallion'] = med; parts['gem2'] = gem2
    bro = ellipsoid((.082, 0, 1.168), (.010, .020, .024), 16, 12, color=GOLD); bro.setmat(M_GOLD)
    bg = ellipsoid((.090, 0, 1.168), (.006, .012, .015), 12, 10, color=DARKGEM); bg.setmat(M_DGEM)
    for m_ in (bro, bg): rigid_skin(m_, B_CHEST)
    parts['brooch'] = merge([bro, bg])
    pearls = []
    for sgn in (1, -1):
        for k in range(8):
            ayv = .115 - k * .0135; zv = 1.150 + 2.6 * ayv - .092 * math.exp(-((ayv - .057) / .030) ** 2) - .004
            xv = float(np.interp(zv, zt, rx)) + .006
            pr = ellipsoid((xv, sgn * ayv, zv), (.0052, .0052, .0052), 10, 8, color=PEARL); pr.setmat(M_PEARL); pearls.append(pr)
    pm = merge(pearls); rigid_skin(pm, B_CHEST); parts['pearls'] = pm
    return parts

def sm(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)

def _make_hand(s):
    """Relaxed/curled hand; local frame: x = finger direction (from wrist), y = grip-axis, z = palm normal."""
    sg = 1 if s > 0 else -1
    palm = tube(np.array([[0, 0, 0], [.04, 0, 0], [.085, 0, 0]]), np.array([.011, .012, .011]), np.array([.019, .021, .02]), sides=12, hint=(0, 0, 1), caps=2, color=SKIN)
    ms = [palm]
    for k, yy in enumerate([-.019, -.0065, .0065, .019]):
        ln = [.034, .042, .04, .031][k]
        fp = np.array([[.082, yy, 0], [.082 + ln * .55, yy, -.006], [.082 + ln * .85, yy, -.026], [.082 + ln * .8, yy, -.05]])
        t = np.linspace(0, 1, 9); pth = np.stack([np.interp(t, np.linspace(0, 1, 4), fp[:, c]) for c in range(3)], 1)
        ms.append(tube(pth, np.linspace(.0072, .0055, 9), np.linspace(.0072, .0055, 9), sides=8, hint=(0, 0, 1), caps=2, color=SKIN))
    th = np.array([[.012, sg * .02, .0], [.04, sg * .034, -.012], [.062, sg * .036, -.03]]); t = np.linspace(0, 1, 7)
    pth = np.stack([np.interp(t, [0, .5, 1], th[:, c]) for c in range(3)], 1)
    ms.append(tube(pth, np.linspace(.0105, .0075, 7), np.linspace(.0105, .0075, 7), sides=8, hint=(0, 0, 1), caps=2, color=SKIN))
    return merge(ms)

def build_spear():
    """Ornate spear: dark walnut shaft, gold spiral wrap, filigree leaf blade, quillon wings. Grip at origin."""
    x = np.linspace(-.65, 1.10, 40); P = np.stack([x, 0 * x, 0 * x], 1)
    r = .0125 + .0012 * np.cos(x * 40) * (np.abs(x) < .3)
    shaft = tube(P, r, r, sides=10, caps=3, hint=(0, 0, 1), color=WOOD); shaft.setmat(M_WOOD)
    pcs = []
    tt = np.linspace(0, 1, 90); hx = -.30 + tt * .62; ha = tt * math.pi * 9
    hp = np.stack([hx, .0138 * np.cos(ha), .0138 * np.sin(ha)], 1)
    wrap = tube(hp, .0028, .0028, sides=6, caps=1, color=GOLD, hint=(1, 0, 0)); wrap.setmat(M_GOLD); pcs.append(wrap)
    for cx, ln in ((.34, .022), (.72, .018), (-.64, .05)):
        xs = np.linspace(cx - ln / 2, cx + ln / 2, 8); pp = np.stack([xs, 0 * xs, 0 * xs], 1)
        w = tube(pp, .0185, .0185, sides=12, caps=2, hint=(0, 0, 1), color=GOLD); w.setmat(M_GOLD); pcs.append(w)
    xs = np.linspace(-.075, .035, 8); pp = np.stack([xs, 0 * xs, 0 * xs], 1)
    grip = tube(pp, .0165, .0165, sides=12, caps=2, hint=(0, 0, 1), color=CRIMSON * .8); grip.setmat(M_LEATHER); pcs.append(grip)
    # leaf blade: longer, wider, central ridge, engraved filigree (M_BLADE bump)
    xb = np.linspace(1.06, 1.53, 52); u = (xb - 1.06) / .47
    wid = np.where(u < .10, .018 + .030 * u / .10, .048 * np.sin(np.clip((u - .08) / .92, 0, 1) ** .70 * math.pi * .5 + .22) * (1 - np.clip((u - .48) / .52, 0, 1) ** 1.7) + .003)
    wid = np.clip(wid, .002, .055)
    thick = .0075 * np.sin(np.clip(u * math.pi, 0, math.pi)) ** .5 + .0015
    blade = tube(np.stack([xb, 0 * xb, 0 * xb], 1), thick, wid, sides=16, caps=2, hint=(0, 0, 1), color=[.98, .92, .72]); blade.setmat(M_BLADE)
    socket = tube(np.stack([np.linspace(1.02, 1.10, 8), np.zeros(8), np.zeros(8)], 1), np.linspace(.019, .027, 8), np.linspace(.019, .027, 8), sides=12, caps=2, hint=(0, 0, 1), color=GOLD); socket.setmat(M_GOLD)
    wings = []
    for sg in (1, -1):
        tt = np.linspace(0, 1, 16); wp = np.stack([1.085 + .075 * tt - .024 * tt ** 2, sg * (.058 * np.sin(tt * 1.9)), .024 * np.sin(tt * math.pi)], 1)
        wg = tube(wp, np.linspace(.0085, .003, 16), np.linspace(.0085, .003, 16), sides=8, caps=2, hint=(0, 0, 1), color=GOLD); wg.setmat(M_GOLD); wings.append(wg)
    return merge([shaft] + pcs + [blade, socket] + wings)

# ----------------------------------------------------------------- physics (verlet)
class VSim:
    def __init__(s, pos, links, damp=.975):
        s.p = np.array(pos, float); s.q = s.p.copy(); s.links = np.array(links, int)
        s.rest = np.linalg.norm(s.p[s.links[:, 0]] - s.p[s.links[:, 1]], axis=1); s.damp = damp
    def step(s, dt, pins, wind, caps, iters=8, ground=0.02, grav=-9.8):
        v = (s.p - s.q) * s.damp; s.q = s.p.copy()
        s.p = s.p + v + (np.array([0, 0, grav]) + wind) * dt * dt
        for it in range(iters):
            for idx, tgt, w in pins: s.p[idx] = s.p[idx] * (1 - w) + tgt * w
            for k, (i, j) in enumerate(s.links):
                d = s.p[j] - s.p[i]; L = np.linalg.norm(d) + 1e-9; c = (L - s.rest[k]) / L * .5
                s.p[i] += d * c; s.p[j] -= d * c
            for idx, tgt, w in pins: s.p[idx] = s.p[idx] * (1 - w) + tgt * w
            for (a, b, r) in caps:
                ab = b - a; t = np.clip(np.sum((s.p - a) * ab, 1) / max(ab @ ab, 1e-9), 0, 1); cp = a + t[:, None] * ab
                dd = s.p - cp; dist = np.linalg.norm(dd, axis=1); inside = dist < r
                if inside.any(): s.p[inside] = cp[inside] + dd[inside] / np.maximum(dist[inside], 1e-9)[:, None] * r
            s.p[:, 2] = np.maximum(s.p[:, 2], ground)

# ----------------------------------------------------------------- rig posing
def ik2(root, target, l1, l2, pole):
    d = target - root; dist = np.clip(np.linalg.norm(d), 1e-4, l1 + l2 - 1e-4); dn = d / max(np.linalg.norm(d), 1e-9)
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist); h = math.sqrt(max(l1 * l1 - a * a, 0))
    pp = pole - dn * np.dot(pole, dn)
    pp = pp / max(np.linalg.norm(pp), 1e-9)
    return root + dn * a + pp * h, root + dn * dist

def fr(o, axis, hint, alt):
    a = nrm(axis); h = np.asarray(hint, float)
    if abs(np.dot(a, h)) > .92: h = np.asarray(alt, float)
    return frame(o, a, h)

def rot3(yaw=0, pitch=0, roll=0): return Rz(yaw) @ Ry(pitch) @ Rx(roll)
def about(Jp, R): return Tm(*Jp) @ R @ Tm(*-Jp)

DEF = dict(pp=(0, 0, 0), pr=(0, 0, 0), sr=(0, 0, 0), hr=(0, 0, 0),
           footL=((0, .085, .15), 0.0, 0.0), footR=((0, -.085, .15), 0.0, 0.0), frel=0.0,
           handL=None, swingL=0.0, dL=.5, swingR=0.0,
           loff=(0, 0, 0), grip=(.30, -.28, -.12), sel=.70, saz=.10, lshaft=0.0, lt=.55, dR=.5, spear_world=None, lcurl=0.0)

def pose_rig(P):
    P = {**DEF, **P}
    pp = np.array(P['pp'], float)
    Mp = Tm(*pp) @ about(J['pelvis'], rot3(*P['pr']))
    sy, sp_, sr_ = P['sr']
    Mspine = Mp @ about(J['spine'], rot3(sy * .35, sp_ * .35, sr_ * .35))
    Mchest = Mspine @ about(J['chest'], rot3(sy * .65, sp_ * .65, sr_ * .65))
    Mhead = Mchest @ about(J['head'], rot3(*P['hr']))
    S = np.tile(np.eye(4), (16, 1, 1)); S[0], S[1], S[2], S[3] = Mp, Mspine, Mchest, Mhead
    pfwd = Mp[:3, 0]; cfwd = Mchest[:3, 0]; cup = Mchest[:3, 2]; cleft = Mchest[:3, 1]
    anchors = dict(Mp=Mp, Mspine=Mspine, Mchest=Mchest, Mhead=Mhead)
    feet = {}
    for s, key in ((1, 'footL'), (-1, 'footR')):
        (tpos, fpitch, fyaw) = P[key]; tpos = np.array(tpos, float)
        if P['frel'] > 0:
            rel = Mp @ np.append(ankle(s) + np.array(P['loff'], float), 1)
            tpos = tpos * (1 - P['frel']) + rel[:3] * P['frel']
        H = (Mp @ np.append(hip(s), 1))[:3]
        K, A = ik2(H, tpos, L1_LEG, L2_LEG, pfwd + 0.0 * cleft)
        hint = pfwd
        S[bid('thigh', s)] = fr(H, K - H, hint, Mp[:3, 2]) @ np.linalg.inv(frame(hip(s), knee(s) - hip(s), (1, 0, 0)))
        S[bid('shin', s)] = fr(K, A - K, hint, Mp[:3, 2]) @ np.linalg.inv(frame(knee(s), ankle(s) - knee(s), (1, 0, 0)))
        yawf = P['pr'][0] + fyaw
        Rf = Rz(yawf) @ Ry(fpitch) @ Rx(P['pr'][2] * 0)
        if P['frel'] > 0: Rf = (Mp[:3, :3] * P['frel'] + Rz(yawf)[:3, :3] @ Ry(fpitch)[:3, :3] * (1 - P['frel'])); u, _, vt = np.linalg.svd(Rf); Rf = np.eye(4); Rf[:3, :3] = u @ vt
        S[bid('foot', s)] = Tm(*A) @ Rf @ Tm(*-ankle(s)); feet[s] = (H, K, A)
    shl = {s: (Mchest @ np.append(shoulder(s), 1))[:3] for s in (1, -1)}
    shl_local = {s: shoulder(s) - J['chest'] for s in (1, -1)}
    gl = np.array(P['grip'], float); sel, saz = P['sel'], P['saz']
    sdir_l = np.array([math.cos(sel) * math.cos(saz), math.cos(sel) * math.sin(saz), math.sin(sel)])
    G = (Mchest @ np.append(J['chest'] + gl, 1))[:3]; sdir = nrm(Mchest[:3, :3] @ sdir_l)
    if P['spear_world'] is not None: Msp = P['spear_world']; G = Msp[:3, 3]; sdir = Msp[:3, 0]
    hands = {}
    for s in (1, -1):
        sh = shl[s]; pole = Mchest[:3, :3] @ nrm(_v(-.6, s * .7, -.35))
        if s == -1:
            xg = nrm(G - sh); xh = nrm(xg - sdir * np.dot(xg, sdir)); Wt = G - xh * .045
            E, W = ik2(sh, Wt, L1_ARM, L2_ARM, pole)
            xf = nrm(W - E); xh = xf - sdir * np.dot(xf, sdir); xh = nrm(xh)
            yh = sdir if np.dot(sdir, np.cross(cfwd, xh)) >= 0 else -sdir
            zh = np.cross(xh, yh)
        else:
            sw = P['swingL']; dd = P['dL']; yoff = .055
            free_local = shl_local[s] + _v(dd * math.sin(sw), yoff, -dd * math.cos(sw))
            Wfree = (Mchest @ np.append(J['chest'] + free_local, 1))[:3]
            if P['handL'] is not None: Wfree = (Mchest @ np.append(J['chest'] + np.array(P['handL']), 1))[:3]
            lw = P['lshaft']; Wsh = G + sdir * P['lt']
            Wt = Wfree * (1 - lw) + Wsh * lw
            E, W = ik2(sh, Wt, L1_ARM, L2_ARM, pole)
            xf = nrm(W - E); zf_hint = cfwd
            xh = xf; yfree = nrm(np.cross(zf_hint, xh)); yfree = yfree if np.linalg.norm(yfree) > .1 else Mchest[:3, 1]
            ysh = sdir if np.dot(sdir, yfree) >= 0 else -sdir
            yh = nrm(yfree * (1 - lw) + ysh * lw); xh = nrm(xh - yh * np.dot(xh, yh)); zh = np.cross(xh, yh)
        S[bid('uarm', s)] = frame(sh, E - sh, cfwd) @ np.linalg.inv(frame(shoulder(s), elbow(s) - shoulder(s), (1, 0, 0)))
        S[bid('farm', s)] = frame(E, W - E, cfwd) @ np.linalg.inv(frame(elbow(s), wrist(s) - elbow(s), (1, 0, 0)))
        Hm = np.eye(4); Hm[:3, 0], Hm[:3, 1], Hm[:3, 2], Hm[:3, 3] = xh, yh, zh, W
        S[bid('hand', s)] = Hm @ np.linalg.inv(HAND_REST(s)); hands[s] = (E, W, Hm)
    Msp = np.eye(4); Msp[:3, 0] = sdir; zz = nrm(cup - sdir * np.dot(cup, sdir)); Msp[:3, 2] = zz; Msp[:3, 1] = np.cross(zz, sdir); Msp[:3, 3] = G
    if P['spear_world'] is not None: Msp = P['spear_world']
    anchors.update(feet=feet, hands=hands, Msp=Msp, G=G, sdir=sdir)
    return S, anchors
