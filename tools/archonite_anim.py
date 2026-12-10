"""Archonite animation + secondary dynamics (hair locks, crimson chlamys, spear pennon) and sprite renderer.
v0.00.00.3: clean rewrite (removed dead duplicated blocks and the pteruges skirt straps - the hero now
wears a one-piece leotard). Added weight-shift idle, cast / charge / kneel actions, richer hair.
Usage: python archonite_anim.py <out_dir> [anim ...]"""
import sys, os, json, math, time
import numpy as np
from archonite import *

FRAME_W, FRAME_H, ANCHOR = 304, 280, (152, 216)
RENDER_SCALE = PX_PER_M * 1.18          # larger hero presence (Diablo II read at 720p)
ANIMS = {  # name: (frames, fps, loop)
    'idle': (16, 10, True), 'walk': (16, 15, True), 'run': (16, 20, True),
    'attack': (16, 20, False), 'hit': (8, 16, False), 'death': (16, 12, False),
    'cast': (12, 16, False), 'charge': (12, 24, False), 'kneel': (16, 12, False)}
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
    """Contrapposto: slow weight shift onto one hip, soft knee, breath in the chest, gaze drift."""
    c = i / n; ph = 2 * math.pi * c
    shift = math.sin(ph * .5)                      # one full weight transfer per loop
    P = dict(pp=(.004 * math.sin(ph), .014 * shift, -.008 * (.5 - .5 * math.cos(ph))),
             pr=(.02 * math.sin(ph), .03, .05 * shift),
             sr=(.03 * math.sin(ph), .020 * math.sin(ph) - .012, -.035 * shift),   # breath + counter-tilt
             hr=(.08 * math.sin(ph * .5 + .4), -.014 * math.sin(ph + .6), .02 * shift))
    P['footL'] = ((.075, .105, .15), 0, .0)
    P['footR'] = ((-.05 - .02 * max(shift, 0), -.105, .15), 0, -.05)   # right knee softens when weighted
    P['swingL'] = .05 + .03 * math.sin(ph); P['dL'] = .50 + .01 * math.sin(ph)
    P['grip'] = (.30, -.28, -.12 + .008 * math.sin(ph)); P['sel'] = .72 + .012 * math.sin(ph); P['saz'] = .10
    return P, np.zeros(3)

# ------------------------------------------------------------------ keyframed actions
KEYS = ['px', 'py', 'pz', 'pyaw', 'ppitch', 'proll', 'cyaw', 'cpitch', 'croll', 'hyaw', 'hpitch', 'gx', 'gy', 'gz', 'sel', 'saz', 'lw', 'lt', 'lfx', 'lfz', 'lfp', 'rfx', 'rfz', 'rfp', 'swL', 'frel', 'dL']
def K(**k):
    base = dict(px=0, py=0, pz=0, pyaw=0, ppitch=.03, proll=0, cyaw=0, cpitch=0, croll=0, hyaw=0, hpitch=0, gx=.30, gy=-.28, gz=-.12, sel=.72, saz=.10,
                lw=0, lt=.55, lfx=.075, lfz=.15, lfp=0, rfx=-.05, rfz=.15, rfp=0, swL=.05, frel=0, dL=.5)
    base.update(k); return base
def interp_keys(keys, t):
    ks = sorted(keys)
    if t <= ks[0]: return dict(keys[ks[0]])
    if t >= ks[-1]: return dict(keys[ks[-1]])
    for a, b in zip(ks[:-1], ks[1:]):
        if a <= t <= b:
            u = S_((t - a) / (b - a)); return {k: keys[a][k] * (1 - u) + keys[b][k] * u for k in keys[a]}
def keys_to_pose(d, lfy=.105, rfy=-.105):
    P = dict(pp=(d['px'], d['py'], d['pz']), pr=(d['pyaw'], d['ppitch'], d['proll']), sr=(d['cyaw'], d['cpitch'], d['croll']), hr=(d['hyaw'], d['hpitch'], 0),
             footL=((d['lfx'], lfy, d['lfz']), d['lfp'], 0.0), footR=((d['rfx'], rfy, d['rfz']), d['rfp'], -.05), grip=(d['gx'], d['gy'], d['gz']), sel=d['sel'], saz=d['saz'],
             lshaft=d['lw'], lt=d['lt'], swingL=d['swL'], frel=d['frel'], dL=d['dL'], loff=(.02, 0, .07 * d['frel']))
    return P

ATTACK = {0: K(), 2: K(px=-.06, pz=-.04, pyaw=-.25, cyaw=-.2, gx=.12, gy=-.30, gz=-.08, sel=.45, lw=.6, lfx=.10, rfx=-.07, hyaw=.1),
          4: K(px=-.13, pz=-.10, pyaw=-.52, cyaw=-.40, cpitch=.05, hyaw=.28, gx=-.04, gy=-.33, gz=-.02, sel=.18, saz=.16, lw=1, lfx=.14, lfz=.04, rfx=-.11, hpitch=.04),
          5: K(px=-.02, pz=-.13, pyaw=-.28, cyaw=-.14, cpitch=.08, gx=.18, gy=-.31, gz=-.03, sel=.15, saz=.10, lw=1, lfx=.34, lfz=.13, lfp=.15, rfx=-.16, rfp=.2, hyaw=.1),
          6: K(px=.24, pz=-.17, pyaw=.20, cyaw=.20, cpitch=.13, gx=.52, gy=-.24, gz=-.02, sel=.11, saz=.04, lw=1, lfx=.68, lfz=.15, lfp=-.1, rfx=-.28, rfp=.58, hyaw=-.12),
          7: K(px=.33, pz=-.18, pyaw=.40, cyaw=.32, cpitch=.15, gx=.66, gy=-.19, gz=-.01, sel=.09, saz=.02, lw=1, lfx=.70, lfz=.03, rfx=-.33, rfp=.64, hyaw=-.2),
          9: K(px=.34, pz=-.18, pyaw=.42, cyaw=.33, cpitch=.15, gx=.68, gy=-.18, gz=-.01, sel=.09, saz=.02, lw=1, lfx=.70, lfz=.0, rfx=-.34, rfp=.66, hyaw=-.2),
          12: K(px=.15, pz=-.09, pyaw=.16, cyaw=.12, cpitch=.06, gx=.45, gy=-.24, gz=-.05, sel=.30, saz=.08, lw=.5, lfx=.40, lfz=.06, rfx=-.18, rfp=.2),
          15: K(px=.01, pz=-.01, gx=.31, gy=-.28, gz=-.12, sel=.7, saz=.1, lfx=.09, rfx=-.05)}
HIT = {0: K(), 2: K(px=-.16, pz=-.06, ppitch=-.16, cpitch=-.28, hpitch=-.40, hyaw=.2, gx=.34, gy=-.32, gz=-.02, sel=.95, swL=.6, lfx=.05, rfx=-.10, pyaw=-.14, cyaw=-.18),
       4: K(px=-.12, pz=-.05, ppitch=-.10, cpitch=-.20, hpitch=-.28, gx=.32, gy=-.30, gz=-.08, sel=.85, swL=.45, pyaw=-.08, cyaw=-.1),
       7: K(px=-.01, pz=-.01)}
DEATH = {0: K(), 3: K(pz=-.20, ppitch=.15, cpitch=.28, hpitch=.25, gz=-.2, gx=.2, sel=.9, swL=.25, lfx=.05, rfx=-.08, px=-.04),
         6: K(px=-.20, pz=-.50, ppitch=-.25, cpitch=.12, hpitch=.1, gz=-.38, gx=.05, gy=-.30, sel=1.2, swL=.1, frel=.3, lfx=.03, rfx=-.10),
         9: K(px=-.42, pz=-.74, ppitch=-1.10, cpitch=-.02, hpitch=-.15, gz=-.5, gx=-.02, gy=-.32, sel=1.4, swL=.15, frel=.85, lfx=.0, rfx=-.1, hyaw=.15),
         12: K(px=-.52, pz=-.84, ppitch=-1.50, cpitch=-.05, hpitch=-.2, gz=-.5, gx=-.02, gy=-.32, sel=1.5, swL=.05, frel=1.0, hyaw=.25),
         15: K(px=-.52, pz=-.84, ppitch=-1.52, cpitch=-.05, hpitch=-.22, gz=-.5, gx=-.02, gy=-.32, sel=1.5, swL=.04, frel=1.0, hyaw=.28)}
# Radiant Nova: raise the spear, arch, then drive it down as the ring bursts
CAST = {0: K(), 3: K(gx=.20, gy=-.24, gz=.06, sel=1.15, lw=.8, lt=.75, cpitch=-.10, hpitch=-.18, pz=-.02),
        5: K(gx=.16, gy=-.22, gz=.14, sel=1.45, lw=1, lt=.85, cpitch=-.20, hpitch=-.30, pz=.02, swL=.2),
        7: K(gx=.30, gy=-.26, gz=-.10, sel=.30, lw=.7, lt=.6, cpitch=.22, hpitch=.18, pz=-.10, lfx=.12, rfx=-.12, swL=.5),
        9: K(gx=.30, gy=-.27, gz=-.12, sel=.55, lw=.3, cpitch=.10, hpitch=.06, pz=-.05),
        11: K()}
# Celestial Charge: deep coil then a long piercing lunge
CHARGE = {0: K(), 2: K(px=-.16, pz=-.14, pyaw=-.55, cyaw=-.42, gx=-.06, gy=-.32, gz=-.04, sel=.14, lw=1, lfx=.10, lfz=.05, rfx=-.12, hyaw=.25, cpitch=.06),
          4: K(px=.10, pz=-.20, pyaw=-.10, cyaw=.05, gx=.34, gy=-.28, gz=-.04, sel=.10, lw=1, lfx=.50, lfz=.12, rfx=-.30, rfp=.5, hyaw=-.05, cpitch=.14),
          6: K(px=.42, pz=-.22, pyaw=.42, cyaw=.34, gx=.72, gy=-.20, gz=-.02, sel=.07, saz=.02, lw=1, lfx=.78, lfz=.05, lfp=-.1, rfx=-.40, rfp=.7, hyaw=-.2, cpitch=.16),
          8: K(px=.44, pz=-.22, pyaw=.44, cyaw=.35, gx=.74, gy=-.19, gz=-.02, sel=.07, lw=1, lfx=.80, lfz=.02, rfx=-.42, rfp=.72, hyaw=-.2),
          11: K(px=.05, pz=-.03, gx=.32, gy=-.28, gz=-.12, sel=.68, lfx=.12, rfx=-.06)}
# Kneel (shrine interaction): sink onto one knee, head bowed, spear planted beside
KNEEL = {0: K(), 4: K(pz=-.22, ppitch=.10, cpitch=.12, hpitch=.22, gx=.26, gy=-.30, gz=-.20, sel=1.25, lfx=.10, lfz=.10, rfx=-.12, rfz=.06, frel=.4, swL=.15),
         8: K(pz=-.40, ppitch=.16, cpitch=.18, hpitch=.34, gx=.24, gy=-.32, gz=-.34, sel=1.42, lfx=.14, lfz=.06, lfp=.3, rfx=-.16, rfz=.02, frel=.9, swL=.1),
         12: K(pz=-.42, ppitch=.16, cpitch=.18, hpitch=.36, gx=.24, gy=-.32, gz=-.36, sel=1.45, lfx=.14, lfz=.06, lfp=.3, rfx=-.16, rfz=.02, frel=1.0, swL=.1),
         15: K(pz=-.42, ppitch=.16, cpitch=.18, hpitch=.36, gx=.24, gy=-.32, gz=-.36, sel=1.45, lfx=.14, lfz=.06, lfp=.3, rfx=-.16, rfz=.02, frel=1.0, swL=.1)}

def spear_drop(i, n, Mhand):
    f0, f1 = 4, 11
    end = np.eye(4); ang = .55; end[:3, 0] = [math.cos(ang), math.sin(ang), 0]; end[:3, 1] = [-math.sin(ang), math.cos(ang), 0]; end[:3, 3] = [-.1, -.62, .022]
    if i <= f0: return None
    t = np.clip((i - f0) / (f1 - f0), 0, 1); u = t * t * (1.3 - .3 * t)
    if t >= 1: return end
    M = Mhand * (1 - u) + end * u; R = M[:3, :3]; U, _, Vt = np.linalg.svd(R); M[:3, :3] = U @ Vt
    M[2, 3] = max(M[2, 3], .022); return M

def action_pose(name, i, n):
    keys = {'attack': ATTACK, 'hit': HIT, 'death': DEATH, 'cast': CAST, 'charge': CHARGE, 'kneel': KNEEL}[name]
    return keys_to_pose(interp_keys(keys, i)), np.zeros(3)

def get_pose(name, i, n):
    if name == 'idle': return idle_pose(i, n)
    if name in GAIT: return gait_pose(name, i, n)
    return action_pose(name, i, n)

# ------------------------------------------------------------------ secondary dynamics
class Dynamics:
    def __init__(s):
        rng = np.random.RandomState(7)
        # hair: 26 back/side locks + 4 face-framing fringe locks; wavy rest chains, root->tip gradient
        s.hair = []
        n_lock = 26; ang = np.linspace(.60 * math.pi, 1.40 * math.pi, n_lock) + rng.randn(n_lock) * .02
        for k, a in enumerate(ang):
            el = .12 + .38 * rng.rand(); root = np.array([-.004 + .1 * math.cos(a) * math.cos(el), .083 * math.sin(a) * math.cos(el), 1.636 + .113 * math.sin(el)])
            out = nrm(np.array([math.cos(a), math.sin(a), 0]))
            L = .52 + .22 * rng.rand() + .08 * math.cos(a - math.pi) ** 2; npart = 11; seg = L / (npart - 1)
            wave = rng.uniform(1.8, 3.0); ph = rng.uniform(0, 6.28); amp = .022 + .016 * rng.rand()
            pos = [root + out * .012]
            for j in range(1, npart):
                t = j / (npart - 1)
                sway = math.sin(t * wave * math.pi + ph) * amp * t
                pos.append(root + out * (.02 + .020 * j) * np.array([1, 1, 0]) + np.array([sway, sway * .6, -seg * j]) + np.array([-.012 * j * abs(math.cos(a)), 0, 0]) * .5)
            pos = np.array(pos)
            s.hair.append(dict(root=root, a=a, sim=VSim(pos, [(j, j + 1) for j in range(npart - 1)], damp=.955), w=.038 + .014 * rng.rand(), shade=.82 + .16 * rng.rand(), fringe=False))
        for sgn in (1, -1):                                   # face-framing strands swept BACK behind the ears
            for k in range(2):
                a = sgn * (.44 + .13 * k) * math.pi
                root = np.array([-.004 + .096 * math.cos(a), .079 * math.sin(a), 1.695])
                out = nrm(np.array([math.cos(a), math.sin(a), 0]))
                L = .26 + .06 * k; npart = 8; seg = L / (npart - 1)
                pos = np.array([root + out * .008 + np.array([-.007 * j, out[1] * .005 * j, -seg * j]) for j in range(npart)])
                s.hair.append(dict(root=root, a=a, sim=VSim(pos, [(j, j + 1) for j in range(npart - 1)], damp=.94), w=.017 + .005 * rng.rand(), shade=.86 + .12 * rng.rand(), fringe=True))
        # crimson chlamys from the shoulders
        R, C = 13, 6; s.cR, s.cC = R, C
        yy = np.linspace(-.145, .145, C); zz = np.linspace(1.43, .78, R)
        g = np.array([[(-.12 - .012 * r, y * (1 + .1 * r / R), zz[r]) for y in yy] for r in range(R)])
        s.cape_rest = g.copy(); links = []; idx = lambda r, c: r * C + c
        for r in range(R):
            for c in range(C):
                if c + 1 < C: links.append((idx(r, c), idx(r, c + 1)))
                if r + 1 < R: links.append((idx(r, c), idx(r + 1, c)))
                if r + 1 < R and c + 1 < C: links.append((idx(r, c), idx(r + 1, c + 1))); links.append((idx(r, c + 1), idx(r + 1, c)))
        s.cape = VSim(g.reshape(-1, 3), links, damp=.965)
        s.pen = None; s.pen_len = .06

    def _caps(s, S, A):
        Mp, Mc, Mh = A['Mp'], A['Mchest'], A['Mhead']; tf = lambda M, p: (M @ np.append(p, 1))[:3]
        caps = [(tf(Mp, [0, 0, .93]), tf(Mp, [0, 0, 1.08]), .13), (tf(Mc, [0, 0, 1.10]), tf(Mc, [0, 0, 1.40]), .118),
                (tf(Mc, [0, -.155, 1.41]), tf(Mc, [0, .155, 1.41]), .052), (tf(Mh, [0, 0, 1.46]), tf(Mh, [0, 0, 1.56]), .048), (tf(Mh, [0, 0, 1.60]), tf(Mh, [0, 0, 1.66]), .1)]
        for sgn in (1, -1):
            H, K_, A_ = A['feet'][sgn]; caps += [(H, K_, .098), (K_, A_, .062)]
        return caps

    def step(s, S, A, wind, dt, prev):
        tf = lambda M, p: (M @ np.append(p, 1))[:3]
        Mh, Mc = A['Mhead'], A['Mchest']
        pins = dict(hair=[tf(Mh, h['root']) for h in s.hair],
                    cape=[tf(Mc, s.cape_rest[0, c]) for c in range(s.cC)], cape2=[tf(Mc, s.cape_rest[1, c]) for c in range(s.cC)])
        caps = s._caps(S, A); Msp = A['Msp']; head_pt = tf(Msp, [1.02, 0, 0])
        if s.pen is None:
            back = nrm(-Msp[:3, 0] + np.array([0, 0, -.3])); pos = np.array([head_pt + back * s.pen_len * j for j in range(7)])
            s.pen = VSim(pos, [(j, j + 1) for j in range(6)], damp=.93)
        pins['pen'] = head_pt
        if prev is None: prev = pins
        sub = 4
        for q in range(1, sub + 1):
            u = q / sub; lerp_ = lambda a, b: [np.asarray(x) * (1 - u) + np.asarray(y) * u for x, y in zip(a, b)]
            for k, h in enumerate(s.hair):
                tgt = lerp_(prev['hair'], pins['hair'])[k]
                h['sim'].step(dt / sub, [([0], tgt[None], 1.0)], wind * (0.5 if h['fringe'] else 1.0), caps, iters=7)
            ct = np.array(lerp_(prev['cape'], pins['cape'])); ct2 = np.array(lerp_(prev['cape2'], pins['cape2']))
            s.cape.step(dt / sub, [(np.arange(s.cC), ct, 1.0), (np.arange(s.cC, 2 * s.cC), ct2, .55)], wind * 1.4, caps, iters=7)
            s.pen.step(dt / sub, [([0], (prev['pen'] * (1 - u) + pins['pen'] * u)[None], 1.0)], wind * 1.2, [], iters=5)
        return pins

    def meshes(s, S, A):
        out = []
        for h in s.hair:
            P_ = h['sim'].p; n = len(P_); t = np.linspace(0, 1, n); tt = np.linspace(0, 1, 3 * n - 2)
            path = np.stack([np.interp(tt, t, P_[:, k]) for k in range(3)], 1)
            u = np.linspace(0, 1, len(path)); k_ = np.array([.25, .5, .25]); path[1:-1] = (path[:-2] * k_[0] + path[1:-1] * k_[1] + path[2:] * k_[2])
            wd = h['w'] * (1 - .55 * u ** 1.5) + .004
            col = (HAIR[None] * (1 - u[:, None]) + HAIR_TIP[None] * u[:, None]) * (.78 + .30 * u[:, None]) * h['shade']
            col = np.clip(col, 0, 1.15)
            m = tube(path, wd * .30, wd, sides=8, caps=3, hint=(1, 0, 0), color=col, ao=.45 + .55 * u, vscale=1.5); m.setmat(M_HAIR); out.append(m)
        Rg = s.cape.p.reshape(s.cR, s.cC, 3); m = loft_rings(Rg, vscale=1.0)
        ru = np.repeat(np.linspace(0, 1, s.cR), s.cC); cu = np.tile(np.linspace(0, 1, s.cC), s.cR)
        border = np.clip(np.maximum(np.abs(cu - .5) * 2 - .82, 0) * 8, 0, 1) + np.clip((ru - .93) * 14, 0, 1); border = np.clip(border, 0, 1)
        col = CRIMSON[None] * (1 - border[:, None]) * (.8 + .4 * (1 - ru)[:, None]) + GOLD[None] * border[:, None]
        m.C = col; m.fm = np.where(border[m.F].mean(1) > .5, M_GOLD, M_CAPE); m.AO = .55 + .45 * (1 - ru); m.smooth_normals(); out.append(m)
        P_ = s.pen.p; u = np.linspace(0, 1, 7)
        rb = ribbon(P_, .07 * (1 - u * .35), side=(0, 0, 1), color=CRIMSON[None] * (1 - u[:, None] * .3), mat=M_CAPE)
        out.append(rb)
        return out

# ------------------------------------------------------------------ frame assembly + render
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
    for w in range(warm):
        if loop: _, prev = frame_meshes(name, parts_merged, spear, dyn, w % n, n, prev, fps)
        else: _, prev = frame_meshes('idle', parts_merged, spear, dyn, w % 16, 16, prev, 10)
    for i in range(n):
        m, prev = frame_meshes(name, parts_merged, spear, dyn, i, n, prev, fps); meshes.append(m)
    cam = Cam(FRAME_W, FRAME_H, ANCHOR[0], ANCHOR[1], ss=ss, scale=RENDER_SCALE)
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
