"""MBSE 3D toolkit (dev tool, not shipped in the game runtime).

Software renderer used to pre-render 2D sprites from real 3D meshes, the same way
classic ARPGs (Diablo II) were produced: fixed 2:1 dimetric camera, fixed uniform lighting.

  * welded lofted/swept meshes (tube, lathe, ribbon, leaves, sculpted ellipsoids)
  * linear-blend skinning, per-pixel shading (albedo/bump textures, spec, rim, translucency, SSAO),
    translucent pass, supersampling, outline pass
  * C rasterizer (raster.c) driven through ctypes
"""
import numpy as np, ctypes, os, subprocess, math

HERE = os.path.dirname(os.path.abspath(__file__))
SQ2 = math.sqrt(2.0)
ELEV = math.radians(30.0)          # 2:1 dimetric camera
CAMV = np.array([math.cos(ELEV) / SQ2, math.cos(ELEV) / SQ2, math.sin(ELEV)])   # toward camera
SCREEN_R = np.array([1, -1, 0]) / SQ2
SCREEN_U = np.array([-math.sin(ELEV) / SQ2, -math.sin(ELEV) / SQ2, math.cos(ELEV)])
PX_PER_M = 96.0 / SQ2              # 1 m ground tile == 96x48 px diamond


def _lib():
    so, src = os.path.join(HERE, '_raster.so'), os.path.join(HERE, 'raster.c')
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        subprocess.check_call(['gcc', '-O3', '-shared', '-fPIC', '-o', so, src, '-lm'])
    lib = ctypes.CDLL(so)
    lib.raster.argtypes = [ctypes.c_int] * 3 + [ctypes.c_void_p] * 4 + [ctypes.c_int]
    return lib
_LIB = _lib()

# ------------------------------------------------------------------ math helpers
def nrm(v):
    v = np.asarray(v, np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

def Tm(x, y, z):
    M = np.eye(4); M[:3, 3] = (x, y, z); return M
def Sm(x, y=None, z=None):
    y = x if y is None else y; z = x if z is None else z
    return np.diag([x, y, z, 1.0])
def Rx(a):
    c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]])
def Ry(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1.0]])
def Rz(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])
def frame(o, xd, hint):
    """Orthonormal frame: x along xd, z from hint, origin o."""
    x = nrm(xd); h = np.asarray(hint, float); z = h - x * np.dot(h, x)
    if np.linalg.norm(z) < 1e-6: z = np.cross(x, [0, 1, 0.3])
    z = nrm(z); y = np.cross(z, x)
    M = np.eye(4); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = o; return M
def lerp(a, b, t): return a + (b - a) * t
def smooth(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)

# ------------------------------------------------------------------ noise / textures
def _hash(ix, iy, iz=0, seed=0):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + np.asarray(iz).astype(np.int64) * 1442695041 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(np.float64) / 65535.0

def noise3(P, freq=1.0, seed=0):
    P = np.asarray(P, np.float64) * freq
    i = np.floor(P).astype(np.int64); f = P - i; f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out

def fbm3(P, freq=1.0, oct=4, seed=0):
    a, s, t = 1.0, 0.0, 0.0
    for o in range(oct):
        s += a * noise3(P, freq * 2 ** o, seed + o * 17); t += a; a *= 0.5
    return s / t

def tnoise(w, h, per, seed=0):
    """Tileable value noise (w,h), per = (px,py) lattice period."""
    px, py = per
    rng = np.random.RandomState(seed); g = rng.rand(py, px)
    ys, xs = np.mgrid[0:h, 0:w]; fx = xs * px / w; fy = ys * py / h
    x0 = np.floor(fx).astype(int); y0 = np.floor(fy).astype(int); tx = fx - x0; ty = fy - y0
    tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty)
    a = g[y0 % py, x0 % px]; b = g[y0 % py, (x0 + 1) % px]; c = g[(y0 + 1) % py, x0 % px]; d = g[(y0 + 1) % py, (x0 + 1) % px]
    return a * (1 - tx) * (1 - ty) + b * tx * (1 - ty) + c * (1 - tx) * ty + d * tx * ty

def tfbm(w, h, base=(4, 4), oct=5, seed=0, gain=0.5):
    s = 0; a = 1.0; t = 0
    for o in range(oct):
        s = s + a * tnoise(w, h, (base[0] * 2 ** o, base[1] * 2 ** o), seed + o * 7); t += a; a *= gain
    return s / t

def ramp(t, stops):
    t = np.clip(t, 0, 1); pos = np.array([s[0] for s in stops]); col = np.array([s[1] for s in stops], np.float64)
    out = np.zeros(t.shape + (3,))
    for c in range(3): out[..., c] = np.interp(t, pos, col[:, c])
    return out

def samp(tex, uv):
    h, w = tex.shape[:2]
    x = uv[:, 0] * w - 0.5; y = uv[:, 1] * h - 0.5
    x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
    if tex.ndim == 2: tex = tex[..., None]
    a = tex[y0 % h, x0 % w]; b = tex[y0 % h, (x0 + 1) % w]; c = tex[(y0 + 1) % h, x0 % w]; d = tex[(y0 + 1) % h, (x0 + 1) % w]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy

# ------------------------------------------------------------------ mesh
class Mat:
    def __init__(s, tex=None, tscale=(1, 1), bump=None, bumpk=1.0, spec=0.15, shin=24, metal=0.0, rim=1.0, emis=None,
                 trans=0.0, alpha=1.0, atex=None, sat=1.0):
        s.tex, s.tscale, s.bump, s.bumpk, s.spec, s.shin, s.metal, s.rim = tex, tscale, bump, bumpk, spec, shin, metal, rim
        s.emis, s.trans, s.alpha, s.atex, s.sat = emis, trans, alpha, atex, sat

class Mesh:
    def __init__(s, V, F, UV=None, C=None, mat=0, AO=None, N=None):
        s.V = np.asarray(V, np.float64).reshape(-1, 3); s.F = np.asarray(F, np.int64).reshape(-1, 3)
        n = len(s.V)
        s.UV = np.zeros((n, 2)) if UV is None else np.asarray(UV, np.float64)
        c = np.ones(3) if C is None else np.asarray(C, np.float64)
        s.C = np.broadcast_to(c, (n, 3)).copy() if c.ndim == 1 else c.copy()
        s.AO = np.ones(n) if AO is None else np.broadcast_to(np.asarray(AO, np.float64), (n,)).copy()
        s.fm = np.full(len(s.F), mat, np.int64) if np.isscalar(mat) else np.asarray(mat, np.int64)
        s.N = N; s.bi = None; s.bw = None

    def copy(s):
        m = Mesh(s.V.copy(), s.F.copy(), s.UV.copy(), s.C.copy(), s.fm.copy(), s.AO.copy(), None if s.N is None else s.N.copy())
        if s.bi is not None: m.bi, m.bw = s.bi.copy(), s.bw.copy()
        return m

    def smooth_normals(s, weld=True):
        V, F = s.V, s.F
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        N = np.zeros_like(V)
        for k in range(3): np.add.at(N, F[:, k], fn)
        if weld:
            key = np.round(V * 2e3).astype(np.int64)
            _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1)
            S = np.zeros((inv.max() + 1, 3)); np.add.at(S, inv, N); N = S[inv]
        s.N = nrm(N); return s

    def flat(s):
        """Unweld: every triangle gets its own vertices + face normal (hard edges)."""
        k = s.F.reshape(-1)
        m = Mesh(s.V[k], np.arange(len(k)).reshape(-1, 3), s.UV[k], s.C[k], s.fm.copy(), s.AO[k])
        fn = nrm(np.cross(m.V[1::3] - m.V[0::3], m.V[2::3] - m.V[0::3]))
        m.N = np.repeat(fn, 3, axis=0)
        if s.bi is not None: m.bi, m.bw = s.bi[k], s.bw[k]
        return m

    def flip(s):
        s.F = s.F[:, [0, 2, 1]]; s.N = None if s.N is None else -s.N; return s

    def xform(s, M):
        M = np.asarray(M, np.float64)
        if s.N is None: s.smooth_normals()
        s.V = s.V @ M[:3, :3].T + M[:3, 3]
        s.N = nrm(s.N @ np.linalg.inv(M[:3, :3]))   # inverse-transpose
        if np.linalg.det(M[:3, :3]) < 0: s.F = s.F[:, [0, 2, 1]]
        return s

    def tint(s, c): s.C = s.C * np.asarray(c); return s
    def setmat(s, m): s.fm[:] = m; return s
    def setcol(s, c): s.C[:] = c; return s

def merge(meshes):
    meshes = [m for m in meshes if m is not None]
    for m in meshes:
        if m.N is None: m.smooth_normals()
    off = np.cumsum([0] + [len(m.V) for m in meshes])
    out = Mesh(np.concatenate([m.V for m in meshes]), np.concatenate([m.F + o for m, o in zip(meshes, off)]),
               np.concatenate([m.UV for m in meshes]), np.concatenate([m.C for m in meshes]),
               np.concatenate([m.fm for m in meshes]), np.concatenate([m.AO for m in meshes]), np.concatenate([m.N for m in meshes]))
    if any(m.bi is not None for m in meshes):
        bi = [m.bi if m.bi is not None else np.zeros((len(m.V), 3), np.int64) for m in meshes]
        bw = [m.bw if m.bw is not None else np.tile([1.0, 0, 0], (len(m.V), 1)) for m in meshes]
        out.bi, out.bw = np.concatenate(bi), np.concatenate(bw)
    return out

# ------------------------------------------------------------------ builders
def loft_rings(R, vscale=1.0, uscale=1.0):
    """R: (rows, cols, 3) -> Mesh with UVs; cols include the duplicated seam column."""
    rows, cols = R.shape[:2]
    V = R.reshape(-1, 3)
    seg = np.linalg.norm(np.diff(R.mean(1), axis=0), axis=1); v = np.concatenate([[0], np.cumsum(seg)]) * vscale
    uu = np.linspace(0, 1, cols) * uscale
    UV = np.stack([np.tile(uu, rows), np.repeat(v, cols)], 1)
    i = np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)[None, :]
    a, b, c, d = i.ravel(), i.ravel() + 1, i.ravel() + cols, i.ravel() + cols + 1
    F = np.concatenate([np.stack([a, c, b], 1), np.stack([b, c, d], 1)])
    return Mesh(V, F, UV)

def frames_along(P, hint=(1, 0, 0)):
    P = np.asarray(P, np.float64)
    T = nrm(np.gradient(P, axis=0))
    h = np.asarray(hint, float)
    N = np.zeros_like(P)
    n0 = h - T[0] * np.dot(T[0], h)
    if np.linalg.norm(n0) < 1e-3: n0 = np.cross(T[0], [0, 1, 0.2])
    N[0] = nrm(n0)
    for i in range(1, len(P)):
        n = N[i - 1] - T[i] * np.dot(T[i], N[i - 1])
        if np.linalg.norm(n) < 1e-6: n = np.cross(T[i], [0.3, 1, 0])
        N[i] = nrm(n)
    return T, N, np.cross(T, N)

def tube(path, rx, ry=None, sides=14, hint=(1, 0, 0), caps=4, color=None, ao=None, vscale=1.0, uscale=1.0, twist=0.0, power=1.0):
    """Swept (super)elliptical tube along `path` with per-point radii and rounded caps (one welded surface)."""
    P = np.asarray(path, np.float64); n = len(P)
    rx = np.broadcast_to(np.asarray(rx, np.float64), (n,)).copy(); ry = rx.copy() if ry is None else np.broadcast_to(np.asarray(ry, np.float64), (n,)).copy()
    col = None if color is None else np.broadcast_to(np.asarray(color, np.float64), (n, 3)).copy()
    aoa = np.ones(n) if ao is None else np.broadcast_to(np.asarray(ao, np.float64), (n,)).copy()
    if caps:
        T0, _, _ = frames_along(P, hint); th = np.linspace(math.pi / 2, 0, caps + 1)[:-1]
        r0 = 0.5 * (rx[0] + ry[0]); r1 = 0.5 * (rx[-1] + ry[-1])
        pre = np.array([P[0] - T0[0] * r0 * math.sin(t) for t in th]); post = np.array([P[-1] + T0[-1] * r1 * math.sin(t) for t in th[::-1]])
        k = np.cos(th)
        P = np.concatenate([pre, P, post])
        rx = np.concatenate([rx[0] * k, rx, rx[-1] * k[::-1]]); ry = np.concatenate([ry[0] * k, ry, ry[-1] * k[::-1]])
        aoa = np.concatenate([np.full(caps, aoa[0]), aoa, np.full(caps, aoa[-1])])
        if col is not None: col = np.concatenate([np.tile(col[0], (caps, 1)), col, np.tile(col[-1], (caps, 1))])
    T, N, B = frames_along(P, hint)
    a = np.linspace(0, 2 * math.pi, sides + 1)
    ca, sa = np.cos(a), np.sin(a)
    if power != 1.0: ca = np.sign(ca) * np.abs(ca) ** power; sa = np.sign(sa) * np.abs(sa) ** power
    tw = twist * np.linspace(0, 1, len(P))[:, None]
    cc = ca[None] * np.cos(tw) - sa[None] * np.sin(tw); ss = ca[None] * np.sin(tw) + sa[None] * np.cos(tw)
    R = P[:, None] + (rx[:, None] * cc)[..., None] * N[:, None] + (ry[:, None] * ss)[..., None] * B[:, None]
    m = loft_rings(R, vscale=vscale, uscale=uscale)
    if col is not None: m.C = np.repeat(col, sides + 1, axis=0)
    m.AO = np.repeat(aoa, sides + 1)
    m.smooth_normals()
    ctr = np.repeat(P, sides + 1, axis=0)
    if np.mean(np.sum(m.N * (m.V - ctr), 1)) < 0: m.flip(); m.smooth_normals()
    return m

def lathe(profile, sides=24, color=None, vscale=1.0):
    """profile [(r,z),...] revolved around Z."""
    pr = np.asarray(profile, np.float64); a = np.linspace(0, 2 * math.pi, sides + 1)
    R = np.stack([pr[:, 0:1] * np.cos(a)[None], pr[:, 0:1] * np.sin(a)[None], np.repeat(pr[:, 1:2], sides + 1, 1)], -1)
    m = loft_rings(R, vscale=vscale)
    if color is not None: m.C[:] = color
    m.smooth_normals()
    ctr = np.stack([np.zeros(len(m.V)), np.zeros(len(m.V)), m.V[:, 2]], 1)
    if np.mean(np.sum(m.N * (m.V - ctr), 1)) < 0: m.flip(); m.smooth_normals()
    return m

def ellipsoid(c, r, nu=28, nv=18, disp=None, color=None, back_seam=False):
    """Sculptable ellipsoid; disp(unit dirs)->radial scale (for heads etc.)."""
    th = np.linspace(0, math.pi, nv); ph = np.linspace(0, 2 * math.pi, nu + 1)
    sgn = -1.0 if back_seam else 1.0     # back_seam: UV seam at -X, face centre at u=.5
    d = np.stack([sgn * np.sin(th)[:, None] * np.cos(ph)[None], np.sin(th)[:, None] * np.sin(ph)[None], np.cos(th)[:, None] * np.ones_like(ph)[None]], -1)
    R = d * disp(d.reshape(-1, 3)).reshape(d.shape[:2])[..., None] if disp is not None else d
    R = R * np.asarray(r) + np.asarray(c)
    m = loft_rings(R); m.UV = np.stack([np.tile(np.linspace(0, 1, nu + 1), nv), np.repeat(np.linspace(0, 1, nv), nu + 1)], 1)
    if color is not None: m.C[:] = color
    m.smooth_normals(); ctr = np.asarray(c)
    if np.mean(np.sum(m.N * (m.V - ctr), 1)) < 0: m.flip(); m.smooth_normals()
    return m

def ribbon(path, width, side=(0, 1, 0), color=None, ao=None, vscale=1.0, mat=0):
    """Flat strip along path (rendered double-sided)."""
    P = np.asarray(path, np.float64); n = len(P); w = np.broadcast_to(np.asarray(width, np.float64), (n,))
    T = nrm(np.gradient(P, axis=0)); s = np.asarray(side, float)
    S = nrm(s - T * np.sum(T * s, 1, keepdims=True) + 1e-9)
    R = np.stack([P - S * (w / 2)[:, None], P + S * (w / 2)[:, None]], 1)
    m = loft_rings(R, vscale=vscale)
    if color is not None: m.C = np.repeat(np.broadcast_to(np.asarray(color, np.float64), (n, 3)), 2, axis=0)
    if ao is not None: m.AO = np.repeat(np.broadcast_to(np.asarray(ao, float), (n,)), 2)
    m.fm[:] = mat; m.smooth_normals(); return m

def leaves(pos, dirs, size, color, droop=0.25, nrm_up=0.5, aspect=0.38, seed=0, ao=None):
    """Thousands of small real leaf meshes (4 verts folded on the midrib)."""
    pos = np.asarray(pos, np.float64); n = len(pos); d = nrm(dirs); size = np.broadcast_to(np.asarray(size, float), (n,))
    rng = np.random.RandomState(seed)
    side = nrm(np.cross(d, [0, 0, 1]) + rng.randn(n, 3) * 0.15)
    up = nrm(np.cross(side, d))
    mid = pos + d * (size * 0.45)[:, None] + up * (size * 0.04)[:, None]
    L = mid - side * (size * aspect * 0.5)[:, None] + up * (size * 0.05)[:, None]
    R = mid + side * (size * aspect * 0.5)[:, None] + up * (size * 0.05)[:, None]
    tip = pos + d * size[:, None] - np.array([0, 0, 1.0]) * (size * droop)[:, None]
    V = np.stack([pos, L, R, tip], 1).reshape(-1, 3)
    i = np.arange(n) * 4
    F = np.concatenate([np.stack([i, i + 1, i + 2], 1), np.stack([i + 1, i + 3, i + 2], 1)])
    UV = np.tile(np.array([[0.5, 0], [0, 0.5], [1, 0.5], [0.5, 1]]), (n, 1))
    C = np.repeat(np.broadcast_to(np.asarray(color, np.float64), (n, 3)), 4, axis=0)
    m = Mesh(V, F, UV, C)
    if ao is not None: m.AO = np.repeat(np.broadcast_to(np.asarray(ao, float), (n,)), 4)
    fn = nrm(np.cross(V[1::4] - V[0::4], V[2::4] - V[0::4])); fn = np.where(fn[:, 2:3] < 0, -fn, fn)
    m.N = np.repeat(nrm(fn * (1 - nrm_up) + np.array([0, 0, 1.0]) * nrm_up), 4, axis=0); return m

def box(c, sz, rot=0.0, color=None, mat=0):
    """Hard-edged box with per-face planar UVs (metres)."""
    hx, hy, hz = [s / 2 for s in sz]
    V = np.array([[x, y, z] for z in (-hz, hz) for y in (-hy, hy) for x in (-hx, hx)])
    F = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
    fc = V[F].mean(1); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    bad = np.sum(fn * fc, 1) < 0; F[bad] = F[bad][:, [0, 2, 1]]
    m = Mesh(V, F, mat=mat).flat()
    ax = np.argmax(np.abs(m.N), 1); P = m.V
    u = np.where(ax == 0, P[:, 1], P[:, 0]); v = np.where(ax == 2, P[:, 1], P[:, 2]); m.UV = np.stack([u, v], 1)
    R = Rz(rot)[:3, :3]; m.V = m.V @ R.T + np.asarray(c); m.N = nrm(m.N @ R.T)
    if color is not None: m.C[:] = color
    return m

def displace(m, fn):
    if m.N is None: m.smooth_normals()
    m.V = m.V + m.N * fn(m.V)[:, None]; m.smooth_normals(); return m

# ------------------------------------------------------------------ skinning
def auto_skin(mesh, bones, allowed, sigma=0.12, power=2.0):
    """bones: list of (a,b) rest-pose segment endpoints; `allowed`: bone ids this mesh may bind to (<=3 influences kept)."""
    V = mesh.V; allowed = list(allowed); w = np.zeros((len(V), max(3, len(allowed))))
    for k, bi in enumerate(allowed):
        a, b = np.asarray(bones[bi][0], float), np.asarray(bones[bi][1], float); ab = b - a
        t = np.clip(np.sum((V - a) * ab, 1) / max(np.dot(ab, ab), 1e-9), 0, 1)
        d = np.linalg.norm(V - (a + t[:, None] * ab), axis=1)
        w[:, k] = np.exp(-(d / sigma) ** power)
    order = np.argsort(-w, 1)[:, :3]
    bw = np.take_along_axis(w, order, 1); bw = bw / np.maximum(bw.sum(1, keepdims=True), 1e-12)
    ids = np.array(allowed + [allowed[0]] * max(0, 3 - len(allowed)))
    mesh.bi = ids[order]; mesh.bw = bw
    return mesh

def rigid_skin(mesh, bone):
    mesh.bi = np.full((len(mesh.V), 3), bone, np.int64); mesh.bw = np.tile([1.0, 0, 0], (len(mesh.V), 1)); return mesh

def pose_mesh(mesh, mats):
    """mats: (nb,4,4) skinning matrices (pose * inverse(rest)). Returns a new posed Mesh."""
    if mesh.N is None: mesh.smooth_normals()
    out = mesh.copy(); V = np.zeros_like(mesh.V); N = np.zeros_like(mesh.N); mats = np.asarray(mats)
    for k in range(mesh.bi.shape[1]):
        M = mats[mesh.bi[:, k]]; w = mesh.bw[:, k:k + 1]
        V += w * (np.einsum('nij,nj->ni', M[:, :3, :3], mesh.V) + M[:, :3, 3])
        N += w * np.einsum('nij,nj->ni', M[:, :3, :3], mesh.N)
    out.V, out.N = V, nrm(N); out.bi = out.bw = None
    return out

# ------------------------------------------------------------------ render
LIGHT = dict(
    key=nrm(-0.50 * SCREEN_R + 0.62 * SCREEN_U + 0.62 * CAMV), keyc=np.array([1.24, 1.02, 0.80]),
    fill=nrm(0.75 * SCREEN_R - 0.25 * SCREEN_U + 0.45 * CAMV), fillc=np.array([0.34, 0.42, 0.62]),
    rim=nrm(0.60 * SCREEN_R + 0.35 * SCREEN_U - 0.72 * CAMV), rimc=np.array([0.35, 0.75, 0.80]),
    sky=np.array([0.40, 0.46, 0.60]), gnd=np.array([0.30, 0.24, 0.20]), amb=0.50)

def _box_blur(a, r):
    if r < 1: return a
    k = 2 * r + 1; pad = np.pad(a, r, mode='edge'); c = np.cumsum(pad, 0, dtype=np.float64); c = np.concatenate([np.zeros((1, c.shape[1])), c])
    a = (c[k:] - c[:-k]) / k
    c = np.cumsum(a, 1); c = np.concatenate([np.zeros((c.shape[0], 1)), c], 1)
    return (c[:, k:] - c[:, :-k]) / k

class Cam:
    """Orthographic 2:1 camera. (ox,oy) = output pixel where world origin lands. ss = supersampling."""
    def __init__(s, W, H, ox, oy, ss=3, scale=PX_PER_M):
        s.W, s.H, s.ox, s.oy, s.ss, s.scale = W, H, ox, oy, ss, scale
    def project(s, V):
        k = s.scale * s.ss
        sx = (V[:, 0] - V[:, 1]) * k / SQ2 + s.ox * s.ss
        sy = (V[:, 0] + V[:, 1]) * k / SQ2 * math.sin(ELEV) - V[:, 2] * k * math.cos(ELEV) + s.oy * s.ss
        return np.stack([sx, sy, V @ CAMV], 1)

def _gbuf(mesh, cam, zb=None, bary=None):
    P = cam.project(mesh.V); tri = np.ascontiguousarray(P[mesh.F].astype(np.float32).reshape(-1, 9))
    Wd, Hd = cam.W * cam.ss, cam.H * cam.ss
    idb = np.full(Wd * Hd, -1, np.int32); clear = 0
    if zb is None:
        zb = np.full(Wd * Hd, -1e30, np.float32); clear = 1
    else: zb = np.ascontiguousarray(zb.reshape(-1), np.float32).copy()
    bary = np.zeros(Wd * Hd * 2, np.float32)
    _LIB.raster(Wd, Hd, len(tri), tri.ctypes.data, idb.ctypes.data, zb.ctypes.data, bary.ctypes.data, clear)
    return idb.reshape(Hd, Wd), zb.reshape(Hd, Wd), bary.reshape(Hd, Wd, 2)

def _shade(mesh, mats, idb, bary, cam, rim_color=None, light=LIGHT, ssao=1.0, exposure=1.0, ao_depth=None):
    Hd, Wd = idb.shape; m = idb >= 0
    yy, xx = np.nonzero(m); tid = idb[yy, xx]
    b1 = bary[yy, xx, 0][:, None].astype(np.float64); b2 = bary[yy, xx, 1][:, None].astype(np.float64); b0 = 1 - b1 - b2
    F = mesh.F[tid]; i0, i1, i2 = F[:, 0], F[:, 1], F[:, 2]
    I = lambda A: A[i0] * b0 + A[i1] * b1 + A[i2] * b2
    N = nrm(I(mesh.N)); UV = I(mesh.UV); C = I(mesh.C); AO = I(mesh.AO[:, None])[:, 0]
    fm = mesh.fm[tid]; n = len(tid)
    p0, p1, p2 = mesh.V[i0], mesh.V[i1], mesh.V[i2]; u0, u1, u2 = mesh.UV[i0], mesh.UV[i1], mesh.UV[i2]
    e1, e2 = p1 - p0, p2 - p0; du1, du2 = u1 - u0, u2 - u0
    det = du1[:, 0] * du2[:, 1] - du2[:, 0] * du1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    Tg = nrm((e1 * du2[:, 1:2] - e2 * du1[:, 1:2]) / det[:, None]); Bg = nrm((e2 * du1[:, 0:1] - e1 * du2[:, 0:1]) / det[:, None])
    alb = C.copy(); spec = np.zeros(n); shin = np.full(n, 20.0); metal = np.zeros(n); rimk = np.ones(n); trans = np.zeros(n); alpha = np.ones(n)
    emis = np.zeros((n, 3)); Nb = N.copy()
    for mid in np.unique(fm):
        sel = fm == mid; M = mats[mid]; uv = UV[sel] * np.asarray(M.tscale)
        if M.tex is not None:
            t = samp(M.tex, uv); alb[sel] = alb[sel] * t[:, :3]
        if M.bump is not None:
            h = M.bump; e = 1.0 / max(h.shape[:2])
            hx = (samp(h, uv + [e, 0])[:, 0] - samp(h, uv - [e, 0])[:, 0]) * 0.5; hy = (samp(h, uv + [0, e])[:, 0] - samp(h, uv - [0, e])[:, 0]) * 0.5
            Nb[sel] = nrm(N[sel] - (hx[:, None] * Tg[sel] + hy[:, None] * Bg[sel]) * M.bumpk * 6.0)
        spec[sel] = M.spec; shin[sel] = M.shin; metal[sel] = M.metal; rimk[sel] = M.rim; trans[sel] = M.trans; alpha[sel] = M.alpha
        if M.atex is not None: alpha[sel] = samp(M.atex, uv)[:, 0] * M.alpha
        if M.emis is not None: emis[sel] = np.asarray(M.emis)
        if M.sat != 1.0:
            g = alb[sel].mean(1, keepdims=True); alb[sel] = g + (alb[sel] - g) * M.sat
    V = CAMV
    fl = np.sum(N * V, 1) < 0
    N = np.where(fl[:, None], -N, N); Nb = np.where(fl[:, None], -Nb, Nb)
    L = light
    ndl = np.maximum(Nb @ L['key'], 0); ndf = np.maximum(Nb @ L['fill'], 0)
    sky = 0.5 + 0.5 * Nb[:, 2]
    amb = (L['sky'][None] * sky[:, None] + L['gnd'][None] * (1 - sky)[:, None]) * L['amb']
    occl = np.ones((Hd, Wd))
    if ssao > 0 and ao_depth is not None:
        z = np.where(m, ao_depth, 0.0); wgt = m.astype(np.float64)
        for rm, k in ((0.035, 7.0), (0.14, 1.9)):
            r = max(2, int(rm * cam.scale * cam.ss))
            bz = _box_blur(z, r) / np.maximum(_box_blur(wgt, r), 1e-3)
            occl = occl * (1 - np.clip((bz - z) * k, 0, 0.5) * ssao)
    aoS = occl[yy, xx] * (0.3 + 0.7 * np.clip(AO, 0, 1))
    ndh = np.maximum(Nb @ nrm(L['key'] + V), 0)
    sp = spec * ndh ** shin
    tr = trans * (np.maximum(-(Nb @ L['key']), 0) * 0.9 + 0.25)
    fres = (1 - np.clip(np.sum(Nb * V, 1), 0, 1)) ** 2.4
    rimdir = np.maximum(Nb @ L['rim'], 0)
    rc = np.asarray(rim_color if rim_color is not None else L['rimc'])
    rim = (fres * (0.25 + 0.75 * rimdir) * rimk)[:, None] * rc[None]
    diff = L['keyc'][None] * ndl[:, None] * (0.45 + 0.55 * aoS[:, None]) + L['fillc'][None] * ndf[:, None] * 0.55 + amb * aoS[:, None]
    spc = (alb * metal[:, None] + (1 - metal[:, None])) * L['keyc'][None] * sp[:, None]
    col = alb * (1 - 0.55 * metal[:, None]) * diff + tr[:, None] * L['keyc'][None] * alb + spc + rim * (0.55 + 0.45 * alb.mean(1, keepdims=True)) + emis
    out = np.zeros((Hd, Wd, 4)); out[yy, xx, :3] = col * exposure; out[yy, xx, 3] = alpha
    return out

def tonemap(rgb):
    x = np.maximum(rgb, 0); x = x * (1 + x / 4.0) / (1 + x)
    return np.clip(x ** (1 / 1.12), 0, 1)

def render(opaque, trans=None, mats=None, cam=None, rim_color=None, outline=(0.07, 0.04, 0.06), outline_px=1.2,
           ssao=1.0, exposure=1.0, light=LIGHT, sharpen=0.35, saturation=1.2, contrast=1.1):
    """Render a merged opaque Mesh (+ optional translucent Mesh) to float RGBA (H,W,4), straight alpha."""
    mats = mats or [Mat()]
    if opaque.N is None: opaque.smooth_normals()
    idb, zb, bary = _gbuf(opaque, cam)
    img = _shade(opaque, mats, idb, bary, cam, rim_color, light, ssao, exposure, ao_depth=zb)
    img[..., :3] = tonemap(img[..., :3])
    a = img[..., 3] * (idb >= 0)
    if trans is not None:
        if trans.N is None: trans.smooth_normals()
        idt, zt, bt = _gbuf(trans, cam, zb)
        idt = np.where(idt >= 0, idt, -1)
        t_img = _shade(trans, mats, idt, bt, cam, rim_color, light, 0.0, exposure)
        t_img[..., :3] = tonemap(t_img[..., :3]); ta = t_img[..., 3] * (idt >= 0)
        out_a = ta + a * (1 - ta)
        out_c = (t_img[..., :3] * ta[..., None] + img[..., :3] * (a * (1 - ta))[..., None]) / np.maximum(out_a, 1e-6)[..., None]
        img = np.concatenate([out_c, out_a[..., None]], -1); a = out_a
    rgb = img[..., :3]
    g = rgb.mean(-1, keepdims=True); rgb = np.clip(g + (rgb - g) * saturation, 0, 1); rgb = np.clip((rgb - 0.5) * contrast + 0.5, 0, 1)
    if outline is not None:
        r = max(1, int(round(outline_px * cam.ss)))
        inside = _box_blur((a > 0.5).astype(np.float64), r)
        edge = np.clip((1 - inside) * 2.2, 0, 1) * (a > 0.35)
        rgb = rgb * (1 - 0.75 * edge[..., None]) + np.asarray(outline) * 0.75 * edge[..., None] * 0.7
    ss = cam.ss
    pm = np.concatenate([rgb * a[..., None], a[..., None]], -1).reshape(cam.H, ss, cam.W, ss, 4).mean((1, 3))
    A = pm[..., 3:4]; RGB = pm[..., :3] / np.maximum(A, 1e-6)
    if sharpen > 0:
        bl = np.stack([_box_blur(RGB[..., c], 1) for c in range(3)], -1)
        RGB = np.clip(RGB + (RGB - bl) * sharpen, 0, 1)
    return np.concatenate([RGB, A], -1)

def to_png(img, path):
    from PIL import Image
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA').save(path, optimize=True)

def contact_sheet(images, cols, bg=(34, 30, 38), pad=4):
    from PIL import Image
    w = max(i.shape[1] for i in images); h = max(i.shape[0] for i in images); rows = (len(images) + cols - 1) // cols
    sheet = Image.new('RGBA', (cols * (w + pad) + pad, rows * (h + pad) + pad), bg + (255,))
    for k, im in enumerate(images):
        pil = Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA')
        sheet.alpha_composite(pil, (pad + (k % cols) * (w + pad) + (w - pil.width) // 2, pad + (k // cols) * (h + pad) + (h - pil.height) // 2))
    return sheet
