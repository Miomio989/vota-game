"""Archonite (player hero) - 3D model, rig, physics (hair/cape/pteruges/pennon) and animation set.
Model space: +X forward, +Y left, +Z up, metres. Standing height ~1.74 m (with heeled boots)."""
import numpy as np, math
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
# bone ids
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
SKIN = np.array([.97, .77, .65]); IVORY = np.array([.97, .95, .90]); GOLD = np.array([1.0, .74, .28]); SAPH = np.array([.10, .17, .46])
CRIMSON = np.array([.62, .08, .14]); HAIR = np.array([.98, .80, .36]); LEATHER = np.array([.12, .15, .36]); WOOD = np.array([.42, .27, .15])
M_SKIN, M_FAB, M_GOLD, M_LEATHER, M_HAIR, M_CAPE, M_WOOD, M_BLADE, M_GEM, M_FACE = range(10)

def face_texture(W=1024, Hh=512):
    S = 2; im = Image.new('RGB', (W * S, Hh * S), tuple((SKIN * 255).astype(int))); d = ImageDraw.Draw(im, 'RGBA')
    px = lambda u, v: (u * W * S, v * Hh * S)
    def ell(cx, cy, rx, ry, col):
        x, y = px(cx, cy); d.ellipse([x - rx * W * S, y - ry * Hh * S, x + rx * W * S, y + ry * Hh * S], fill=col)
    # soft blush + lip + brow shapes painted on a larger layer, blurred
    lay = Image.new('RGBA', im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for sgn in (-1, 1):
        cx = .5 + sgn * .070; ey = .468
        x, y = px(.5 + sgn * .088, .53); ld.ellipse([x - 70 * S, y - 34 * S, x + 70 * S, y + 34 * S], fill=(236, 120, 130, 70))   # blush
        x, y = px(cx, ey - .028); ld.ellipse([x - 44 * S, y - 12 * S, x + 44 * S, y + 12 * S], fill=(218, 176, 96, 90))           # gold lid shadow
    lay = lay.filter(ImageFilter.GaussianBlur(14 * S)); im.paste(lay, (0, 0), lay); d = ImageDraw.Draw(im, 'RGBA')
    for sgn in (-1, 1):
        cx = .5 + sgn * .066; ey = .470; x, y = px(cx, ey)
        w, h = 36 * S, 11 * S
        d.ellipse([x - w, y - h, x + w, y + h], fill=(250, 246, 240, 255))                              # sclera
        d.ellipse([x - 12 * S, y - 12 * S, x + 12 * S, y + 12 * S], fill=(88, 96, 190, 255))              # iris
        d.ellipse([x - 7 * S, y - 7 * S, x + 7 * S, y + 7 * S], fill=(24, 18, 40, 255))                   # pupil
        d.ellipse([x - 8 * S + sgn * 1, y - 9 * S, x - 2 * S, y - 3 * S], fill=(255, 255, 255, 230))     # catchlight
        # dark eyeliner with wing, upper lid heavy
        outer = sgn * 1
        d.line([(x - w * .95, y + 1 * S), (x - w * .5, y - h * 1.15), (x + w * .5, y - h * 1.15), (x + w * .98, y - 1 * S)], fill=(14, 8, 14, 255), width=int(5 * S))
        d.line([(x + outer * w * .9, y - 1 * S), (x + outer * w * 1.5, y - h * 1.2)], fill=(14, 8, 14, 255), width=int(4 * S))
        d.line([(x - w * .8, y + h * .9), (x + w * .8, y + h * .9)], fill=(40, 20, 30, 190), width=int(2.4 * S))
        for k in range(9):   # mascara lashes
            t = k / 8; lx = x + (t - .5) * 2 * w * .92; d.line([(lx, y - h * 1.1), (lx + outer * (3 + 6 * t) * S, y - h * 1.1 - 9 * S)], fill=(10, 6, 12, 255), width=int(2 * S))
        bx, by = px(cx + sgn * .004, .418)   # brow
        d.line([(bx - 38 * S, by + 4 * S), (bx - 6 * S, by - 6 * S), (bx + 36 * S, by + 2 * S)], fill=(150, 112, 52, 230), width=int(4.5 * S), joint='curve')
    lx, ly = px(.5, .632)   # lips
    d.polygon([(lx - 40 * S, ly), (lx - 16 * S, ly - 10 * S), (lx, ly - 6 * S), (lx + 16 * S, ly - 10 * S), (lx + 40 * S, ly), (lx + 14 * S, ly + 14 * S), (lx - 14 * S, ly + 14 * S)], fill=(176, 36, 62, 255))
    d.line([(lx - 38 * S, ly), (lx + 38 * S, ly + 1 * S)], fill=(88, 14, 32, 255), width=int(2.2 * S))
    d.ellipse([lx - 10 * S, ly + 3 * S, lx + 10 * S, ly + 10 * S], fill=(236, 120, 140, 120))
    nx, ny = px(.5, .555)
    for sgn in (-1, 1): d.ellipse([nx + sgn * 10 * S - 3 * S, ny - 2 * S, nx + sgn * 10 * S + 3 * S, ny + 3 * S], fill=(120, 60, 60, 110))
    im = im.resize((W, Hh), Image.LANCZOS)
    a = np.asarray(im, np.float64) / 255.0
    n = tfbm(W, Hh, (24, 12), 4, 5)[..., None]; a = a * (0.97 + 0.06 * n)
    return a

def fabric_texture(S=256):
    ys, xs = np.mgrid[0:S, 0:S] / S
    weave = 0.93 + 0.07 * np.sin(xs * 2 * np.pi * 64) * np.sin(ys * 2 * np.pi * 64)
    a = np.sin((xs + ys) * 2 * np.pi * 6); b = np.sin((xs - ys) * 2 * np.pi * 6)
    lattice = np.clip(1 - np.minimum(np.abs(a), np.abs(b)) * 7, 0, 1)
    rose = np.clip(1 - np.abs(np.sin(xs * 2 * np.pi * 6) * np.sin(ys * 2 * np.pi * 6)) * 5.5, 0, 1)
    thread = np.clip(lattice * .7 + rose, 0, 1)[..., None]
    tex = weave[..., None] * (1 - thread * (1 - GOLD * .95) * .30)
    return np.clip(tex, 0, 1.2), weave

def hair_texture(S=128):
    ys, xs = np.mgrid[0:S, 0:S] / S
    strand = 0.82 + 0.18 * np.sin(xs * 2 * np.pi * 14 + tfbm(S, S, (2, 8), 3, 2) * 6)
    t = strand[..., None] * np.ones(3); return t, strand

def make_materials():
    ft, fw = fabric_texture(); ht, hb = hair_texture(); n = tfbm(128, 128, (6, 6), 4, 9)
    mats = [None] * 10
    mats[M_SKIN] = Mat(spec=.16, shin=16, trans=.10, rim=1.0, sat=1.06)
    mats[M_FAB] = Mat(tex=ft, tscale=(2.2, 2.2), bump=fw, bumpk=.45, spec=.34, shin=34, rim=.9)
    mats[M_GOLD] = Mat(spec=1.0, shin=64, metal=1.0, rim=.8, bump=n, bumpk=.12, tscale=(6, 6))
    mats[M_LEATHER] = Mat(spec=.38, shin=22, rim=1.0, bump=n, bumpk=.25, tscale=(4, 4))
    mats[M_HAIR] = Mat(tex=ht, tscale=(1, 2), bump=hb, bumpk=.25, spec=.62, shin=38, rim=1.3, trans=.10, sat=1.1)
    mats[M_CAPE] = Mat(spec=.22, shin=14, rim=1.0, trans=.12, bump=n, bumpk=.2, tscale=(8, 8))
    mats[M_WOOD] = Mat(spec=.2, shin=20, bump=n, bumpk=.5, tscale=(1, 12))
    mats[M_BLADE] = Mat(spec=1.0, shin=90, metal=1.0, rim=1.2)
    mats[M_GEM] = Mat(spec=1.0, shin=120, emis=[.05, .25, .75], rim=1.5)
    mats[M_FACE] = Mat(tex=face_texture(), spec=.14, shin=14, trans=.10, rim=1.0, sat=1.05)
    return mats

# ----------------------------------------------------------------- mesh construction
def _interp(zs, vals, z): return np.interp(z, zs, vals)

def build_meshes():
    """Returns dict of rest-pose skinned Meshes (+ rigid pieces)."""
    parts = {}
    # --- torso: one continuous lofted surface with bust / waist / glute shaping
    zt = np.array([.90, .95, 1.00, 1.06, 1.12, 1.18, 1.24, 1.30, 1.36, 1.41, 1.45, 1.49, 1.53])
    ry = np.array([.150, .160, .152, .130, .110, .112, .121, .134, .152, .168, .120, .060, .050])
    rx = np.array([.098, .102, .096, .083, .073, .077, .088, .092, .086, .074, .064, .056, .050])
    zz = np.linspace(.90, 1.53, 48); P = np.stack([0.006 * np.sin((zz - .9) * 5) + 0 * zz, 0 * zz, zz], 1)
    torso = tube(P, np.interp(zz, zt, rx), np.interp(zz, zt, ry), sides=40, caps=3, power=.88, ao=np.clip((zz - .88) * 3, .5, 1))
    V = torso.V
    bust = .036 * np.exp(-((V[:, 2] - 1.305) / .05) ** 2) * np.exp(-((np.abs(V[:, 1]) - .056) / .036) ** 2) * (V[:, 0] > 0)
    glute = .028 * np.exp(-((V[:, 2] - .955) / .06) ** 2) * np.exp(-((np.abs(V[:, 1]) - .07) / .05) ** 2) * (V[:, 0] < 0)
    torso.V = V + np.stack([bust - glute, 0 * bust, 0 * bust], 1); torso.smooth_normals()
    x, y, z = torso.V.T; ay = np.abs(y)
    sm = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    thr_f = 1.17 + 2.1 * ay; thr_b = 1.13 + 1.3 * ay
    mf = sm((z - thr_f) / .012) * sm(x / .02 + .5); mb = sm((z - thr_b) / .012) * sm(-x / .02 + .5)
    skin = np.maximum(np.maximum(mf, mb), sm((z - 1.455) / .02))
    trim = np.exp(-((z - np.where(x > 0, thr_f, thr_b)) / .0085) ** 2) * (1 - skin) * (ay < .14)
    col = IVORY[None] * (1 - skin[:, None]) + SKIN[None] * skin[:, None]
    col = col * (1 - trim[:, None]) + GOLD[None] * trim[:, None]
    torso.C = col
    # belt band painted as gold on the waist
    belt = np.exp(-((z - 1.075) / .016) ** 4); torso.C = torso.C * (1 - belt[:, None]) + GOLD[None] * belt[:, None]
    fmask = skin[torso.F].mean(1); torso.fm = np.where(fmask > .5, M_SKIN, M_FAB)
    auto_skin(torso, BSEG, [0, 1, 2, 3], sigma=.12); parts['torso'] = torso

    # --- neck + sculpted head
    neck = tube(np.array([[0, 0, 1.45], [.006, 0, 1.52], [.014, 0, 1.585]]), .036, .034, sides=18, caps=0, color=SKIN, hint=(1, 0, 0)); neck.setmat(M_SKIN)
    auto_skin(neck, BSEG, [2, 3], .08); parts['neck'] = neck
    def hdisp(d):
        lat = np.arctan2(d[:, 1], d[:, 0]); el = d[:, 2]; k = np.ones(len(d)); front = np.clip(d[:, 0], 0, 1)
        g = lambda a, b, sa, sb: np.exp(-(((lat - a) / sa) ** 2 + ((el - b) / sb) ** 2))
        k += .20 * g(0, -.12, .13, .14) + .06 * g(0, .05, .12, .2)               # nose + bridge
        k -= .05 * (g(.40, .08, .20, .13) + g(-.40, .08, .20, .13))              # eye sockets
        k += .035 * (g(.35, .26, .42, .09) + g(-.35, .26, .42, .09))             # brow ridge
        k += .045 * (g(.62, -.16, .22, .18) + g(-.62, -.16, .22, .18))           # cheekbones
        k += .05 * g(0, -.42, .17, .08) + .06 * g(0, -.74, .16, .12) - .02 * g(0, -.55, .3, .04)   # lips, chin, mentolabial
        k *= 1 - .24 * sm((-el - .12) / .7) * np.abs(d[:, 1]) * 1.4              # jaw taper
        k *= 1 + .03 * (-d[:, 0] > .3) * sm(d[:, 2] + .2)                        # cranium bulge
        return k
    head = ellipsoid((0, 0, 1.63), (.098, .081, .113), nu=72, nv=56, disp=hdisp, back_seam=True)
    head.setmat(M_FACE); rigid_skin(head, B_HEAD); parts['head'] = head
    # hair cap (real hair volume with part + fringe), cut to leave face open
    def cap_disp(d):
        return 1.075 + .02 * np.sin(np.arctan2(d[:, 1], d[:, 0]) * 7) * (d[:, 2] > 0) + .03 * np.clip(-d[:, 0], 0, 1) * (d[:, 2] < .3)
    cap = ellipsoid((-.004, 0, 1.636), (.098, .081, .113), nu=72, nv=56, disp=lambda d: cap_disp(d) * hdisp(d) / (1 + 0 * d[:, 0]), back_seam=True)
    dd = cap.V - np.array([-.004, 0, 1.636]); dn = nrm(dd * [1 / .098, 1 / .081, 1 / .113]); fc = dn[cap.F].mean(1)
    keep = ((fc[:, 0] < .30) & (fc[:, 2] > -.62)) | (fc[:, 2] > .50 + .12 * np.abs(fc[:, 1]) / .8)
    cap.F = cap.F[keep]; cap.fm = np.full(len(cap.F), M_HAIR); cap.C[:] = HAIR
    cap.C = cap.C * (0.90 + 0.18 * np.clip(.5 + .5 * np.sin(np.arctan2(cap.V[:, 1], cap.V[:, 0]) * 9 + cap.V[:, 2] * 40), 0, 1))[:, None]
    cap.smooth_normals(); rigid_skin(cap, B_HEAD); parts['cap'] = cap
    # circlet (Greek) + sapphire
    a = np.linspace(0, 2 * math.pi, 49); ring = np.stack([-.004 + .1 * np.cos(a), .084 * np.sin(a), 1.69 + .004 * np.sin(a * 2) + 0 * a], 1)
    circ = tube(ring, .0042, .0052, sides=8, caps=0, color=GOLD, hint=(0, 0, 1)); circ.setmat(M_GOLD)
    gem = ellipsoid((.104, 0, 1.693), (.011, .009, .013), 12, 10, color=SAPH); gem.setmat(M_GEM)
    for m_ in (circ, gem): rigid_skin(m_, B_HEAD)
    parts['circlet'] = circ; parts['gem'] = gem
    # Baroque standing collar (lace-ruff fan behind the neck)
    col_ = lathe([(.05, 1.47), (.085, 1.52), (.112, 1.572), (.12, 1.598)], sides=40, color=IVORY)
    keepc = np.array([col_.V[col_.F[:, 0], 0], col_.V[col_.F[:, 1], 0], col_.V[col_.F[:, 2], 0]]).mean(0) < -.02
    col_.F = col_.F[keepc]; col_.fm = np.full(len(col_.F), M_FAB); col_.C = np.where(col_.V[:, 2:3] > 1.585, GOLD[None], IVORY[None]); col_.C = np.where(col_.V[:, 2:3] > 1.585, GOLD[None], IVORY[None])
    rigid_skin(col_, B_CHEST); parts['collar'] = col_

    # --- legs: one continuous tube hip->knee->ankle per leg (skin), plus layered boot shell
    LEG_Z = [.14, .16, .22, .32, .42, .50, .56, .70, .85, .95, 1.02]; LEG_R = [.034, .034, .041, .049, .0505, .052, .0565, .0705, .082, .0925, .095]
    for s in (1, -1):
        zz = np.linspace(1.03, .14, 70)
        px_ = np.interp(zz, [1.03, .53, .15], [-.005, .015, 0.0]); path = np.stack([px_, s * .085 + 0 * zz, zz], 1)
        rr_x = np.interp(zz[::-1], LEG_Z, LEG_R)[::-1]     # calf bulge .42, knee .52, thigh swell .85, hip .95-1.02
        rr_y = rr_x * .92
        leg = tube(path, rr_x, rr_y, sides=22, caps=3, ao=np.clip(zz / 1.0, .55, 1))
        x, y, z = leg.V.T
        zcut = .995 + .035 * (x / .09)
        fab = sm((z - zcut) / .008); trim = np.exp(-((z - zcut) / .007) ** 2) * fab
        c = SKIN[None] * (1 - fab[:, None]) + IVORY[None] * fab[:, None]
        # boots own everything below .70
        leg.C = c * (1 - trim[:, None]) + GOLD[None] * trim[:, None]
        leg.fm = np.where(fab[leg.F].mean(1) > .5, M_FAB, M_SKIN)
        auto_skin(leg, BSEG, [B_PELVIS, bid('thigh', s), bid('shin', s), bid('foot', s)], .10); parts['leg%d' % s] = leg
        # boot shell (leather) thigh-high + gold cuff + engraved greave bands
        zz2 = np.linspace(.70, .125, 44); p2 = np.stack([np.interp(zz2, [.70, .53, .15], [.006, .02, .0]), s * .085 + 0 * zz2, zz2], 1)
        bx = np.interp(zz2[::-1], LEG_Z, LEG_R)[::-1] + .008
        boot = tube(p2, bx, bx * .93, sides=24, caps=0, ao=np.clip(zz2 * 2, .55, 1))
        zb = boot.V[:, 2]
        bands = np.exp(-((zb - .56) / .007) ** 2) + np.exp(-((zb - .31) / .006) ** 2) + np.exp(-((zb - .665) / .014) ** 2) * 1.0
        boot.C = LEATHER[None] * (1 - np.clip(bands, 0, 1)[:, None]) + GOLD[None] * np.clip(bands, 0, 1)[:, None]
        boot.fm = np.where(np.clip(bands, 0, 1)[boot.F].mean(1) > .5, M_GOLD, M_LEATHER)
        auto_skin(boot, BSEG, [bid('thigh', s), bid('shin', s), bid('foot', s)], .09); parts['boot%d' % s] = boot
        # foot / heeled shoe sole (continuous loft ankle->toe) + block heel
        fp = np.array([[-.01, 0, .135], [.035, 0, .105], [.09, 0, .074], [.14, 0, .048], [.19, 0, .034], [.222, 0, .03]]); fp[:, 1] = s * .085
        foot = tube(fp, np.array([.052, .043, .033, .024, .018, .011]), np.array([.036, .037, .041, .044, .037, .021]), sides=18, hint=(0, 0, 1), caps=3, ao=.8)
        foot.C[:] = LEATHER; foot.fm[:] = M_LEATHER; auto_skin(foot, BSEG, [bid('shin', s), bid('foot', s)], .06)
        hp = np.array([[-.03, s * .085, .125], [-.038, s * .085, .06], [-.04, s * .085, .008]])
        heel = tube(hp, np.array([.021, .017, .012]), np.array([.021, .017, .012]), sides=14, hint=(1, 0, 0), caps=2, color=GOLD * .9); heel.setmat(M_GOLD)
        rigid_skin(heel, bid('foot', s)); parts['foot%d' % s] = foot; parts['heel%d' % s] = heel

    # --- arms: single continuous tube per arm, hand, bracer, pauldron
    for s in (1, -1):
        pts = np.array([shoulder(s) + _v(0, -s * .02, .005), shoulder(s) + _v(0, s * .015, -.04), elbow(s), wrist(s) + _v(0, 0, .02)])
        t = np.linspace(0, 1, 40); seg = np.array([0, 1 / 3., 2 / 3., 1.])
        path = np.stack([np.interp(t, seg, pts[:, k]) for k in range(3)], 1)
        # catmull-ish smoothing
        k_ = np.ones(5) / 5; path = np.stack([np.convolve(np.pad(path[:, k], 2, mode='edge'), k_, 'valid') for k in range(3)], 1)
        u = np.linspace(0, 1, 40)
        rxa = np.interp(u, [0, .15, .45, .55, .8, 1], [.046, .043, .033, .029, .024, .019]); rya = rxa * .96
        arm = tube(path, rxa, rya, sides=18, caps=3, color=SKIN, ao=.85); arm.setmat(M_SKIN)
        auto_skin(arm, BSEG, [B_CHEST, bid('uarm', s), bid('farm', s), bid('hand', s)], .07); parts['arm%d' % s] = arm
        pb = np.array([elbow(s) + _v(0, 0, -.06), wrist(s) + _v(0, 0, .03)])
        brace = tube(np.stack([np.linspace(pb[0][k], pb[1][k], 12) for k in range(3)], 1), np.linspace(.033, .026, 12), np.linspace(.033, .026, 12), sides=16, caps=0, color=GOLD)
        brace.setmat(M_GOLD); auto_skin(brace, BSEG, [bid('farm', s)], .05); parts['brace%d' % s] = brace
        # hand (palm + curled fingers + thumb) built in hand frame: x fingers, y hole axis, z palm normal
        hand = _make_hand(s); hand.V = (HAND_REST(s) @ np.c_[hand.V, np.ones(len(hand.V))].T).T[:, :3]
        hand.N = nrm(hand.N @ HAND_REST(s)[:3, :3].T); hand.setmat(M_SKIN); rigid_skin(hand, bid('hand', s)); parts['hand%d' % s] = hand
        # pauldron: gold shell cap with flange (lathe, rigid to chest)
        pa = lathe([(.0, .046), (.022, .043), (.043, .033), (.057, .014), (.064, -.008), (.062, -.02), (.054, -.024)], sides=28, color=GOLD)
        pa.xform(Rx(0)); pa.V = pa.V + shoulder(s) + _v(0, s * .02, .0); pa.setmat(M_GOLD); rigid_skin(pa, B_CHEST); parts['pauldron%d' % s] = pa
    # belt buckle medallion + pteruges mounts handled in sim; gold belt ring
    a = np.linspace(0, 2 * math.pi, 41); bz = 1.075
    brx = np.interp(bz, zt, rx) + .006; bry = np.interp(bz, zt, ry) + .006
    ring = np.stack([brx * np.cos(a), bry * np.sin(a), bz + 0 * a], 1)
    beltm = tube(ring, .0085, .011, sides=10, caps=0, color=GOLD, hint=(0, 0, 1)); beltm.setmat(M_GOLD); auto_skin(beltm, BSEG, [B_PELVIS, B_SPINE], .06); parts['belt'] = beltm
    med = ellipsoid((brx + .004, 0, bz), (.012, .03, .036), 18, 14, color=GOLD); med.setmat(M_GOLD); rigid_skin(med, B_SPINE); parts['medallion'] = med
    gem2 = ellipsoid((brx + .014, 0, bz), (.006, .013, .017), 12, 10, color=SAPH); gem2.setmat(M_GEM); rigid_skin(gem2, B_SPINE); parts['gem2'] = gem2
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
        # resample smooth
        t = np.linspace(0, 1, 9); pth = np.stack([np.interp(t, np.linspace(0, 1, 4), fp[:, c]) for c in range(3)], 1)
        ms.append(tube(pth, np.linspace(.0072, .0055, 9), np.linspace(.0072, .0055, 9), sides=8, hint=(0, 0, 1), caps=2, color=SKIN))
    th = np.array([[.012, sg * .02, .0], [.04, sg * .034, -.012], [.062, sg * .036, -.03]]); t = np.linspace(0, 1, 7)
    pth = np.stack([np.interp(t, [0, .5, 1], th[:, c]) for c in range(3)], 1)
    ms.append(tube(pth, np.linspace(.0105, .0075, 7), np.linspace(.0105, .0075, 7), sides=8, hint=(0, 0, 1), caps=2, color=SKIN))
    return merge(ms)

def build_spear():
    """Spear in local space: +X along shaft, grip at origin. Butt x=-.65, tip x=+1.45."""
    x = np.linspace(-.65, 1.12, 40); P = np.stack([x, 0 * x, 0 * x], 1)
    r = .0125 + .0012 * np.cos(x * 40) * (np.abs(x) < .3)
    shaft = tube(P, r, r, sides=10, caps=3, hint=(0, 0, 1), color=WOOD, vscale=1.0); shaft.setmat(M_WOOD); shaft.UV = shaft.UV[:, ::-1] * [1, 1]
    # gold grip wraps + collars
    pcs = []
    for cx, ln in ((-.02, .11), (.34, .02), (.72, .018), (-.64, .05)):
        xs = np.linspace(cx - ln / 2, cx + ln / 2, 8); pp = np.stack([xs, 0 * xs, 0 * xs], 1)
        w = tube(pp, .0185, .0185, sides=12, caps=2, hint=(0, 0, 1), color=GOLD if cx != -.02 else CRIMSON * .9); w.setmat(M_GOLD if cx != -.02 else M_LEATHER); pcs.append(w)
    # socket + leaf blade: swept tube whose cross-section is a flat lens (blade width profile)
    xb = np.linspace(1.08, 1.47, 46); u = (xb - 1.08) / .39
    wid = np.where(u < .12, .02 + .02 * u / .12, .04 * np.sin(np.clip((u - .1) / .9, 0, 1) ** .72 * math.pi * .5 + .25) ** 1.0 * (1 - np.clip((u - .45) / .55, 0, 1) ** 1.8) + .004)
    wid = np.where(u < .12, .016 + .026 * u / .12, wid); wid = np.clip(wid, .002, .05)
    thick = .006 * np.sin(np.clip(u * math.pi, 0, math.pi)) ** .5 + .0015
    blade = tube(np.stack([xb, 0 * xb, 0 * xb], 1), thick, wid * 1.0, sides=16, caps=2, hint=(0, 0, 1), color=[.95, .88, .62]); blade.setmat(M_BLADE)
    # blade tip taper using radius->0 at end already via caps
    socket = tube(np.stack([np.linspace(1.04, 1.12, 8), np.zeros(8), np.zeros(8)], 1), np.linspace(.019, .026, 8), np.linspace(.019, .026, 8), sides=12, caps=2, hint=(0, 0, 1), color=GOLD); socket.setmat(M_GOLD)
    # two curved quillon wings (Greek/Baroque flourish): swept tubes
    wings = []
    for sg in (1, -1):
        tt = np.linspace(0, 1, 14); wp = np.stack([1.10 + .06 * tt - .02 * tt ** 2, sg * (.0 + .055 * np.sin(tt * 1.8)) , .02 * np.sin(tt * math.pi)], 1)
        wg = tube(wp, np.linspace(.008, .003, 14), np.linspace(.008, .003, 14), sides=8, caps=2, hint=(0, 0, 1), color=GOLD); wg.setmat(M_GOLD); wings.append(wg)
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
    # --- legs
    feet = {}
    for s, key in ((1, 'footL'), (-1, 'footR')):
        (tpos, fpitch, fyaw) = P[key]; tpos = np.array(tpos, float)
        if P['frel'] > 0:
            rel = Mp @ np.append(ankle(s) + np.array(P['loff'], float), 1)   # pelvis-attached ankle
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
    # --- arms
    shl = {s: (Mchest @ np.append(shoulder(s), 1))[:3] for s in (1, -1)}
    shl_local = {s: shoulder(s) - J['chest'] for s in (1, -1)}
    gl = np.array(P['grip'], float); sel, saz = P['sel'], P['saz']
    sdir_l = np.array([math.cos(sel) * math.cos(saz), math.cos(sel) * math.sin(saz), math.sin(sel)])
    G = (Mchest @ np.append(J['chest'] + gl, 1))[:3]; sdir = nrm(Mchest[:3, :3] @ sdir_l)
    if P['spear_world'] is not None: Msp = P['spear_world']; G = Msp[:3, 3]; sdir = Msp[:3, 0]
    hands = {}
    for s in (1, -1):
        sh = shl[s]; pole = Mchest[:3, :3] @ nrm(_v(-.6, s * .7, -.35))
        if s == -1:   # right hand holds spear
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
            lw = P['lshaft']; Wsh = G + sdir * P['lt'] - nrm(np.cross(sdir, cup)) * 0 - 0.0 * sdir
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
