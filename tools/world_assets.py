"""Giant mosquito, mutated dead tree ('Gnarlroot') enemy, and the swamp-grove environment props.
All sprites are rendered from 3D meshes with the shared MBSE camera (see mbse3d.py).
Usage: python world_assets.py <out_dir> [mosquito|gnarlroot|props|test]"""
import sys, os, json, math, time
import numpy as np
from PIL import Image
from mbse3d import *

TEX = os.path.join(os.path.dirname(HERE), 'assets', 'textures')
def load_tex(n, gain=1.0):
    p = os.path.join(TEX, n + '.png')
    return np.asarray(Image.open(p).convert('RGB'), np.float64) / 255 * gain if os.path.exists(p) else None

# materials ---------------------------------------------------------------
E_BARK, E_STONE, E_LEAF, E_GLOW, E_CHIT, E_WING, E_STRAW, E_SHROOM, E_EYE, E_TIMBER, E_BLUR, E_ABD, E_MARBLE, E_PLAZA, E_RUNE, E_BONE, E_ROBE, E_PORC, E_SOUL = range(19)
def env_mats():
    bark = load_tex('bark', 1.25); stone = load_tex('stone_timber', 1.15)
    if bark is None: bark = ramp(tfbm(256, 256, (3, 8), 5, 3), [(0, (.2, .15, .1)), (1, (.55, .45, .35))])
    if stone is None: stone = ramp(tfbm(256, 256, (5, 5), 5, 4), [(0, (.3, .3, .3)), (1, (.6, .6, .55))])
    bh = bark.mean(2); sh = stone.mean(2); n = tfbm(128, 128, (6, 6), 4, 9)
    vein = np.zeros((128, 128))
    ys, xs = np.mgrid[0:128, 0:128] / 128.0
    for k in range(7): vein = np.maximum(vein, np.clip(1 - np.abs(ys - (.1 + .13 * k + .1 * xs * (k - 3) / 3)) * 90, 0, 1))
    for k in range(10): vein = np.maximum(vein, np.clip(1 - np.abs(xs - (k + .5) / 10) * 70, 0, 1) * .6)
    wing_a = np.clip(.30 + .55 * vein, 0, 1)
    marble = load_tex('marble_shrine', 1.1); plaza = load_tex('plaza_stone', 1.1)
    m = [None] * 19
    m[E_BARK] = Mat(tex=bark, tscale=(1, 1), bump=bh, bumpk=1.1, spec=.08, shin=12, rim=.9)
    m[E_STONE] = Mat(tex=stone, tscale=(.8, .8), bump=sh, bumpk=.9, spec=.08, shin=10, rim=.7)
    m[E_TIMBER] = Mat(tex=bark * np.array([1.05, 1.0, .95]), tscale=(1, 1), bump=bh, bumpk=.7, spec=.05, shin=10, rim=.7)
    m[E_LEAF] = Mat(spec=.12, shin=18, trans=.45, rim=.8, sat=1.1)
    m[E_GLOW] = Mat(emis=[.85, .22, .1], spec=.5, shin=40, rim=.5)
    m[E_CHIT] = Mat(spec=.7, shin=48, rim=1.3, bump=n, bumpk=.35, tscale=(5, 5))
    m[E_WING] = Mat(atex=wing_a[..., None], tscale=(1, 1), spec=.9, shin=60, trans=.7, rim=1.2, sat=1.2, alpha=1.0)
    m[E_STRAW] = Mat(spec=.1, shin=10, trans=.2, rim=.7)
    m[E_SHROOM] = Mat(spec=.5, shin=36, trans=.55, emis=[.03, .09, .12], rim=1.1, sat=1.0)
    m[E_EYE] = Mat(spec=1.0, shin=90, emis=[.5, .03, .05], rim=1.0)
    m[E_BLUR] = Mat(alpha=.14, spec=.2, shin=20, trans=.6, rim=1.0)
    m[E_ABD] = Mat(spec=.55, shin=40, rim=1.3, emis=[.05, .0, .01], bump=n, bumpk=.3, tscale=(6, 6))
    m[E_MARBLE] = Mat(tex=marble, tscale=(.9, .9), bump=(marble.mean(2) if marble is not None else n), bumpk=.5, spec=.30, shin=30, rim=.8)
    m[E_PLAZA] = Mat(tex=plaza, tscale=(.7, .7), bump=(plaza.mean(2) if plaza is not None else n), bumpk=.8, spec=.08, shin=12, rim=.7)
    m[E_RUNE] = Mat(emis=[1.0, .70, .24], spec=.6, shin=40, rim=.6)
    m[E_BONE] = Mat(spec=.30, shin=24, trans=.10, rim=1.0, bump=n, bumpk=.2, tscale=(4, 4))
    m[E_ROBE] = Mat(spec=.14, shin=12, trans=.16, rim=.9, bump=n, bumpk=.3, tscale=(5, 5))
    m[E_PORC] = Mat(spec=.85, shin=72, trans=.12, rim=1.25, sat=.95)
    m[E_SOUL] = Mat(emis=[.35, .95, .55], spec=.7, shin=60, rim=.8)
    return m

# geometry helpers -------------------------------------------------------------
def catmull(P, n):
    P = np.asarray(P, float); m = len(P); Pp = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    t = np.linspace(0, m - 1, n); i = np.minimum(t.astype(int), m - 2); f = (t - i)[:, None]
    p0, p1, p2, p3 = Pp[i], Pp[i + 1], Pp[i + 2], Pp[i + 3]
    return .5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3)

def wander(rng, p0, d0, length, n=8, curl=.35, droop=0.0):
    pts = [np.array(p0, float)]; d = nrm(d0); st = length / (n - 1)
    for k in range(n - 1):
        d = nrm(d + rng.randn(3) * curl * .5 + np.array([0, 0, -droop])); pts.append(pts[-1] + d * st)
    return np.array(pts)

def limb(path, r0, r1, mat=E_BARK, tint=(1, 1, 1), sides=10, repeat=.9, n=None, expo=1.0, ao0=.5, rx_k=1.0, power=1.0):
    P = catmull(path, n or max(10, 4 * len(path))); u = np.linspace(0, 1, len(P))
    r = r1 + (r0 - r1) * (1 - u) ** expo
    m = tube(P, r * rx_k, r, sides=sides, caps=3, hint=(1, 0.3, 0), ao=np.clip(ao0 + u * (1 - ao0) * 2, 0, 1), power=power,
             uscale=2 * math.pi * float(np.mean(r)) / repeat, vscale=1 / repeat)
    m.C[:] = np.asarray(tint); m.setmat(mat); return m

def helix_vine(center_fn, r_fn, z0, z1, turns, a0, rng, leaf=.1, color=(.22, .36, .16), n=60):
    u = np.linspace(0, 1, n); z = z0 + (z1 - z0) * u; a = a0 + turns * 2 * math.pi * u
    P = np.array([[*(center_fn(zz) + (r_fn(zz) + .02) * np.array([math.cos(aa), math.sin(aa)])), zz] for zz, aa in zip(z, a)])
    P += rng.randn(*P.shape) * .008
    v = tube(P, .016 * (1 - .4 * u) + .006, sides=6, caps=2, color=(.16, .22, .1)); v.setmat(E_LEAF)
    k = rng.choice(n, int(n * 1.1)); pos = P[k]; outd = nrm(np.c_[pos[:, :2] - np.array([center_fn(zz) for zz in pos[:, 2]]), rng.rand(len(k)) * .6 - .1])
    cols = np.array(color) * rng.uniform(.75, 1.25, (len(k), 1)); cols = np.clip(cols, 0, 1)
    lv = leaves(pos, outd + rng.randn(len(k), 3) * .3, leaf * rng.uniform(.8, 1.4, len(k)), cols, droop=.4, aspect=.7, seed=rng.randint(999)); lv.setmat(E_LEAF)
    return [v, lv]

def hanging_vine(rng, p0, length, leaf=.09, sway=.12, color=(.22, .38, .16)):
    n = 12; u = np.linspace(0, 1, n); P = np.stack([p0[0] + sway * np.sin(u * 3 + rng.rand() * 6) * u, p0[1] + sway * np.cos(u * 2.4 + rng.rand() * 6) * u, p0[2] - length * u], 1)
    v = tube(P, .010 * (1 - .5 * u) + .004, sides=5, caps=2, color=(.15, .2, .09), ao=.8); v.setmat(E_LEAF)
    k = np.arange(1, n); pos = P[k]; d = nrm(np.c_[rng.randn(len(k), 2) * .6, -np.ones(len(k)) * .6])
    cols = np.clip(np.array(color) * rng.uniform(.7, 1.3, (len(k), 1)), 0, 1); lv = leaves(pos, d, leaf * rng.uniform(.8, 1.5, len(k)), cols, droop=.5, aspect=.8, seed=rng.randint(999)); lv.setmat(E_LEAF)
    return [v, lv]

def moss_tint(m, rng, zmax=2.6, amount=1.0):
    """Vertex-colour moss on upward-facing / low surfaces (painted look via noise)."""
    if m.N is None: m.smooth_normals()
    n1 = fbm3(m.V * 2.1, 1.0, 3, rng.randint(99)); up = np.clip(m.N[:, 2] * 1.6 + .1, 0, 1)
    msk = np.clip((n1 - .42) * 4, 0, 1) * up * np.clip(1 - m.V[:, 2] / zmax, 0, 1) * amount
    moss = np.array([.28, .42, .16]) * (.8 + .5 * fbm3(m.V * 5, 1, 2, 3))[:, None]
    m.C = m.C * (1 - msk[:, None]) + moss * msk[:, None]; return m

# ================================================================ MOSQUITO
def mosquito(P):
    """P: dict(bob, pitch, roll, fwd, flap, legs, prob, probb, curl, wing_open) -> (opaque, translucent)"""
    rng = np.random.RandomState(5); ms = []; ws = []
    # thorax (humped) and head
    x = np.linspace(-.24, .30, 14); thz = .17 + .06 * np.sin(np.clip((x + .24) / .54, 0, 1) * math.pi) ** .8
    thorax = tube(np.stack([x, 0 * x, 0.02 + .0 * x], 1), thz, thz * .78, sides=18, caps=4, hint=(0, 0, 1), color=(.16, .12, .11), uscale=3, vscale=3); thorax.setmat(E_CHIT)
    displace(thorax, lambda V: .012 * (fbm3(V * 14, 1, 2, 1) - .5)); ms.append(thorax)
    head = ellipsoid((.42, 0, .0), (.11, .11, .11), 20, 14, color=(.12, .09, .09)); head.setmat(E_CHIT); ms.append(head)
    for sg in (1, -1):
        eye = ellipsoid((.46, sg * .075, .015), (.075, .06, .085), 20, 14, color=(.8, .1, .12)); eye.setmat(E_EYE); ms.append(eye)
        # plumose antennae with tiny hair-leaves
        ap = np.array([[.5, sg * .04, .06], [.62, sg * .10, .16], [.74, sg * .14, .17], [.84, sg * .15, .14]])
        a = tube(catmull(ap, 10), .007, sides=5, caps=2, color=(.1, .08, .08)); a.setmat(E_CHIT); ms.append(a)
        pa = catmull(ap, 14)[3:]; d = nrm(np.c_[np.zeros(len(pa)), np.sign(sg) * np.ones(len(pa)) * .3, np.ones(len(pa)) * .8]); hr = leaves(pa, d, .06, (.3, .25, .22), droop=.2, aspect=.4, seed=1); hr.setmat(E_CHIT); ms.append(hr)
    # proboscis (can bend / extend)
    ext = P.get('prob', .6); bend = P.get('probb', .25)
    u = np.linspace(0, 1, 10); pp = np.stack([.52 + ext * u * np.cos(bend * u), 0 * u, -.04 - ext * u * np.sin(bend * u) * 1.0], 1)
    pr = tube(pp, .022 * (1 - .8 * u) + .004, sides=8, caps=3, hint=(0, 1, 0), color=(.14, .1, .1)); pr.setmat(E_CHIT); ms.append(pr)
    # abdomen: banded, segmented, curling
    ua = np.linspace(0, 1, 36); cu = P.get('curl', .3)
    ab = np.stack([-.18 - .85 * ua, 0 * ua, -.02 - cu * .9 * ua ** 1.8 - .05 * ua], 1)
    ar = (.15 * np.sin(np.clip(ua * 1.1 + .1, 0, 1) * math.pi) ** .6 + .018) * (1 + .07 * np.cos(ua * 2 * math.pi * 7))
    abm = tube(ab, ar, ar * .92, sides=18, caps=4, hint=(0, 0, 1), uscale=3, vscale=3)
    uv_ = np.clip((-abm.V[:, 0] - .18) / .85, 0, 1)
    band = (np.cos(uv_ * 2 * math.pi * 7) > -.15).astype(float)
    abm.C = (np.array([.13, .09, .08])[None] * band[:, None] + np.array([.74, .66, .52])[None] * (1 - band)[:, None])
    glow = np.exp(-((uv_ - .6) / .08) ** 2)[:, None]; abm.C = abm.C + glow * np.array([.35, .03, .02])
    abm.setmat(E_ABD); ms.append(abm)
    # legs (6): FK chains
    ph = P.get('legs', 0.0); tuck = P.get('tuck', 0.0)
    for k, (lx, ly0) in enumerate([(.2, 1), (.04, 1), (-.12, 1), (.2, -1), (.04, -1), (-.12, -1)]):
        sg = ly0; idx = k % 3; base = np.array([lx, sg * .08, -.12])
        yaw0 = [.55, 1.45, 2.4][idx]; pit0 = [.9, .7, .6][idx]
        L = [.42, .56, .68]; pts = [base]; yaw = yaw0; pit = pit0 + .25 * math.sin(ph + idx * 2.1 + (0 if sg > 0 else 1.7)) - tuck * .7
        yaw = yaw + .15 * math.cos(ph * 1.0 + idx)
        for j in range(3):
            if j == 0: d = np.array([math.cos(yaw) * math.cos(.5), sg * math.sin(yaw) * math.cos(.5), math.sin(.5 - tuck)])
            elif j == 1: d = np.array([math.cos(yaw) * .4, sg * math.sin(yaw) * .5, -math.sin(pit)]) + np.array([0, 0, 0.0])
            else: d = np.array([math.cos(yaw) * .25, sg * math.sin(yaw) * .2, -1.0])
            if tuck > 0: d = nrm(d + np.array([-.2, sg * -.3, .9]) * tuck)
            pts.append(pts[-1] + nrm(d) * L[j])
        lg = tube(catmull(pts, 12), np.linspace(.026, .008, 12), sides=7, caps=3, hint=(0, 0, 1), color=(.13, .10, .09)); lg.setmat(E_CHIT); ms.append(lg)
    # wings (translucent) with motion-blur sweep
    th = P.get('flap', 0.0); wopen = P.get('wing_open', 1.0)
    for sg in (1, -1):
        for kk, (dth, mat, al) in enumerate([(0, E_WING, 1), (-.45, E_BLUR, 1), (-.22, E_BLUR, 1), (.22, E_BLUR, 1), (.45, E_BLUR, 1)]):
            if wopen < .5 and kk > 0: continue
            ang = (th + dth) * wopen - (1 - wopen) * .2
            ws.append(_wing(sg, ang, mat, wopen))
    opaque = merge(ms); trans = merge(ws)
    M = Tm(P.get('fwd', 0) * 1.3, 0, P.get('bob', 1.4) * 1.3) @ Ry(P.get('pitch', 0)) @ Rx(P.get('roll', 0)) @ Sm(1.3)
    opaque.xform(M); trans.xform(M); return opaque, trans

def _wing(sg, ang, mat, wopen):
    rows, cols = 12, 5; u = np.linspace(0, 1, rows); v = np.linspace(0, 1, cols)
    chord = .27 * np.sin(np.clip(u, .02, 1) ** .65 * math.pi * .93) ** .8 + .02
    sweep = .30 * u
    pts = np.zeros((rows, cols, 3))
    for i in range(rows):
        for j in range(cols):
            lead = -sweep[i] * .55; pts[i, j] = [lead - v[j] * chord[i] + .06, sg * (.10 + 1.0 * u[i]), 0.0]
    Rf = Rx(-sg * ang) @ Rz(sg * -.12)     # flap about the body x-axis
    pivot = np.array([.06, 0, .18]); Pw = pts.reshape(-1, 3) @ Rf[:3, :3].T + pivot
    m = loft_rings(Pw.reshape(rows, cols, 3)); m.UV = np.stack([np.tile(v, rows), np.repeat(u, cols)], 1)
    m.C[:] = (.78, .72, .88); m.setmat(mat); m.smooth_normals(); return m

def mosquito_anim(name, i, n):
    t = i / n; P = {}
    flap = lambda k: 1.0 * math.sin(2 * math.pi * k) + .25
    if name == 'fly':
        P.update(bob=1.45 + .06 * math.sin(2 * math.pi * t), pitch=.12 + .05 * math.sin(4 * math.pi * t), flap=flap(t * 3), legs=2 * math.pi * t, curl=.3 + .08 * math.sin(2 * math.pi * t + 1), prob=.6, probb=.25)
    elif name == 'attack':
        a = np.interp(i, [0, 3, 5, 7, 9, n - 1], [0, -1, 1.2, 1.0, .4, 0]); ext = np.interp(i, [0, 3, 5, 7, 9, n - 1], [.6, .35, 1.1, 1.1, .7, .6])
        P.update(bob=1.45 - .1 * max(a, 0) + .05 * max(-a, 0), pitch=-.35 * max(-a, 0) + .55 * max(a, 0), fwd=.55 * a if a > 0 else .2 * a, flap=flap(t * 4), legs=2 * math.pi * t * 2, curl=.3 + .25 * max(-a, 0), prob=ext, probb=.05 if a > .5 else .3, tuck=.2 * max(a, 0))
    elif name == 'hit':
        k = [0, .8, .5, 0][min(i, 3)]; P.update(bob=1.45 + .03 * k, pitch=-.5 * k, roll=.4 * k, fwd=-.35 * k, flap=flap(t * 3), legs=i, curl=.3, tuck=.3 * k)
    elif name == 'death':
        u = i / (n - 1); fall = u ** 1.7
        P.update(bob=1.45 * (1 - fall) + .26 * fall + .08 * math.sin(u * 9) * (1 - u), pitch=.12 + 1.2 * math.sin(min(u * 1.5, 1) * math.pi * .5), roll=math.pi * min(u * 1.6, 1) ** 1.2 * .98, fwd=.5 * fall,
                 flap=(flap(t * 3) * (1 - u) ** 1.5), legs=u * 4, curl=.3 + .9 * u, tuck=min(u * 1.6, 1) * .95, prob=.6 * (1 - .5 * u), wing_open=max(1 - u * 1.4, 0) ** .7 + .0)
    return P

# ================================================================ GNARLROOT (mutated dead tree enemy)
def trunk_center(z, seed=0): return np.array([.22 * math.sin(z * 1.25 + seed), .18 * math.sin(z * .85 + 1 + seed)])
def trunk_r(z, base=.52, top=.2, H=4.4): return top + (base - top) * (1 - np.clip(z / H, 0, 1)) ** 1.6 + .05 * math.sin(z * 4.1)

def gnarl_tree(P=None, seed=1, face=True, H=4.4, arms=True, vines=True, wild=1.0, arm_pose=None):
    """Returns list of meshes: [stump parts], [upper parts]"""
    P = P or {}; rng = np.random.RandomState(seed); stump = []; upper = []
    zz = np.linspace(-.1, H, 44); C = np.array([trunk_center(z, seed) for z in zz]); R = np.array([trunk_r(z, H=H) for z in zz])
    path = np.c_[C, zz]
    ztop = H
    tr = tube(path, R, R * .9, sides=24, caps=3, hint=(1, 0, 0), ao=np.clip(.4 + zz / 2, .4, 1), uscale=2 * math.pi * float(R.mean()) / .9, vscale=1 / .9)
    tr.C[:] = (.82, .74, .66); tr.setmat(E_BARK)
    V0 = tr.V
    displace(tr, lambda V: .075 * (fbm3(V * 2.3, 1, 4, seed) - .5) * 2 + .03 * np.sin(np.arctan2(V[:, 1], V[:, 0] + 1e-6) * 5 + V[:, 2] * 1.7))
    moss_tint(tr, rng, 2.2)
    sel = tr.V[tr.F].mean(1)[:, 2] < 1.25
    low = Mesh(tr.V, tr.F[sel], tr.UV, tr.C, E_BARK, tr.AO, tr.N); low.fm = tr.fm[sel]
    up = Mesh(tr.V, tr.F[~sel], tr.UV, tr.C, E_BARK, tr.AO, tr.N); up.fm = tr.fm[~sel]
    stump.append(low); upper.append(up)
    # buttress roots that claw the ground
    for k in range(7):
        a = k * 2 * math.pi / 7 + rng.rand() * .5; d0 = np.array([math.cos(a), math.sin(a), .35])
        p0 = np.array([*(trunk_center(.5, seed) * .5), .75]) + np.array([math.cos(a), math.sin(a), 0]) * .15
        pts = wander(rng, p0, d0, 1.5 + rng.rand() * 1.1, n=7, curl=.45, droop=.35)
        pts[:, 2] = np.maximum(pts[:, 2], .06 + .02 * np.arange(len(pts)) * 0)
        pts[-1, 2] = .05; r = limb(pts, .2, .035, repeat=.7, expo=1.3, ao0=.35); r.C[:] = (.85, .77, .7); moss_tint(r, rng, 1.2); stump.append(r)
    # minor dead limbs with twigs (static), recursive
    def branch(p0, d0, ln, r0, depth, out):
        pts = wander(rng, p0, d0, ln, n=6, curl=.5 * wild, droop=.05); m = limb(pts, r0, max(r0 * .3, .012), sides=7, repeat=.6, ao0=.8, expo=.9); m.C[:] = (.78, .72, .66); out.append(m)
        if depth > 0:
            for t in (.45, .72, .95):
                q = pts[min(int(t * (len(pts) - 1)), len(pts) - 1)]; dd = nrm(pts[-1] - pts[0]) + rng.randn(3) * .9
                branch(q, dd + np.array([0, 0, .2]), ln * .55, r0 * .45, depth - 1, out)
    nb = 5
    for k in range(nb):
        z = H * (.62 + .36 * rng.rand()); a = rng.rand() * 2 * math.pi
        p0 = np.array([*(trunk_center(z, seed)), z]); d0 = np.array([math.cos(a), math.sin(a), .75 + .4 * rng.rand()])
        branch(p0, d0, 1.5 + rng.rand() * 1.1, trunk_r(z, H=H) * .42, 2, upper)
    # top broken crown
    crown = limb(np.array([[*trunk_center(H - .1, seed), H - .1], [*(trunk_center(H, seed) + .12), H + .6], [*(trunk_center(H, seed) + [.2, -.15]), H + 1.1]]), .2, .03, repeat=.7, ao0=.9); crown.C[:] = (.8, .74, .68); upper.append(crown)
    if face:
        # glowing knot-eyes and a fissure mouth (demonic influence)
        zf = 2.55; cf = trunk_center(zf, seed); rr = trunk_r(zf, H=H)
        for sg in (1, -1):
            e = ellipsoid((cf[0] + rr * .86, cf[1] + sg * .12, zf + .35), (.05, .07, .06), 14, 10, color=(1, .3, .15)); e.setmat(E_GLOW); upper.append(e)
            br = limb(np.array([[cf[0] + rr * .8, cf[1] + sg * .22, zf + .45], [cf[0] + rr * .86, cf[1] + sg * .12, zf + .47], [cf[0] + rr * .83, cf[1] + sg * .02, zf + .42]]), .035, .02, sides=6, repeat=.3); upper.append(br)
        mo = ellipsoid((cf[0] + rr * .8, cf[1], zf - .15), (.07, .02, .24), 14, 14, color=(.05, .03, .03)); mo.setmat(E_GLOW); mo.C[:] = (.6, .12, .04); upper.append(mo)
    # main attack arms
    if arms:
        for sg in (1, -1):
            upper.extend(gnarl_arm(sg, seed, H, arm_pose or {}, rng, rr_=trunk_r(H * .66, H=H)))
    if vines:
        r2 = np.random.RandomState(seed + 9)
        upper += helix_vine(lambda z: trunk_center(z, seed), lambda z: trunk_r(z, H=H) + .01, .5, H * .75, 2.3, r2.rand() * 6, r2, leaf=.11)
        for k in range(6):
            z = H * (.6 + .38 * r2.rand()); a = r2.rand() * 6.28; rr = trunk_r(z, H=H)
            upper += hanging_vine(r2, [*(trunk_center(z, seed) + rr * np.array([math.cos(a), math.sin(a)])), z], 1.0 + r2.rand() * 1.4)
    return stump, upper

def gnarl_arm(sg, seed, H, pose, rng, rr_=.3):
    """3-bone clawed arm with FK pose: pose = dict(lift, swing, curl) (radians); sg = +1 left, -1 right"""
    lift = pose.get('lift', -.35); swing = pose.get('swing', .45); curl = pose.get('curl', .5); reach = pose.get('reach', 1.0)
    z = H * .68; sh = np.array([*(trunk_center(z, seed) + np.array([0, sg * rr_ * .85])), z])
    yaw = sg * (math.pi * .38) - sg * swing           # outward then swung forward by `swing`
    def dirv(yw, pt): return np.array([math.cos(yw) * math.cos(pt), math.sin(yw) * math.cos(pt), math.sin(pt)])
    d1 = dirv(yaw, lift + .25); p1 = sh + d1 * 1.25 * reach
    d2 = dirv(yaw - sg * swing * .35, lift - curl * .6 + .15); p2 = p1 + d2 * 1.15 * reach
    d3 = dirv(yaw - sg * swing * .5, lift - curl * 1.1 - .1); p3 = p2 + d3 * .45
    mesh = []
    arm = limb(np.array([sh - d1 * .15, sh + d1 * .6 + np.array([0, 0, .08]), p1, p2 + d2 * .1]), .17, .05, repeat=.7, ao0=.6, expo=1.1); arm.C[:] = (.82, .76, .7); moss_tint(arm, rng, 5, .6); mesh.append(arm)
    for k in range(4):   # claws
        spread = (k - 1.5) * .42; dd = nrm(d3 + np.array([-math.sin(yaw) * spread * .6, math.cos(yaw) * spread * .6, -.15 * abs(spread)]))
        pts = np.array([p2, p2 + dd * .22 + np.array([0, 0, .03]), p2 + dd * .42 + np.array([0, 0, -.04]), p2 + dd * .62 + np.array([0, 0, -.12])])
        c = limb(pts, .042, .006, sides=6, repeat=.3, ao0=.9); c.C[:] = (.7, .62, .55); mesh.append(c)
    # thorn splinters on forearm
    for k in range(5):
        t = .25 + k * .16; q = p1 + (p2 - p1) * t; dd = nrm(rng.randn(3) + np.array([0, 0, .8]))
        th = limb(np.array([q, q + dd * .18, q + dd * .34]), .03, .004, sides=5, repeat=.3, ao0=1); th.C[:] = (.72, .64, .56); mesh.append(th)
    return mesh

TREE_ANIMS = {'idle': 8, 'attack': 12, 'hit': 4, 'death': 12}
def gnarl_pose(name, i, n):
    u = i / max(n - 1, 1); P = {}
    if name == 'idle':
        P = dict(lift=-.35 + .04 * math.sin(2 * math.pi * i / n), swing=.45 + .03 * math.sin(2 * math.pi * i / n + 1), curl=.5 + .06 * math.sin(2 * math.pi * i / n + 2))
    elif name == 'attack':   # raise both claws, slam forward/down
        lift = np.interp(i, [0, 3, 5, 7, 9, 11], [-.35, .55, .8, -.5, -.45, -.35]); swing = np.interp(i, [0, 3, 5, 7, 9, 11], [.45, .1, -.15, 1.05, 1.0, .45])
        curl = np.interp(i, [0, 3, 5, 7, 9, 11], [.5, .2, .1, 1.0, .9, .5]); P = dict(lift=lift, swing=swing, curl=curl, reach=1.0 + .1 * (5 <= i <= 8))
    elif name == 'hit':
        k = [0, 1, .55, .15][i]; P = dict(lift=-.35 + .3 * k, swing=.45 + .2 * k, curl=.5 + .4 * k)
    else:
        P = dict(lift=-.35 - .5 * u, swing=.45 + .1 * u, curl=.5 + .9 * u)
    return P

def gnarl_frame(name, i, n, cache):
    P = gnarl_pose(name, i, n); seed = 3
    stump, upper = gnarl_tree(P, seed=seed, face=True, arm_pose=P) if name != 'death' else gnarl_tree(P, seed=seed, face=True, arm_pose=P)
    st = merge(stump); up = merge(upper)
    if name == 'hit':
        k = [0, 1, .55, .15][i]; up.xform(Tm(.0, 0, 1.2) @ Ry(.07 * k) @ Rx(.03 * k) @ Tm(0, 0, -1.2))
    if name == 'death':
        u = i / (n - 1); ang = (1 - math.cos(min(u * 1.25, 1) * math.pi / 2)) ** 1.7 * 1.5   # topples forward (+X), accelerating
        bump = .05 * math.sin(u * 20) * (u > .7) * (1 - u)
        up.xform(Tm(0, 0, 1.25) @ Ry(ang + bump) @ Tm(0, 0, -1.25)); up.xform(Tm(0, 0, 0))
        # shift fallen trunk onto the ground
        f = ang / 1.5; up.xform(Tm(.35 * f, 0, -.92 * f))
    return merge([st, up])

# ================================================================ ENVIRONMENT PROPS
def willow(seed, H=6.0):
    rng = np.random.RandomState(seed); ms = []; fr = []
    zz = np.linspace(-.1, 2.4, 22); C = np.array([[.3 * math.sin(z * 1.1 + seed), .25 * math.cos(z * .8 + seed)] for z in zz]); R = .62 - .22 * np.clip(zz / 2.4, 0, 1) ** .8 + .04 * np.sin(zz * 5)
    tr = tube(np.c_[C, zz], R, R * .92, sides=24, caps=3, hint=(1, 0, 0), ao=np.clip(.4 + zz / 1.5, .4, 1), uscale=2 * math.pi * float(R.mean()) / .9, vscale=1 / .9)
    tr.C[:] = (.78, .72, .64); tr.setmat(E_BARK); displace(tr, lambda V: .07 * (fbm3(V * 2.1, 1, 4, seed) - .5) * 2); moss_tint(tr, rng, 2.2, .9); ms.append(tr)
    for k in range(6):   # roots
        a = k * 1.05 + rng.rand() * .4; p0 = np.array([C[1][0], C[1][1], .55]); pts = wander(rng, p0 + [math.cos(a) * .2, math.sin(a) * .2, 0], [math.cos(a), math.sin(a), .1], 1.3, 6, .4, .3); pts[:, 2] = np.maximum(pts[:, 2], .05); pts[-1, 2] = .04
        r = limb(pts, .16, .03, repeat=.7, expo=1.3, ao0=.4); r.C[:] = (.8, .74, .66); moss_tint(r, rng, 1, 1); ms.append(r)
    limbs = []
    for k in range(5):
        a = k * 2 * math.pi / 5 + rng.rand() * .6; d0 = np.array([math.cos(a) * .7, math.sin(a) * .7, 1.0])
        p0 = np.array([*C[-4], 2.2]); pts = wander(rng, p0, d0, 3.0 + rng.rand() * 1.5, n=7, curl=.35, droop=.22)
        m = limb(pts, .26 - .02 * k, .045, repeat=.8, ao0=.7, expo=.9); m.C[:] = (.78, .72, .64); moss_tint(m, rng, 8, .5); ms.append(m); limbs.append(catmull(pts, 24))
    lf = []; lcol = []; lpos = []; ldir = []; lsz = []
    for L_ in limbs:
        for t in np.linspace(.25, 1.0, 9):
            p = L_[min(int(t * (len(L_) - 1)), len(L_) - 1)]
            for f in range(9):
                dx = rng.randn(2) * .25; flen = rng.uniform(1.6, 3.6) * np.clip((6.4 - p[2] * .55) / 4.5, .5, 1.1)
                n = 14; u = np.linspace(0, 1, n); sw = rng.randn(2) * .15
                P = np.stack([p[0] + dx[0] + sw[0] * u + .25 * u * np.sign(p[0] - C[-1][0]) * (1 - u), p[1] + dx[1] + sw[1] * u + .25 * u * np.sign(p[1] - C[-1][1]) * (1 - u), p[2] - flen * u ** .92], 1)
                P[:, 2] = np.maximum(P[:, 2], .12)
                fr.append(tube(P, .0075 * (1 - .6 * u) + .0025, sides=4, caps=1, color=(.2, .17, .1), ao=.9))
                nl = 26; kk = np.linspace(.05, 1, nl); idx = np.minimum((kk * (n - 1)).astype(int), n - 1)
                for s_ in (1, -1):
                    lpos.append(P[idx]); ldir.append(np.c_[s_ * rng.uniform(.3, .8, nl) * np.cos(kk * 9 + f), s_ * rng.uniform(.3, .8, nl) * np.sin(kk * 9 + f), -np.ones(nl) * rng.uniform(.5, 1.1, nl)])
                    base = np.array([.27, .40, .20]) * rng.uniform(.8, 1.2) + np.array([.10, .08, 0]) * rng.rand()
                    c = np.tile(base, (nl, 1)) * (.75 + .5 * kk[:, None])
                    if rng.rand() < .04: c = np.tile(np.array([.55, .22, .38]), (nl, 1)) * (.8 + .4 * kk[:, None])     # demonic tint: rare violet-red fronds
                    lcol.append(np.clip(c, 0, 1)); lsz.append(np.full(nl, rng.uniform(.16, .26)))
    for f_ in fr: f_.setmat(E_BARK)
    ms += fr
    lv = leaves(np.concatenate(lpos), np.concatenate(ldir), np.concatenate(lsz), np.concatenate(lcol), droop=.3, aspect=.3, seed=seed, ao=.8); lv.setmat(E_LEAF); ms.append(lv)
    ms += helix_vine(lambda z: np.array([.3 * math.sin(z * 1.1 + seed), .25 * math.cos(z * .8 + seed)]), lambda z: .5, .3, 2.2, 1.6, 1.0, rng, leaf=.1)
    return merge(ms)

def dead_tree_decor(seed):
    st, up = gnarl_tree({'lift': .2 + .2 * (seed % 3), 'swing': .6, 'curl': .3 + .3 * (seed % 2)}, seed=seed, face=False, H=3.6 + (seed % 3) * .5, arms=False, wild=1.2)
    return merge(st + up)

def stone_block(rng, c, size, tilt=0.0):
    a, b, h = size; pts = np.array([[c[0] - a / 2, c[1], c[2]], [c[0] + a / 2, c[1], c[2]]])
    m = tube(pts, h / 2, b / 2, sides=12, caps=2, hint=(0, 0, 1), power=.45, uscale=2, vscale=2); m.C[:] = np.array([.8, .8, .76]) * rng.uniform(.8, 1.15); m.setmat(E_STONE)
    displace(m, lambda V: .035 * (fbm3(V * 5, 1, 3, rng.randint(50)) - .5) * 2)
    m.xform(Tm(*c) @ Rz(rng.uniform(-.25, .25) + tilt) @ Tm(*-np.array(c))); return m

def ruin(seed, w=5.0, d=4.0, chimney=True, corner=1):
    rng = np.random.RandomState(seed); ms = []; blocks = []
    # floor of trodden mud + ash ring (hearth)
    fl = ellipsoid((0, 0, -.05), (w / 2 - .1, d / 2 - .1, .12), 24, 8, color=(.3, .24, .18)); fl.setmat(E_STONE); fl.C[:] = (.45, .38, .3); ms.append(fl)
    # stone footing: irregular blocks along the walls (gaps = collapsed)
    for (x0, y0, x1, y1) in [(-w / 2, -d / 2, w / 2, -d / 2), (-w / 2, d / 2, w / 2, d / 2), (-w / 2, -d / 2, -w / 2, d / 2), (w / 2, -d / 2, w / 2, d / 2)]:
        L = math.hypot(x1 - x0, y1 - y0); n = int(L / .62)
        for k in range(n):
            if rng.rand() < .22: continue
            t = (k + .5) / n; c = (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, .13 + rng.rand() * .1)
            sb = stone_block(rng, c, (.58, .42, .26 + rng.rand() * .16), tilt=math.atan2(y1 - y0, x1 - x0)); ms.append(sb)
            if rng.rand() < .35: ms.append(stone_block(rng, (c[0], c[1], c[2] + .26), (.5, .4, .24), tilt=math.atan2(y1 - y0, x1 - x0))); 
    # half-timbered wall remains: posts + beams + daub panels (Fachwerk)
    posts = []
    for k in range(5):
        px = -w / 2 + k * w / 4; side = corner
        for py in (-d / 2, d / 2):
            if rng.rand() < .35: continue
            hgt = rng.uniform(.5, 2.35) if (k in (0, 4) or rng.rand() < .5) else rng.uniform(.3, 1.2)
            pts = np.array([[px, py, 0], [px + rng.randn() * .05, py + rng.randn() * .03, hgt * .5], [px + rng.randn() * .12, py + rng.randn() * .1, hgt]])
            p = limb(pts, .1, .085, mat=E_TIMBER, sides=8, repeat=.8, ao0=.7, power=.6); p.C[:] = (.7, .66, .6); moss_tint(p, rng, 2.5, .5); ms.append(p); posts.append((px, py, hgt))
            if rng.rand() < .7 and hgt > .8:   # daub panel between this post and the next
                x2 = px + w / 4; ph = hgt * rng.uniform(.4, .75)
                pan = box((px + w / 8, py, ph / 2 + .15), (w / 4 - .12, .12, ph), rot=0, color=(.78, .7, .58) * np.array(1), mat=E_STONE); pan.C[:] = np.array([.9, .8, .62]) * rng.uniform(.8, 1.1)
                pan.xform(Tm(px + w / 8, py, ph * .3) @ Rx(rng.uniform(-.12, .12)) @ Tm(-(px + w / 8), -py, -ph * .3)); ms.append(pan)
    for k in range(3):    # fallen roof rafters leaning into the ruin
        x0 = rng.uniform(-w / 2, w / 2); y0 = rng.choice([-d / 2, d / 2]) * rng.uniform(.5, 1.0); top = np.array([x0, y0, rng.uniform(1.2, 2.2)])
        bot = np.array([x0 + rng.uniform(-1.2, 1.2), y0 * rng.uniform(-.2, .4), .1]); pts = np.array([bot, (bot + top) / 2 + rng.randn(3) * .05, top])
        rf = limb(pts, .07, .06, mat=E_TIMBER, sides=7, repeat=.8, ao0=.9, power=.6); rf.C[:] = (.66, .6, .54); ms.append(rf)
    if chimney:
        cx, cy = w / 2 - .5, -d / 2 + .5 if corner > 0 else d / 2 - .5
        for k in range(10):
            z = .18 + k * .26 - (0 if k < 8 else .05)
            if k > 5 and rng.rand() < .45: continue
            ms.append(stone_block(rng, (cx + rng.randn() * .04, cy + rng.randn() * .04, z), (.78 - k * .02, .66 - k * .015, .28), tilt=rng.uniform(-.2, .2)))
    # thatch + rotten straw heap
    n = 520; pos = np.c_[rng.randn(n) * w * .22 + .3, rng.randn(n) * d * .2, rng.rand(n) * .4 + .05]
    pos[:, 2] = np.maximum(pos[:, 2], .05) + .5 * np.exp(-((pos[:, 0] - .3) ** 2 / (w * .2) ** 2 + pos[:, 1] ** 2 / (d * .18) ** 2))
    dirs = nrm(rng.randn(n, 3) * [1, 1, .35] + [0, 0, .2]); cols = np.array([[.62, .52, .28]]) * rng.uniform(.5, 1.1, (n, 1)); cols[rng.rand(n) < .25] = [.3, .26, .16]
    th = leaves(pos, dirs, rng.uniform(.5, 1.1, n), cols, droop=.2, aspect=.07, seed=seed); th.setmat(E_STRAW); ms.append(th)
    # hearth stones with a faint ember glow
    for k in range(7):
        a = k * 2 * math.pi / 7; ms.append(stone_block(rng, (-w * .12 + .42 * math.cos(a), .42 * math.sin(a), .1), (.28, .24, .18)))
    em = ellipsoid((-w * .12, 0, .05), (.3, .3, .03), 14, 6, color=(.35, .06, .03)); em.setmat(E_GLOW); em.C[:] = (.45, .1, .05); ms.append(em)
    r2 = np.random.RandomState(seed + 4)
    for (px, py, hgt) in posts[:5]:
        if r2.rand() < .8: ms += helix_vine(lambda z, px=px, py=py: np.array([px, py]), lambda z: .09, .0, hgt, 2 + r2.rand() * 2, r2.rand() * 6, r2, leaf=.1)
    for k in range(7):
        ms += hanging_vine(r2, [r2.uniform(-w / 2, w / 2), r2.choice([-d / 2, d / 2]), r2.uniform(1.2, 2.2)], r2.uniform(.6, 1.4), leaf=.1)
    msh = merge(ms); moss_tint(msh, rng, 2.4, .7); return msh

def reeds(seed, n=34, rad=.5):
    rng = np.random.RandomState(seed); ms = []; pos = []; dirs = []; sz = []; cols = []
    for k in range(n):
        a = rng.rand() * 6.28; r = rad * math.sqrt(rng.rand()); base = np.array([r * math.cos(a), r * math.sin(a), 0]); h = rng.uniform(.9, 1.7)
        lean = rng.randn(2) * .22; u = np.linspace(0, 1, 7)
        P = np.stack([base[0] + lean[0] * u ** 1.7, base[1] + lean[1] * u ** 1.7, h * u], 1)
        s = tube(P, .008 * (1 - .5 * u) + .002, sides=4, caps=1, color=(.32, .42, .18)); s.setmat(E_LEAF); ms.append(s)
        if rng.rand() < .55:
            top = P[-1]; ck = tube(np.array([top - [0, 0, .28], top - [0, 0, .02]]) + 0, .028, .026, sides=8, caps=3, color=(.3, .17, .1)); ck.setmat(E_BARK); ck.C[:] = (.5, .3, .2); ms.append(ck)   # cattail
        for j in range(2):
            d = nrm(np.array([rng.randn() * .3, rng.randn() * .3, 1])); pos.append(base + np.array([0, 0, h * rng.uniform(.1, .4)])); dirs.append(d + np.array([lean[0], lean[1], 0]) * 1.5); sz.append(rng.uniform(.5, 1.0)); cols.append(np.array([.34, .5, .2]) * rng.uniform(.7, 1.2))
    lv = leaves(np.array(pos), np.array(dirs), np.array(sz), np.clip(np.array(cols), 0, 1), droop=.5, aspect=.1, seed=seed); lv.setmat(E_LEAF); ms.append(lv); return merge(ms)

def boulder(seed, s=1.0):
    rng = np.random.RandomState(seed)
    def dsp(d): return 1 + .18 * (fbm3(d * 2.2 + seed, 1, 3, seed) - .5) * 2 + .07 * (fbm3(d * 7, 1, 2, 2) - .5)
    m = ellipsoid((0, 0, .32 * s), (.62 * s, .5 * s, .38 * s), 30, 20, disp=dsp, color=(.8, .8, .76)); m.setmat(E_STONE); displace(m, lambda V: .02 * s * (fbm3(V * 9, 1, 2, 1) - .5)); moss_tint(m, rng, .8 * s, 1.1); return m

def mushrooms(seed, n=6):
    rng = np.random.RandomState(seed); ms = []
    for k in range(n):
        a = rng.rand() * 6.28; r = .3 * math.sqrt(rng.rand()); c = np.array([r * math.cos(a), r * math.sin(a), 0]); h = rng.uniform(.12, .38); cr = h * rng.uniform(.45, .8)
        stalk = tube(np.stack([c[0] + .02 * np.sin(np.linspace(0, 3, 6)), c[1] + 0 * np.linspace(0, 1, 6), h * np.linspace(0, 1, 6)], 1), .014 + .006 * h, sides=8, caps=2, color=(.8, .82, .78)); stalk.setmat(E_SHROOM); ms.append(stalk)
        cap = lathe([(0, h + cr * .45), (cr * .55, h + cr * .38), (cr, h + cr * .06), (cr * 1.02, h), (cr * .7, h - .012)], sides=18)
        cap.C[:] = np.array([.22, .52, .58] if rng.rand() < .6 else [.48, .28, .55]) * rng.uniform(.8, 1.1); cap.setmat(E_SHROOM); cap.V = cap.V + c; ms.append(cap)
    return merge(ms)

def sigil_stone(seed):
    rng = np.random.RandomState(seed); ms = []
    zz = np.linspace(0, 2.1, 20); r = .34 - .09 * np.clip(zz / 2.1, 0, 1) ** 1.5; P = np.c_[.05 * np.sin(zz * 2 + seed), 0 * zz, zz]
    st = tube(P, r * 1.0, r * .55, sides=14, caps=3, hint=(1, 0, 0), power=.7, uscale=2, vscale=2); st.C[:] = (.62, .6, .6); st.setmat(E_STONE); displace(st, lambda V: .03 * (fbm3(V * 4, 1, 3, seed) - .5) * 2)
    moss_tint(st, rng, 1.2, .8); ms.append(st)
    for k in range(5):   # carved crimson glyph strokes (emissive, thin tubes hugging the face)
        z = .55 + k * .28; a = rng.uniform(.6, 1.0)
        gx = float(np.interp(z, zz, r)) + .012
        gp = np.array([[gx, -.12, z], [gx, -.05, z + .08 * rng.randn()], [gx, .02, z - .06], [gx, .09, z + .07 * rng.randn()], [gx, .13, z]])
        g = tube(catmull(gp, 14), .011, .007, sides=5, caps=2, hint=(1, 0, 0), color=(1, .25, .12)); g.setmat(E_GLOW); ms.append(g)
    return merge(ms)

def log(seed):
    rng = np.random.RandomState(seed); P = np.stack([np.linspace(-1.3, 1.3, 16), .1 * np.sin(np.linspace(0, 3, 16)), .2 + 0 * np.linspace(0, 1, 16)], 1)
    m = tube(P, .2 - .03 * np.linspace(0, 1, 16), sides=14, caps=3, hint=(0, 0, 1), uscale=2.5, vscale=1.2); m.C[:] = (.8, .74, .66); m.setmat(E_BARK); displace(m, lambda V: .04 * (fbm3(V * 3, 1, 3, seed) - .5) * 2); moss_tint(m, rng, 1, 1.3)
    ms = [m] + [limb(np.array([[x, 0, .3], [x + .1, .2 * s, .5], [x + .25, .4 * s, .6]]), .04, .01, sides=5, repeat=.3) for x, s in ((-.4, 1), (.5, -1))]; return merge(ms)

def thicket(seed):
    rng = np.random.RandomState(seed); ms = []
    for k in range(9):
        a = rng.rand() * 6.28; p0 = np.array([.3 * math.cos(a), .3 * math.sin(a), 0]); pts = wander(rng, p0, [math.cos(a) * .6, math.sin(a) * .6, 1], 1.8, 7, .6, .12)
        v = limb(pts, .03, .008, mat=E_LEAF, sides=5, repeat=.3, ao0=.5); v.C[:] = (.2, .16, .1); ms.append(v)
        tp = catmull(pts, 14)[2:]; th = leaves(tp, nrm(rng.randn(len(tp), 3) + [0, 0, .4]), .09, np.tile([.55, .12, .1], (len(tp), 1)), droop=0, aspect=.3, seed=k); th.setmat(E_GLOW); th.C *= .5; ms.append(th)
        lp = catmull(pts, 12)[3:]; lv = leaves(lp, nrm(rng.randn(len(lp), 3) + [0, 0, .5]), .17, np.tile([.2, .3, .13], (len(lp), 1)) * rng.uniform(.7, 1.2, (len(lp), 1)), droop=.3, aspect=.6, seed=k); lv.setmat(E_LEAF); ms.append(lv)
    return merge(ms)

def fern(seed):
    rng = np.random.RandomState(seed); pos = []; dirs = []; sz = []; ms = []
    for k in range(9):
        a = k * 2.4 + rng.rand(); d = np.array([math.cos(a), math.sin(a), .8]); ln = rng.uniform(.7, 1.1); u = np.linspace(0, 1, 7)
        P = np.stack([math.cos(a) * ln * u * .7, math.sin(a) * ln * u * .7, .1 + ln * .6 * np.sin(u * 2.2) - .2 * u ** 2], 1); s = tube(P, .006, sides=4, caps=1, color=(.22, .34, .15)); s.setmat(E_LEAF); ms.append(s)
        for j in range(2, 16):
            t = j / 16; p = np.array([np.interp(t, u, P[:, c]) for c in range(3)])
            for sg in (1, -1):
                pos.append(p); dirs.append(nrm(np.array([-math.sin(a) * sg * .9 + math.cos(a) * .2, math.cos(a) * sg * .9 + math.sin(a) * .2, -.1]))); sz.append(.26 * (1 - t * .5))
    lv = leaves(np.array(pos), np.array(dirs), np.array(sz), np.tile([.25, .42, .17], (len(pos), 1)) * rng.uniform(.8, 1.2, (len(pos), 1)), droop=.1, aspect=.28, seed=seed); lv.setmat(E_LEAF); ms.append(lv); return merge(ms)

# ================================================================ NEW PROPS (session 03)
def shrine(seed):
    """Marble eye-arch shrine with verdigris bronze, red votive ribbons and a flame brazier (key art 2)."""
    rng = np.random.RandomState(seed); ms = []
    base = box((0, 0, .12), (1.7, 1.0, .24), color=(.8, .8, .76), mat=E_MARBLE); ms.append(base)
    base2 = box((0, 0, .30), (1.45, .82, .14), color=(.85, .85, .8), mat=E_MARBLE); ms.append(base2)
    for sx in (-.55, .55):                                   # fluted columns
        prof = [(.16, .37), (.13, .42), (.115, 1.5), (.13, 1.56), (.16, 1.62)]
        col = lathe(prof, sides=18, color=(.88, .88, .84)); col.V += [sx, 0, 0]; col.setmat(E_MARBLE)
        displace(col, lambda V: .008 * np.sin(np.arctan2(V[:, 1], V[:, 0] - 0) * 12)); ms.append(col)
        cap = box((sx, 0, 1.68), (.34, .34, .12), color=(.8, .82, .78), mat=E_MARBLE); ms.append(cap)
    arch = tube(catmull(np.array([[-.55, 0, 1.74], [-.4, 0, 2.02], [0, 0, 2.14], [.4, 0, 2.02], [.55, 0, 1.74]]), 26), .12, .12, sides=12, caps=2, hint=(0, 1, 0), color=(.86, .86, .82)); arch.setmat(E_MARBLE); ms.append(arch)
    key = box((0, 0, 2.2), (.16, .16, .14), rot=.78, color=(.7, .74, .7), mat=E_MARBLE); ms.append(key)
    eye = ellipsoid((0, -.02, 1.92), (.30, .10, .17), 24, 16, color=(.16, .17, .18)); eye.setmat(E_STONE); ms.append(eye)   # carved eye socket
    iris = ellipsoid((0, -.10, 1.92), (.10, .05, .10), 16, 12, color=(.1, .1, .12)); iris.setmat(E_EYE); iris.C[:] = (.2, .16, .1); ms.append(iris)
    lid = tube(catmull(np.array([[-.30, -.06, 1.92], [0, -.10, 2.06], [.30, -.06, 1.92]]), 16), .03, .03, sides=8, caps=2, hint=(0, 1, 0), color=(.5, .55, .5)); lid.setmat(E_MARBLE); ms.append(lid)
    for k in range(5):                                       # torn red votive ribbons
        x0 = -.22 + k * .11; ln = rng.uniform(.5, .95)
        rb = ribbon(np.array([[x0, -.12, 1.86], [x0 + rng.randn() * .04, -.14, 1.86 - ln * .5], [x0 + rng.randn() * .07, -.13, 1.86 - ln]]), .06, side=(1, 0, 0), color=(.55, .1, .12), mat=E_ROBE); ms.append(rb)
    bowl = lathe([(.0, .42), (.20, .44), (.26, .52), (.24, .58), (.18, .60)], sides=18, color=(.45, .5, .42)); bowl.setmat(E_MARBLE); bowl.C[:] = (.4, .46, .4); ms.append(bowl)
    flame = ellipsoid((0, 0, .72), (.14, .14, .22), 14, 12, color=(1, .6, .2)); flame.setmat(E_GLOW); flame.C[:] = (1, .55, .18); ms.append(flame)
    fl2 = ellipsoid((0, 0, .82), (.07, .07, .16), 12, 10, color=(1, .85, .4)); fl2.setmat(E_RUNE); ms.append(fl2)
    m = merge(ms); moss_tint(m, rng, .5, .5); return m

def menhir(seed):
    """Tall basalt standing stone with glowing gold rune glyphs (key art 8)."""
    rng = np.random.RandomState(seed); ms = []
    H = 2.5 + .3 * (seed % 3); zz = np.linspace(0, H, 22); r = .40 - .12 * np.clip(zz / H, 0, 1) ** 1.3
    P = np.c_[.06 * np.sin(zz * 1.6 + seed), .04 * np.cos(zz * 1.2 + seed), zz]
    st = tube(P, r, r * .62, sides=12, caps=3, hint=(1, 0, 0), power=.6, uscale=2, vscale=2); st.C[:] = (.5, .5, .52); st.setmat(E_PLAZA)
    displace(st, lambda V: .04 * (fbm3(V * 3.4, 1, 3, seed) - .5) * 2); moss_tint(st, rng, .8, .7); ms.append(st)
    for k in range(6):                                       # gold rune strokes hugging the front face
        z = .5 + k * (H - .9) / 6; gx = float(np.interp(z, zz, r)) + .015
        gp = np.array([[gx, -.14, z], [gx, -.05, z + .12], [gx, .03, z - .05], [gx, .10, z + .10], [gx, .15, z + .02]])
        g = tube(catmull(gp, 12), .014, .009, sides=5, caps=2, hint=(1, 0, 0), color=(1, .75, .3)); g.setmat(E_RUNE); ms.append(g)
        if k % 2 == 0:
            ring = tube(np.array([[gx, -.09 + .18 * math.cos(a), z + .1 + .09 * math.sin(a)] for a in np.linspace(0, 6.283, 20)]), .008, .008, sides=5, caps=0, hint=(1, 0, 0), color=(1, .75, .3)); ring.setmat(E_RUNE); ms.append(ring)
    return merge(ms)

def statue(seed):
    """Hooded robed votive statue in weathered stone (key art 8, plaza ring)."""
    rng = np.random.RandomState(seed); ms = []
    ped = box((0, 0, .15), (.7, .7, .3), color=(.6, .6, .6), mat=E_PLAZA); ms.append(ped)
    zz = np.linspace(.3, 1.7, 18); r = .30 - .10 * np.clip((zz - .3) / 1.4, 0, 1) ** 1.2
    robe = tube(np.c_[.02 * np.sin(zz * 2), 0 * zz, zz], r, r * .8, sides=16, caps=3, hint=(1, 0, 0), power=.8, color=(.62, .62, .6)); robe.setmat(E_PLAZA)
    displace(robe, lambda V: .02 * (fbm3(V * 5, 1, 3, seed) - .5)); ms.append(robe)
    hood = ellipsoid((.02, 0, 1.78), (.20, .18, .22), 20, 16, color=(.58, .58, .58)); hood.setmat(E_PLAZA)
    dd = hood.V - np.array([.02, 0, 1.78]); fc = nrm(dd)[hood.F].mean(1); hood.F = hood.F[fc[:, 0] < .55]; hood.smooth_normals(); ms.append(hood)
    face = ellipsoid((.10, 0, 1.74), (.10, .10, .12), 14, 10, color=(.2, .2, .22)); face.setmat(E_STONE); ms.append(face)   # shadowed void
    for sx in (-.16, .16):                                   # folded arms
        arm = tube(catmull(np.array([[sx, .1, 1.3], [sx * .5, .2, 1.05], [0, .22, .95]]), 12), .07, .05, sides=8, caps=2, color=(.6, .6, .6)); arm.setmat(E_PLAZA); ms.append(arm)
    m = merge(ms); moss_tint(m, rng, 1.0, .6); return m

def grave(seed):
    """Tilted grave slab with a marker and a cluster of violet grave-flowers."""
    rng = np.random.RandomState(seed); ms = []
    slab = box((0, 0, .08), (1.1, .55, .16), rot=rng.uniform(-.2, .2), color=(.55, .55, .55), mat=E_PLAZA); ms.append(slab)
    mk = box((-.45, 0, .35), (.12, .4, .55), rot=rng.uniform(-.15, .15), color=(.6, .6, .6), mat=E_PLAZA); ms.append(mk)
    pos = []; dirs = []; sz = []; cols = []
    for k in range(16):
        a = rng.rand() * 6.28; r = .5 * math.sqrt(rng.rand()); p = np.array([r * math.cos(a) + .3, r * math.sin(a), .05])
        pos.append(p); dirs.append(nrm(np.array([rng.randn() * .3, rng.randn() * .3, 1]))); sz.append(rng.uniform(.12, .2))
        cols.append(np.array([.5, .25, .6]) * rng.uniform(.7, 1.2))
    lv = leaves(np.array(pos), np.array(dirs), np.array(sz), np.clip(np.array(cols), 0, 1), droop=.2, aspect=.5, seed=seed); lv.setmat(E_LEAF); ms.append(lv)
    m = merge(ms); moss_tint(m, rng, .4, .5); return m

# ================================================================ CHOIR WRAITH (caster enemy)
def wraith(P):
    """Floating bone-masked chorister in a tattered robe; golden sonic-ring caster (key art 9)."""
    rng = np.random.RandomState(11); ms = []
    bob = P.get('bob', 1.5); lean = P.get('lean', 0); lift_ = P.get('lift', 0); hood = P.get('hood', 0)
    zz = np.linspace(0, 1.5, 20); r = .34 * (1 - .55 * np.clip(zz / 1.5, 0, 1) ** 1.4) + .05
    body = tube(np.c_[.03 * np.sin(zz * 2), 0 * zz, zz], r, r * .85, sides=18, caps=3, hint=(1, 0, 0), power=.85, color=(.16, .15, .18)); body.setmat(E_ROBE)
    displace(body, lambda V: .03 * (fbm3(V * 4, 1, 3, 4) - .5))
    hem = body.V[:, 2] < .25; body.C = np.where(hem[:, None], np.array([.12, .11, .14]), body.C); ms.append(body)
    shoulders = ellipsoid((0, 0, 1.42), (.30, .26, .16), 18, 12, color=(.18, .17, .2)); shoulders.setmat(E_ROBE); ms.append(shoulders)
    hd = ellipsoid((.06, 0, 1.62 + hood * .02), (.16, .15, .19), 20, 16, color=(.2, .19, .22)); hd.setmat(E_ROBE)
    dd = hd.V - np.array([.06, 0, 1.62]); fc = nrm(dd)[hd.F].mean(1); hd.F = hd.F[fc[:, 0] < .6]; hd.smooth_normals(); ms.append(hd)
    mask = ellipsoid((.16, 0, 1.60), (.11, .10, .13), 16, 12, color=(.85, .82, .72)); mask.setmat(E_BONE); ms.append(mask)
    beak = tube(catmull(np.array([[.24, 0, 1.58], [.34, 0, 1.52], [.40, 0, 1.44]]), 10), .045 * (1 - np.linspace(0, .8, 10)), sides=8, caps=2, hint=(0, 0, 1), color=(.8, .78, .68)); beak.setmat(E_BONE); ms.append(beak)
    for sx in (-.05, .05):
        eye = ellipsoid((.22, sx, 1.64), (.028, .022, .03), 10, 8, color=(.4, .9, .5)); eye.setmat(E_SOUL); ms.append(eye)
    for sx in (-1, 1):                                       # sleeve arms; right raises to cast
        lift = lift_ if sx > 0 else lift_ * .3
        pts = np.array([[sx * .24, .05, 1.35], [sx * .34, .12, 1.15 + lift * .3], [sx * .30, .2, .95 + lift * .55]])
        arm = tube(catmull(pts, 12), .09, .05, sides=10, caps=2, color=(.17, .16, .19)); arm.setmat(E_ROBE); ms.append(arm)
        hand = ellipsoid(pts[-1] + [0, .04, -.02], (.05, .05, .06), 10, 8, color=(.8, .78, .68)); hand.setmat(E_BONE); ms.append(hand)
    m = merge(ms)
    M = Tm(0, 0, bob) @ Ry(lean) @ Rx(P.get('roll', 0)); m.xform(M); return m

def wraith_anim(name, i, n):
    t = i / n; P = {}
    if name == 'idle': P.update(bob=1.5 + .08 * math.sin(2 * math.pi * t), lean=.06 * math.sin(2 * math.pi * t + 1), lift=.05 + .05 * math.sin(2 * math.pi * t))
    elif name == 'attack':
        a = np.interp(i, [0, 3, 5, 8, n - 1], [0, .3, 1, .6, 0]); P.update(bob=1.5 + .1 * a, lean=-.15 * a, lift=a, hood=.2 * a)
    elif name == 'hit': k = [0, .8, .4, 0][min(i, 3)]; P.update(bob=1.5 + .05 * k, lean=-.3 * k, roll=.3 * k, lift=.2 * k)
    elif name == 'death':
        u = i / (n - 1); P.update(bob=1.5 * (1 - u ** 1.5) + .2 * u, lean=.8 * u, roll=1.2 * u ** 1.3, lift=.3 * (1 - u), hood=-.3 * u)
    return P

# ================================================================ HERALD OF THE ABYSS (boss)
def herald(P):
    """Porcelain multi-arm idol with a gear core, floating over the pit (key art 1)."""
    ms = []; spin = P.get('spin', 0); flare = P.get('flare', 0); tilt = P.get('tilt', 0)
    lower = lathe([(0, 0), (.22, .1), (.30, .5), (.24, 1.0), (.16, 1.4)], sides=20, color=(.12, .12, .15)); lower.setmat(E_ROBE); ms.append(lower)
    core = lathe([(.0, 1.4), (.30, 1.45), (.34, 1.6), (.30, 1.78), (.0, 1.82)], sides=24, color=(.9, .88, .84)); core.setmat(E_PORC); ms.append(core)
    for k in range(12):                                      # gear teeth around the core
        a = k * math.pi / 6 + spin * .3
        tooth = box((.34 * math.cos(a), .34 * math.sin(a), 1.61), (.1, .08, .14), rot=a, color=(.85, .8, .6), mat=E_PORC); ms.append(tooth)
    heart = ellipsoid((0, 0, 1.61), (.16 + .04 * flare, .16 + .04 * flare, .16 + .04 * flare), 18, 14, color=(1, .8, .35)); heart.setmat(E_RUNE); ms.append(heart)
    head = ellipsoid((0, 0, 2.02), (.16, .15, .20), 20, 16, color=(.92, .9, .86)); head.setmat(E_PORC); ms.append(head)   # faceless porcelain
    for k in range(4):                                       # four porcelain arms, radial, animated spread
        a = k * math.pi / 2 + spin; spread = .5 + .5 * flare
        base = np.array([.28 * math.cos(a), .28 * math.sin(a), 1.7])
        mid = base + np.array([.5 * math.cos(a) * spread, .5 * math.sin(a) * spread, .25 - .1 * flare])
        tip = mid + np.array([.45 * math.cos(a) * spread, .45 * math.sin(a) * spread, -.35 + .5 * flare])
        arm = tube(catmull(np.array([base, mid, tip]), 14), .07, .045, sides=10, caps=2, color=(.9, .88, .84)); arm.setmat(E_PORC); ms.append(arm)
        joint = ellipsoid(mid, (.07, .07, .07), 10, 8, color=(.8, .75, .55)); joint.setmat(E_PORC); ms.append(joint)
        for f in range(3):                                   # claw fingers
            fa = a + (f - 1) * .3
            fp = np.array([tip, tip + np.array([.12 * math.cos(fa), .12 * math.sin(fa), -.08]), tip + np.array([.2 * math.cos(fa), .2 * math.sin(fa), -.16])])
            fg = tube(catmull(fp, 8), .02, .008, sides=6, caps=2, color=(.88, .86, .82)); fg.setmat(E_PORC); ms.append(fg)
    m = merge(ms); M = Tm(0, 0, P.get('bob', 1.0)) @ Rz(tilt); m.xform(M); return m

def herald_anim(name, i, n):
    t = i / n; P = {}
    if name == 'idle': P.update(spin=2 * math.pi * t, bob=1.0 + .1 * math.sin(2 * math.pi * t), flare=.1 + .08 * math.sin(2 * math.pi * t))
    elif name == 'attack': a = np.interp(i, [0, 4, 7, 10, n - 1], [0, .4, 1, .7, .1]); P.update(spin=2 * math.pi * t * 2, bob=1.0 + .2 * a, flare=a, tilt=.1 * a)
    elif name == 'hit': k = [0, .7, .3, 0][min(i, 3)]; P.update(spin=0, bob=1.0 + .05 * k, flare=.3 * k, tilt=.2 * k)
    elif name == 'death': u = i / (n - 1); P.update(spin=u * 4, bob=1.0 * (1 - u ** 1.4) + .1 * u, flare=.5 * (1 - u), tilt=1.4 * u ** 1.2)
    return P

# ================================================================ drivers
def sprite(mesh, mats, W, H, ax, ay, rot=0.0, trans=None, ss=2, rim=(.55, .8, .75), **kw):
    m = mesh.copy(); 
    if rot: m.xform(Rz(rot))
    t = None
    if trans is not None:
        t = trans.copy(); t.xform(Rz(rot)) if rot else None
    return render(m, trans=t, mats=mats, cam=Cam(W, H, ax, ay, ss=ss), rim_color=rim, **kw)

def save_strip(frames, path): to_png(np.concatenate(frames, 1), path)

def do_mosquito(out, mats, only=None):
    W, H, AX, AY = 232, 232, 116, 176; meta = dict(frame_w=W, frame_h=H, anchor=[AX, AY], anims={'fly': dict(frames=8, fps=16, loop=True), 'attack': dict(frames=12, fps=18, loop=False), 'hit': dict(frames=4, fps=12, loop=False), 'death': dict(frames=12, fps=14, loop=False)})
    os.makedirs(out, exist_ok=True); t0 = time.time()
    for nm, info in meta['anims'].items():
        n = info['frames']; ms = [mosquito(mosquito_anim(nm, i, n)) for i in range(n)]
        for d in range(8):
            fr = []
            for (o, t) in ms:
                m = o.copy(); m.xform(Rz(d * math.pi / 4)); tt = t.copy(); tt.xform(Rz(d * math.pi / 4))
                fr.append(render(m, trans=tt, mats=mats, cam=Cam(W, H, AX, AY, ss=2), rim_color=(.8, .35, .4), outline=(.05, .02, .04)))
            save_strip(fr, os.path.join(out, '%s_%d.png' % (nm, d)))
        print('mosquito', nm, round(time.time() - t0, 1), flush=True)
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)

def do_gnarl(out, mats):
    W, H, AX, AY = 440, 460, 220, 390; meta = dict(frame_w=W, frame_h=H, anchor=[AX, AY], anims={k: dict(frames=v, fps=(8 if k == 'idle' else 14), loop=(k == 'idle')) for k, v in TREE_ANIMS.items()})
    os.makedirs(out, exist_ok=True); t0 = time.time()
    for nm, n in TREE_ANIMS.items():
        ms = [gnarl_frame(nm, i, n, None) for i in range(n)]
        for d in range(8):
            fr = []
            for m in ms:
                mm = m.copy(); mm.xform(Rz(d * math.pi / 4)); fr.append(render(mm, mats=mats, cam=Cam(W, H, AX, AY, ss=2), rim_color=(.6, .3, .5)))
            save_strip(fr, os.path.join(out, '%s_%d.png' % (nm, d)))
        print('gnarl', nm, round(time.time() - t0, 1), flush=True)
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)

PROPS = {  # name: (builder, canvas W,H, anchor, rotations)
    'willow': (lambda s: willow(s), 640, 700, (320, 520), range(4)),
    'deadtree': (lambda s: dead_tree_decor(s), 380, 420, (190, 360), range(4)),
    'ruin_a': (lambda s: ruin(11, 5.0, 4.0, True, 1), 460, 400, (230, 300), [0]),
    'ruin_b': (lambda s: ruin(23, 3.6, 3.6, True, -1), 380, 380, (190, 290), [0]),
    'ruin_c': (lambda s: ruin(37, 4.6, 2.6, False, 1), 420, 340, (210, 250), [0]),
    'reeds': (lambda s: reeds(s), 140, 170, (70, 130), range(4)),
    'boulder': (lambda s: boulder(s, .7 + .35 * (s % 3)), 160, 120, (80, 85), range(4)),
    'mushrooms': (lambda s: mushrooms(s), 90, 80, (45, 56), range(3)),
    'sigil': (lambda s: sigil_stone(s), 120, 190, (60, 150), range(2)),
    'log': (lambda s: log(s), 200, 110, (100, 80), range(2)),
    'thicket': (lambda s: thicket(s), 150, 150, (75, 120), range(3)),
    'fern': (lambda s: fern(s), 120, 90, (60, 66), range(3)),
    'shrine': (lambda s: shrine(s), 260, 320, (130, 270), [0]),
    'menhir': (lambda s: menhir(s), 160, 300, (80, 250), range(2)),
    'statue': (lambda s: statue(s), 160, 260, (80, 210), range(2)),
    'grave': (lambda s: grave(s), 180, 120, (90, 90), range(2))}

def do_wraith(out, mats):
    W, H, AX, AY = 240, 260, 120, 210
    meta = dict(frame_w=W, frame_h=H, anchor=[AX, AY], anims={'idle': dict(frames=12, fps=12, loop=True), 'attack': dict(frames=12, fps=16, loop=False), 'hit': dict(frames=4, fps=12, loop=False), 'death': dict(frames=12, fps=14, loop=False)})
    os.makedirs(out, exist_ok=True); t0 = time.time()
    for nm, info in meta['anims'].items():
        n = info['frames']; ms = [wraith(wraith_anim(nm, i, n)) for i in range(n)]
        for d in range(8):
            fr = []
            for m in ms:
                mm = m.copy(); mm.xform(Rz(d * math.pi / 4)); fr.append(render(mm, mats=mats, cam=Cam(W, H, AX, AY, ss=2), rim_color=(.9, .75, .4), outline=(.05, .04, .06)))
            save_strip(fr, os.path.join(out, '%s_%d.png' % (nm, d)))
        print('wraith', nm, round(time.time() - t0, 1), flush=True)
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)

def do_herald(out, mats):
    W, H, AX, AY = 420, 420, 210, 330
    meta = dict(frame_w=W, frame_h=H, anchor=[AX, AY], anims={'idle': dict(frames=16, fps=10, loop=True), 'attack': dict(frames=16, fps=14, loop=False), 'hit': dict(frames=4, fps=12, loop=False), 'death': dict(frames=16, fps=12, loop=False)})
    os.makedirs(out, exist_ok=True); t0 = time.time()
    for nm, info in meta['anims'].items():
        n = info['frames']; ms = [herald(herald_anim(nm, i, n)) for i in range(n)]
        for d in range(8):
            fr = []
            for m in ms:
                mm = m.copy(); mm.xform(Rz(d * math.pi / 4)); fr.append(render(mm, mats=mats, cam=Cam(W, H, AX, AY, ss=2), rim_color=(1, .8, .45), outline=(.06, .05, .07)))
            save_strip(fr, os.path.join(out, '%s_%d.png' % (nm, d)))
        print('herald', nm, round(time.time() - t0, 1), flush=True)
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)
def do_props(out, mats, only=None):
    os.makedirs(out, exist_ok=True); meta = {}; t0 = time.time()
    for nm, (fn, W, H, (ax, ay), vs) in PROPS.items():
        if only and nm not in only: continue
        files = []
        for v in vs:
            mesh = fn(v + 1); rot = (v * math.pi / 2 + .3) if nm in ('willow', 'deadtree', 'reeds', 'boulder', 'log', 'thicket', 'fern', 'mushrooms') else 0
            img = sprite(mesh, mats, W, H, ax, ay, rot=rot, ss=2 if nm not in ('willow',) else 2, rim=(.45, .72, .7))
            f = '%s_%d.png' % (nm, v); to_png(img, os.path.join(out, f)); files.append(f)
        meta[nm] = dict(files=files, w=W, h=H, anchor=[ax, ay]); print('prop', nm, round(time.time() - t0, 1), flush=True)
    p = os.path.join(out, 'props.json')
    old = json.load(open(p)) if os.path.exists(p) else {}; old.update(meta); json.dump(old, open(p, 'w'), indent=1)

if __name__ == '__main__':
    out = sys.argv[1]; what = sys.argv[2:] or ['mosquito', 'gnarlroot', 'props']; mats = env_mats()
    if 'mosquito' in what: do_mosquito(os.path.join(out, 'mosquito'), mats)
    if 'gnarlroot' in what: do_gnarl(os.path.join(out, 'gnarlroot'), mats)
    if 'props' in what: do_props(os.path.join(out, 'env'), mats)
    if 'wraith' in what: do_wraith(os.path.join(out, 'wraith'), mats)
    if 'herald' in what: do_herald(os.path.join(out, 'herald'), mats)
    for w in what:
        if w.startswith('prop:'): do_props(os.path.join(out, 'env'), mats, only=w[5:].split(','))
