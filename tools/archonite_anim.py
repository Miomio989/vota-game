"""Archonite animation: gait/attack/hit/death generators, physics (hair, chlamys cape, pteruges, pennon)
and the sprite renderer. Usage: python archonite_anim.py <out_dir> [anim ...]"""
import sys, os, json, math, time
import numpy as np
from archonite import *

FRAME_W, FRAME_H, ANCHOR = 272, 256, (136, 200)
ANIMS = {  # name: (frames, fps, loop)
    'idle': (16, 10, True), 'walk': (16, 15, True), 'run': (16, 20, True),
    'attack': (16, 20, False), 'hit': (8, 16, False), 'death': (16, 12, False)}
S_ = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))

# ------------------------------------------------------------------ gait
GAIT = {'walk': dict(duty=.62, T=16 / 15., speed=1.10, leff=.795, clr=.075, arm=.36, dL=.47, yaw=.11, lean=.03, hipk=.05),
        'run': dict(duty=.38, T=16 / 20., speed=3.00, leff=.745, clr=.15, arm=.80, dL=.34, yaw=.18, lean=.15, hipk=.14)}
def _foot(c, g, s_off):
    cc = (c + s_off) % 1.0; d = g['duty']; L = g['speed'] * d * g['T']
    if cc < d:
        st = cc / d; x = L / 2 - L * st; heel = S_((st - .55) / .45)
        pitch = .75 * heel - .28 * (1 - S_(st / .2)); z = .15 + .06 * heel; stance = True
    else:
        sw = (cc - d) / (1 - d); e = .5 - .5 * math.cos(math.pi * sw); x = -L / 2 + L * e
        z = .15 + .06 * (1 - S_(sw * 2.2)) + g['clr'] * math.sin(math.pi * sw) ** 1.3
        pitch = float(np.interp(sw, [0, .3, .7, 1], [.75, .32, .02, -.28])); stance = False
    return x, z, pitch, stance, L
def hip_height(c, g):
    def hz(cc):
        best = None
        for off in (0.0, .5):
            x, z, p, st, L = _foot(cc, g, off)
            if st:
                h = z + math.sqrt(max(g['leff'] ** 2 - x * x, 0)); best = h if best is None else min(best, h)
        return best
    v = hz(c)
    if v is not None: return v
    # flight: interpolate between last support and next support with a ballistic arc
    cs = np.linspace(0, 1, 401); vals = [hz(k) for k in cs]
    xs = [k for k, a in zip(cs, vals) if a is not None]; ys = [a for a in vals if a is not None]
    xs2 = np.array(xs + [x + 1 for x in xs]); ys2 = np.array(ys + ys)
    prev = xs2[xs2 <= c + 1e-9][-1] if (xs2 <= c + 1e-9).any() else xs2[0] - 1; nxt = xs2[xs2 >= c][0]
    base = np.interp(c, [prev, nxt], [np.interp(prev, xs2, ys2), np.interp(nxt, xs2, ys2)])
    return base + .035 * math.sin(math.pi * (c - prev) / max(nxt - prev, 1e-6))

def gait_pose(kind, i, n):
    g = GAIT[kind]; c = i / n; P = {}
    fl = _foot(c, g, 0.0); fr_ = _foot(c, g, .5)
    hz = hip_height(c, g); ph = 2 * math.pi * c
    P['pp'] = (0.0, .016 * math.sin(ph), hz - .97)
    P['pr'] = (-g['yaw'] * math.cos(ph), g['lean'], .045 * math.sin(ph) * (1 if kind == 'walk' else .8))
    P['sr'] = (g['yaw'] * 1.35 * math.cos(ph), -g['lean'] * .3 + .02 * math.cos(2 * ph), -.03 * math.sin(ph))
    P['hr'] = (-g['yaw'] * .6 * math.cos(ph), -g['lean'] * .6, 0)
    P['footL'] = ((fl[0], .085, fl[1]), fl[2], 0.0); P['footR'] = ((fr_[0], -.085, fr_[1]), fr_[2], 0.0)
    P['swingL'] = -g['arm'] * math.cos(ph); P['dL'] = g['dL']
    bob = .018 * math.sin(2 * ph)
    if kind == 'walk': P['grip'] = (.30, -.28, -.12 + bob); P['sel'] = .72; P['saz'] = .10
    else: P['grip'] = (.27, -.27, -.20 + bob); P['sel'] = .36; P['saz'] = .06
    P['lt'] = .55
    return P, np.array([-g['speed'] * 1.0, 0, 0])

def idle_pose(i, n):
    c = i / n; ph = 2 * math.pi * c
    P = dict(pp=(0, .010 * math.sin(ph), -.010 * (.5 - .5 * math.cos(ph))), pr=(.02 * math.sin(ph), .03, .012 * math.sin(ph)),
             sr=(0, .018 * math.sin(ph), 0), hr=(.07 * math.sin(ph), -.012 * math.sin(ph + .6), 0),
             footL=((.075, .105, .15), 0, .0), footR=((-.05, -.105, .15), 0, -.05))
    P['swingL'] = .05 + .03 * math.sin(ph); P['dL'] = .50 + .01 * math.sin(ph); P['grip'] = (.30, -.28, -.12 + .008 * math.sin(ph)); P['sel'] = .72 + .012 * math.sin(ph); P['saz'] = .10
    return P, np.zeros(3)

# ------------------------------------------------------------------ keyframed actions
KEYS = ['px', 'py', 'pz', 'pyaw', 'ppitch', 'proll', 'cyaw', 'cpitch', 'croll', 'hyaw', 'hpitch', 'gx', 'gy', 'gz', 'sel', 'saz', 'lw', 'lt', 'lfx', 'lfz', 'lfp', 'rfx', 'rfz', 'rfp', 'swL', 'frel', 'dL']
def K(**k):
    base = dict(px=0, py=0, pz=0, pyaw=0, ppitch=.03, proll=0, cyaw=0, cpitch=0, croll=0, hyaw=0, hpitch=0, gx=.30, gy=-.28, gz=-.12, sel=.72, saz=.10,
                lw=0, lt=.55, lfx=.075, lfz=.15, lfp=0, rfx=-.05, rfz=.15, rfp=0, swL=.05, frel=0, dL=.5)
    base.update(k); return base
def interp_keys(keys, t):
    ks = sorted(keys); 
    if t <= ks[0]: return dict(keys[ks[0]])
    if t >= ks[-1]: return dict(keys[ks[-1]])
    for a, b in zip(ks[:-1], ks[1:]):
        if a <= t <= b:
            u = S_((t - a) / (b - a)); return {k: keys[a][k] * (1 - u) + keys[b][k] * u for k in keys[a]}
def keys_to_pose(d, lfy=.105, rfy=-.105):
    P = dict(pp=(d['px'], d['py'], d['pz']), pr=(d['pyaw'], d['ppitch'], d['proll']), sr=(d['cyaw'], d['cpitch'], d['croll']), hr=(d['hyaw'], d['hpitch'], 0),
             footL=((d['lfx'], lfy, d['lfz']), d['lfp'], 0.0), footR=((d['rfx'], rfy, d['rfz']), d['rfp'], -.05 + 0.0), grip=(d['gx'], d['gy'], d['gz']), sel=d['sel'], saz=d['saz'],
             lshaft=d['lw'], lt=d['lt'], swingL=d['swL'], frel=d['frel'], dL=d['dL'], loff=(.02, 0, .07 * d['frel']))
    return P

ATTACK = {0: K(), 2: K(px=-.06, pz=-.04, pyaw=-.25, cyaw=-.2, gx=.12, gy=-.30, gz=-.08, sel=.45, lw=.6, lfx=.10, rfx=-.07, hyaw=.1),
          4: K(px=-.12, pz=-.09, pyaw=-.50, cyaw=-.38, cpitch=.05, hyaw=.28, gx=-.02, gy=-.33, gz=-.02, sel=.20, saz=.16, lw=1, lfx=.14, lfz=.04, rfx=-.10, hpitch=.04),
          5: K(px=-.02, pz=-.13, pyaw=-.28, cyaw=-.14, cpitch=.08, gx=.18, gy=-.31, gz=-.03, sel=.16, saz=.10, lw=1, lfx=.34, lfz=.13, lfp=.15, rfx=-.16, rfp=.2, hyaw=.1),
          6: K(px=.22, pz=-.16, pyaw=.18, cyaw=.18, cpitch=.12, gx=.50, gy=-.24, gz=-.02, sel=.12, saz=.04, lw=1, lfx=.66, lfz=.15, lfp=-.1, rfx=-.26, rfp=.55, hyaw=-.12),
          7: K(px=.31, pz=-.17, pyaw=.38, cyaw=.30, cpitch=.14, gx=.64, gy=-.19, gz=-.01, sel=.10, saz=.02, lw=1, lfx=.68, lfz=.03, rfx=-.31, rfp=.62, hyaw=-.2),
          9: K(px=.33, pz=-.17, pyaw=.40, cyaw=.31, cpitch=.14, gx=.66, gy=-.18, gz=-.01, sel=.10, saz=.02, lw=1, lfx=.68, lfz=.0, rfx=-.32, rfp=.64, hyaw=-.2),
          12: K(px=.15, pz=-.09, pyaw=.16, cyaw=.12, cpitch=.06, gx=.45, gy=-.24, gz=-.05, sel=.30, saz=.08, lw=.5, lfx=.40, lfz=.06, rfx=-.18, rfp=.2),
          15: K(px=.01, pz=-.01, gx=.31, gy=-.28, gz=-.12, sel=.7, saz=.1, lfx=.09, rfx=-.05)}
HIT = {0: K(), 2: K(px=-.16, pz=-.06, ppitch=-.16, cpitch=-.28, hpitch=-.40, hyaw=.2, gx=.34, gy=-.32, gz=-.02, sel=.95, swL=.6, lfx=.05, rfx=-.10, pyaw=-.14, cyaw=-.18),
       4: K(px=-.12, pz=-.05, ppitch=-.10, cpitch=-.20, hpitch=-.28, gx=.32, gy=-.30, gz=-.08, sel=.85, swL=.45, pyaw=-.08, cyaw=-.1),
       7: K(px=-.01, pz=-.01)}
DEATH = {0: K(), 3: K(pz=-.20, ppitch=.15, cpitch=.28, hpitch=.25, gz=-.2, gx=.2, sel=.9, swL=.25, lfx=.05, rfx=-.08, px=-.04),
         6: K(px=-.20, pz=-.50, ppitch=-.25, cpitch=.12, hpitch=.1, gz=-.38, gx=.05, gy=-.30, sel=1.2, swL=.1, frel=.3, lfx=.03, rfx=-.10, px_=0),
         9: K(px=-.42, pz=-.74, ppitch=-1.10, cpitch=-.02, hpitch=-.15, gz=-.5, gx=-.02, gy=-.32, sel=1.4, swL=.15, frel=.85, lfx=.0, rfx=-.1, hyaw=.15),
         12: K(px=-.52, pz=-.84, ppitch=-1.50, cpitch=-.05, hpitch=-.2, gz=-.5, gx=-.02, gy=-.32, sel=1.5, swL=.05, frel=1.0, hyaw=.25),
         15: K(px=-.52, pz=-.84, ppitch=-1.52, cpitch=-.05, hpitch=-.22, gz=-.5, gx=-.02, gy=-.32, sel=1.5, swL=.04, frel=1.0, hyaw=.28)}
for d_ in DEATH.values(): d_.pop('px_', None)

def spear_drop(i, n, Mhand):
    """Death: spear leaves the hand at frame 4 and falls onto the ground beside the hero."""
    f0, f1 = 4, 11
    end = np.eye(4); ang = .55; end[:3, 0] = [math.cos(ang), math.sin(ang), 0]; end[:3, 1] = [-math.sin(ang), math.cos(ang), 0]; end[:3, 3] = [-.1, -.62, .022]
    if i <= f0: return None
    t = np.clip((i - f0) / (f1 - f0), 0, 1); u = t * t * (1.3 - .3 * t)
    if t >= 1: return end
    M = Mhand * (1 - u) + end * u; R = M[:3, :3]; U, _, Vt = np.linalg.svd(R); M[:3, :3] = U @ Vt
    M[2, 3] = max(M[2, 3], .022); return M

def action_pose(name, i, n):
    keys = {'attack': ATTACK, 'hit': HIT, 'death': DEATH}[name]
    return keys_to_pose(interp_keys(keys, i)), np.zeros(3)

def get_pose(name, i, n):
    if name == 'idle': return idle_pose(i, n)
    if name in GAIT: return gait_pose(name, i, n)
    return action_pose(name, i, n)

# ------------------------------------------------------------------ dynamics
class Dynamics:
    def __init__(s, spear_len_head=1.04):
        rng = np.random.RandomState(7)
        # hair locks: roots on the skull sides/back; rest chains fall behind/around the neck
        s.hair = []
        n_lock = 21; ang = np.linspace(.62 * math.pi, 1.38 * math.pi, n_lock) + rng.randn(n_lock) * .02
        for k, a in enumerate(ang):
            el = .15 + .35 * rng.rand(); root = np.array([-.004 + .1 * math.cos(a) * math.cos(el), .083 * math.sin(a) * math.cos(el), 1.636 + .113 * math.sin(el)])
            out = nrm(np.array([math.cos(a), math.sin(a), 0]))
            L = .58 + .14 * rng.rand() + .06 * math.cos(a - math.pi) ** 2; npart = 10; seg = L / (npart - 1)
            pos = [root + out * .012]
            for j in range(1, npart):
                t = j / (npart - 1); pos.append(root + out * (.02 + .018 * j) * np.array([1, 1, 0]) + np.array([0, 0, -seg * j]) + np.array([-.01 * j * (abs(math.cos(a))), 0, 0]) * .5)
            pos = np.array(pos); s.hair.append(dict(root=root, a=a, sim=VSim(pos, [(j, j + 1) for j in range(npart - 1)], damp=.955), w=.034 + .01 * rng.rand(), shade=.85 + .3 * rng.rand()))
        # cape (chlamys) cloth grid hanging from shoulders at the back
        R, C = 13, 6; s.cR, s.cC = R, C
        yy = np.linspace(-.145, .145, C); zz = np.linspace(1.43, .78, R)
        g = np.array([[(-.12 - .012 * r, y * (1 + .1 * r / R), zz[r]) for y in yy] for r in range(R)])
        s.cape_rest = g.copy(); links = []
        idx = lambda r, c: r * C + c
        for r in range(R):
            for c in range(C):
                if c + 1 < C: links.append((idx(r, c), idx(r, c + 1)))
                if r + 1 < R: links.append((idx(r, c), idx(r + 1, c)))
                if r + 1 < R and c + 1 < C: links.append((idx(r, c), idx(r + 1, c + 1))); links.append((idx(r, c + 1), idx(r + 1, c)))
        s.cape = VSim(g.reshape(-1, 3), links, damp=.965)
        # pteruges: leather straps around the hips
        s.pter = []; n_p = 14
        for k in range(n_p):
            a = 2 * math.pi * (k + .5) / n_p; root = np.array([.118 * math.cos(a), .168 * math.sin(a), 1.0])
            out = nrm(np.array([math.cos(a) / .118, math.sin(a) / .168, 0])); pos = np.array([root + out * (.008 + .01 * j) + np.array([0, 0, -.05 * j]) for j in range(5)])
            s.pter.append(dict(root=root, sim=VSim(pos, [(j, j + 1) for j in range(4)], damp=.93), a=a))
        # pennon on the spear head
        pos = np.array([[0, 0, 0]] * 7, float); s.pen = None
        s.pen_len = .06

    def _caps(s, S, A):
        Mp, Mc, Mh = A['Mp'], A['Mchest'], A['Mhead']; tf = lambda M, p: (M @ np.append(p, 1))[:3]
        caps = [(tf(Mp, [0, 0, .93]), tf(Mp, [0, 0, 1.08]), .13), (tf(Mc, [0, 0, 1.10]), tf(Mc, [0, 0, 1.40]), .118),
                (tf(Mc, [0, -.155, 1.41]), tf(Mc, [0, .155, 1.41]), .052), (tf(Mh, [0, 0, 1.46]), tf(Mh, [0, 0, 1.56]), .048), (tf(Mh, [0, 0, 1.60]), tf(Mh, [0, 0, 1.66]), .1)]
        for sgn in (1, -1):
            H, K_, A_ = A['feet'][sgn]; caps += [(H, K_, .098), (K_, A_, .062)]
            E, W, _ = A['hands'][sgn]
        return caps

    def step(s, S, A, wind, dt, prev):
        tf = lambda M, p: (M @ np.append(p, 1))[:3]
        Mh, Mc, Mp = A['Mhead'], A['Mchest'], A['Mp']
        pins = dict(hair=[tf(Mh, h['root'] + np.array([0, 0, 0])) for h in s.hair], hair2=[tf(Mh, h['sim'].p[0] * 0 + s.hair[i]['sim'].p[0] * 0 + h['root'] + (h['sim'].p[1] - h['sim'].p[0]) * 0) for i, h in enumerate(s.hair)],
                    cape=[tf(Mc, s.cape_rest[0, c]) for c in range(s.cC)], cape2=[tf(Mc, s.cape_rest[1, c]) for c in range(s.cC)],
                    pter=[tf(Mp, p['root']) for p in s.pter])
        caps = s._caps(S, A); Msp = A['Msp']; head_pt = tf(Msp, [1.03, 0, 0])
        if s.pen is None:
            back = nrm(-Msp[:3, 0] + np.array([0, 0, -.3])); pos = np.array([head_pt + back * s.pen_len * j for j in range(7)])
            s.pen = VSim(pos, [(j, j + 1) for j in range(6)], damp=.93)
        pins['pen'] = head_pt
        if prev is None: prev = pins
        sub = 4
        for q in range(1, sub + 1):
            u = q / sub; lerp_ = lambda a, b: [np.asarray(x) * (1 - u) + np.asarray(y) * u for x, y in zip(a, b)]
            for k, h in enumerate(s.hair):
                tgt = lerp_(prev['hair'], pins['hair'])[k]; tgt2 = tgt + (Mh[:3, :3] @ (h['root'] * 0 + np.array([-math.cos(h['a']) * .0, 0, 0]) ))
                h['sim'].step(dt / sub, [([0], tgt[None], 1.0)], wind, caps, iters=7)
            ct = np.array(lerp_(prev['cape'], pins['cape'])); ct2 = np.array(lerp_(prev['cape2'], pins['cape2']))
            s.cape.step(dt / sub, [(np.arange(s.cC), ct, 1.0), (np.arange(s.cC, 2 * s.cC), ct2, .55)], wind * 1.4, caps, iters=7)
            ptg = lerp_(prev['pter'], pins['pter'])
            for k, p in enumerate(s.pter): p['sim'].step(dt / sub, [([0], ptg[k][None], 1.0)], wind * .5, caps, iters=5)
            s.pen.step(dt / sub, [([0], (prev['pen'] * (1 - u) + pins['pen'] * u)[None], 1.0)], wind * 1.2, [], iters=5)
        return pins

    def meshes(s, S, A):
        out = []
        # hair
        for h in s.hair:
            P_ = h['sim'].p; n = len(P_); t = np.linspace(0, 1, n); tt = np.linspace(0, 1, 3 * n - 2)
            path = np.stack([np.interp(tt, t, P_[:, k]) for k in range(3)], 1)
            u = np.linspace(0, 1, len(path)); k_ = np.array([.25, .5, .25]); path[1:-1] = (path[:-2] * k_[0] + path[1:-1] * k_[1] + path[2:] * k_[2])
            wd = h['w'] * (1 - .55 * u ** 1.5) + .004; col = (HAIR[None] * (.72 + .5 * u[:, None]) * h['shade'])
            col[:, :] = np.clip(col, 0, 1.15)
            m = tube(path, wd * .30, wd, sides=8, caps=3, hint=(1, 0, 0), color=col, ao=.45 + .55 * u, vscale=1.5); m.setmat(M_HAIR); out.append(m)
        # cape
        Rg = s.cape.p.reshape(s.cR, s.cC, 3); m = loft_rings(Rg, vscale=1.0)
        ru = np.repeat(np.linspace(0, 1, s.cR), s.cC); cu = np.tile(np.linspace(0, 1, s.cC), s.cR)
        border = np.clip((ru - .90) * 10, 0, 1) * (1 - .3 * np.abs(cu - .5)) + np.clip((np.abs(cu - .5) * 2 - .9) * 10, 0, 1) * .8; border = np.clip(border, 0, 1)
        col = SAPH[None] * (1 - border[:, None]) * (.75 + .5 * (1 - ru)[:, None] + .12 * np.sin(cu[:, None] * 25)) + GOLD[None] * border[:, None]
        m.C = col; m.fm[:] = M_CAPE; m.AO = .55 + .45 * (1 - ru); m.smooth_normals(); out.append(m)
        # pteruges: leather straps around the hips
        s.pter = []; n_p = 14
        for k in range(n_p):
            a = 2 * math.pi * (k + .5) / n_p; root = np.array([.118 * math.cos(a), .168 * math.sin(a), 1.0])
            out = nrm(np.array([math.cos(a) / .118, math.sin(a) / .168, 0])); pos = np.array([root + out * (.008 + .01 * j) + np.array([0, 0, -.05 * j]) for j in range(5)])
            s.pter.append(dict(root=root, sim=VSim(pos, [(j, j + 1) for j in range(4)], damp=.93), a=a))
        # pennon on the spear head
        pos = np.array([[0, 0, 0]] * 7, float); s.pen = None
        s.pen_len = .06

    def _caps(s, S, A):
        Mp, Mc, Mh = A['Mp'], A['Mchest'], A['Mhead']; tf = lambda M, p: (M @ np.append(p, 1))[:3]
        caps = [(tf(Mp, [0, 0, .93]), tf(Mp, [0, 0, 1.08]), .13), (tf(Mc, [0, 0, 1.10]), tf(Mc, [0, 0, 1.40]), .118),
                (tf(Mc, [0, -.155, 1.41]), tf(Mc, [0, .155, 1.41]), .052), (tf(Mh, [0, 0, 1.46]), tf(Mh, [0, 0, 1.56]), .048), (tf(Mh, [0, 0, 1.60]), tf(Mh, [0, 0, 1.66]), .1)]
        for sgn in (1, -1):
            H, K_, A_ = A['feet'][sgn]; caps += [(H, K_, .098), (K_, A_, .062)]
            E, W, _ = A['hands'][sgn]
        return caps

    def step(s, S, A, wind, dt, prev):
        tf = lambda M, p: (M @ np.append(p, 1))[:3]
        Mh, Mc, Mp = A['Mhead'], A['Mchest'], A['Mp']
        pins = dict(hair=[tf(Mh, h['root'] + np.array([0, 0, 0])) for h in s.hair], hair2=[tf(Mh, h['sim'].p[0] * 0 + s.hair[i]['sim'].p[0] * 0 + h['root'] + (h['sim'].p[1] - h['sim'].p[0]) * 0) for i, h in enumerate(s.hair)],
                    cape=[tf(Mc, s.cape_rest[0, c]) for c in range(s.cC)], cape2=[tf(Mc, s.cape_rest[1, c]) for c in range(s.cC)],
                    pter=[tf(Mp, p['root']) for p in s.pter])
        caps = s._caps(S, A); Msp = A['Msp']; head_pt = tf(Msp, [1.03, 0, 0])
        if s.pen is None:
            back = nrm(-Msp[:3, 0] + np.array([0, 0, -.3])); pos = np.array([head_pt + back * s.pen_len * j for j in range(7)])
            s.pen = VSim(pos, [(j, j + 1) for j in range(6)], damp=.93)
        pins['pen'] = head_pt
        if prev is None: prev = pins
        sub = 4
        for q in range(1, sub + 1):
            u = q / sub; lerp_ = lambda a, b: [np.asarray(x) * (1 - u) + np.asarray(y) * u for x, y in zip(a, b)]
            for k, h in enumerate(s.hair):
                tgt = lerp_(prev['hair'], pins['hair'])[k]; tgt2 = tgt + (Mh[:3, :3] @ (h['root'] * 0 + np.array([-math.cos(h['a']) * .0, 0, 0]) ))
                h['sim'].step(dt / sub, [([0], tgt[None], 1.0)], wind, caps, iters=7)
            ct = np.array(lerp_(prev['cape'], pins['cape'])); ct2 = np.array(lerp_(prev['cape2'], pins['cape2']))
            s.cape.step(dt / sub, [(np.arange(s.cC), ct, 1.0), (np.arange(s.cC, 2 * s.cC), ct2, .55)], wind * 1.4, caps, iters=7)
            ptg = lerp_(prev['pter'], pins['pter'])
            for k, p in enumerate(s.pter): p['sim'].step(dt / sub, [([0], ptg[k][None], 1.0)], wind * .5, caps, iters=5)
            s.pen.step(dt / sub, [([0], (prev['pen'] * (1 - u) + pins['pen'] * u)[None], 1.0)], wind * 1.2, [], iters=5)
        return pins

    def meshes(s, S, A):
        out = []
        # hair
        for h in s.hair:
            P_ = h['sim'].p; n = len(P_); t = np.linspace(0, 1, n); tt = np.linspace(0, 1, 3 * n - 2)
            path = np.stack([np.interp(tt, t, P_[:, k]) for k in range(3)], 1)
            u = np.linspace(0, 1, len(path)); k_ = np.array([.25, .5, .25]); path[1:-1] = (path[:-2] * k_[0] + path[1:-1] * k_[1] + path[2:] * k_[2])
            wd = h['w'] * (1 - .55 * u ** 1.5) + .004; col = (HAIR[None] * (.72 + .5 * u[:, None]) * h['shade'])
            col[:, :] = np.clip(col, 0, 1.15)
            m = tube(path, wd * .30, wd, sides=8, caps=3, hint=(1, 0, 0), color=col, ao=.45 + .55 * u, vscale=1.5); m.setmat(M_HAIR); out.append(m)
        # cape
        Rg = s.cape.p.reshape(s.cR, s.cC, 3); m = loft_rings(Rg, vscale=1.0)
        ru = np.repeat(np.linspace(0, 1, s.cR), s.cC); cu = np.tile(np.linspace(0, 1, s.cC), s.cR)
        border = np.clip(np.maximum(np.abs(cu - .5) * 2 - .82, 0) * 8, 0, 1) + np.clip((ru - .93) * 14, 0, 1); border = np.clip(border, 0, 1)
        col = SAPH[None] * (1 - border[:, None]) * (.8 + .4 * (1 - ru)[:, None]) + GOLD[None] * border[:, None]
        m.C = col; m.fm = np.where(border[m.F].mean(1) > .5, M_GOLD, M_CAPE); m.AO = .55 + .45 * (1 - ru); m.smooth_normals(); out.append(m)
        # pteruges
        for p in s.pter:
            P_ = p['sim'].p; path = np.stack([np.interp(np.linspace(0, 1, 9), np.linspace(0, 1, 5), P_[:, k]) for k in range(3)], 1)
            u = np.linspace(0, 1, 9); side = nrm(np.cross(path[-1] - path[0], [0, 0, 1]) + 1e-6 * np.array([0, 1, 0]))
            col = IVORY[None] * (1 - (u > .82)[:, None]) + GOLD[None] * (u > .82)[:, None]
            m = tube(path, .006, .034 - .006 * u, sides=8, caps=2, hint=nrm(np.array([path[0][0], path[0][1], 0]) + 1e-6), color=col, ao=.6 + .4 * u); m.setmat(M_LEATHER); m.C = np.where(u[:, None].repeat(sides_(m, len(u)), 0) > .82, GOLD[None], IVORY[None]) if False else m.C
            out.append(m)
        # pennon
        P_ = s.pen.p; u = np.linspace(0, 1, 7); rb = ribbon(P_, .07 * (1 - u * .35), side=(0, 0, 1), color=CRIMSON[None] * (1 - u[:, None]) + GOLD[None] * u[:, None] * .6 + CRIMSON[None] * 0, mat=M_CAPE)
        out.append(rb)
        return out

def sides_(m, n): return 1

# ------------------------------------------------------------------ build all frames (poses + dynamics), render
def frame_meshes(name, parts_merged, spear, dyn, i, n, prev, fps, wind_scale=1.0):
    P, wind = get_pose(name, i, n)
    S, A = pose_rig(P)
    pins = dyn.step(S, A, wind * wind_scale, 1.0 / fps, prev)
    body = pose_mesh(parts_merged, S)
    Msp = A['Msp']
    if name == 'death':
        mm = spear_drop(i, n, Msp); Msp = Msp if mm is None else mm
    sp = spear.copy(); sp.xform(Msp)
    return merge([body, sp] + dyn.meshes(S, A)), pins

def run_anim(name, out_dir, mats, parts_merged, spear, dirs=range(8), ss=2, preview=False):
    n, fps, loop = ANIMS[name]; dyn = Dynamics(); prev = None; meshes = []
    warm = {'idle': n * 3, 'walk': n * 3, 'run': n * 3}.get(name, 30)
    # warm-up so hair/cloth have settled (loops use the last cycle; actions start from the idle pose)
    for w in range(warm):
        if loop: _, prev = frame_meshes(name, parts_merged, spear, dyn, w % n, n, prev, fps)
        else:
            _, prev = frame_meshes('idle', parts_merged, spear, dyn, w % 16, 16, prev, 10)
    for i in range(n):
        m, prev = frame_meshes(name, parts_merged, spear, dyn, i, n, prev, fps); meshes.append(m)
    cam = Cam(FRAME_W, FRAME_H, ANCHOR[0], ANCHOR[1], ss=ss)
    os.makedirs(out_dir, exist_ok=True)
    for d in dirs:
        frames = []
        for m in meshes:
            mm = m.copy(); mm.xform(Rz(d * math.pi / 4)); frames.append(render(mm, mats=mats, cam=cam, rim_color=(.95, .82, .5), exposure=1.0))
        strip = np.concatenate(frames, 1); to_png(strip, os.path.join(out_dir, '%s_%d.png' % (name, d)))
    return n

if __name__ == '__main__':
    out = sys.argv[1]; names = sys.argv[2:] or list(ANIMS)
    t0 = time.time(); parts = build_meshes(); mats = make_materials(); merged = merge(list(parts.values())); spear = build_spear()
    for nm in names:
        run_anim(nm, out, mats, merged, spear); print(nm, 'done', round(time.time() - t0, 1), flush=True)
    meta = {'frame_w': FRAME_W, 'frame_h': FRAME_H, 'anchor': list(ANCHOR),
            'anims': {k: dict(frames=v[0], fps=v[1], loop=v[2]) for k, v in ANIMS.items()},
            'walk_speed': GAIT['walk']['speed'], 'run_speed': GAIT['run']['speed']}
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)
