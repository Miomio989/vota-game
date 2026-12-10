"""Dev-only model renders for visual-preview/ (NOT game assets). Studio backdrop + captions.
Usage: python previews.py <out_dir> [hero|env|materials|poses ...]"""
import sys, os, math, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from mbse3d import *
import archonite as AR
from archonite_anim import Dynamics, frame_meshes, get_pose, pose_rig

FONT = None
def _font(sz):
    global FONT
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()

def studio(img, caption, sub=''):
    """Composite straight-alpha render on a dark studio gradient with a caption plate."""
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]; g = 1 - yy / H
    bg = np.stack([.085 + .05 * g, .080 + .045 * g, .105 + .06 * g], -1)
    # soft radial floor glow
    r = np.sqrt(((xx - W / 2) / (W * .6)) ** 2 + ((yy - H * .82) / (H * .3)) ** 2)
    bg += np.clip(1 - r, 0, 1)[..., None] * np.array([.05, .045, .06])
    a = img[..., 3:4]; out = img[..., :3] * a + bg * (1 - a)
    pil = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    d.rectangle([0, H - 26, W, H], fill=(16, 14, 20))
    d.text((10, H - 22), caption, font=_font(13), fill=(214, 196, 150))
    if sub: d.text((W - 10 - d.textlength(sub, font=_font(11)), H - 20), sub, font=_font(11), fill=(140, 130, 120))
    return pil

def render_at(mesh, mats, center, scale, W, Hh, rot=0.0, ss=3, exposure=1.05, rim=(.95, .82, .5)):
    m = mesh.copy()
    if rot: m.xform(Rz(rot))
    c = Rz(rot)[:3, :3] @ np.array(center) if rot else np.array(center)
    sx = (c[0] - c[1]) * scale / SQ2; sy = (c[0] + c[1]) * scale / SQ2 * math.sin(ELEV) - c[2] * scale * math.cos(ELEV)
    cam = Cam(W, Hh, W / 2 - sx, Hh / 2 - sy, ss=ss, scale=scale)
    return render(m, mats=mats, cam=cam, rim_color=rim, exposure=exposure)

def sheet(images, cols, path, title):
    w = max(i.width for i in images); h = max(i.height for i in images)
    rows = (len(images) + cols - 1) // cols
    pad = 8; head = 34
    canvas = Image.new('RGB', (cols * (w + pad) + pad, rows * (h + pad) + pad + head), (22, 20, 27))
    d = ImageDraw.Draw(canvas); d.text((pad, 8), title, font=_font(17), fill=(226, 206, 158))
    for k, im in enumerate(images):
        canvas.paste(im, (pad + (k % cols) * (w + pad), head + pad + (k // cols) * (h + pad)))
    canvas.save(path)

def hero(out):
    parts = AR.build_meshes(); mats = AR.make_materials(); merged = merge(list(parts.values())); spear = AR.build_spear()
    # settled idle with full dynamics
    dyn = Dynamics(); prev = None
    for w in range(48): _, prev = frame_meshes('idle', merged, spear, dyn, w % 16, 16, prev, 10)
    m, _ = frame_meshes('idle', merged, spear, dyn, 0, 16, prev, 10)
    # turnaround
    dirs = []
    for d in range(8):
        img = render_at(m, mats, (0, 0, 1.0), PX_PER_M * 1.55, 220, 320, rot=d * math.pi / 4)
        dirs.append(studio(img, 'dir %d  (%d deg)' % (d, d * 45), 'idle, settled'))
    sheet(dirs, 4, os.path.join(out, 'archonite_turnaround_8dir.png'), 'ARCHONITE - model turnaround (leotard / ivory boots / gold mantle / crimson chlamys)')
    # close-ups
    cues = [('face & diadem', (.02, 0, 1.60), 7.4, math.pi * .30), ('neckline & pearls', (.03, 0, 1.24), 5.0, math.pi * .25),
            ('mantle & bracer', (.0, .16, 1.30), 5.2, math.pi * .5), ('leotard & belt', (.02, 0, 1.02), 4.4, math.pi * .25),
            ('boot & straps', (.02, .085, .42), 5.0, math.pi * .35), ('spear head', (1.35, -.17, 2.05), 4.6, math.pi * .25)]
    cs = []
    for cap, c, sc, rot in cues:
        img = render_at(m, mats, c, PX_PER_M * sc, 300, 300, rot=rot)
        cs.append(studio(img, cap, 'close-up'))
    sheet(cs, 3, os.path.join(out, 'archonite_model_closeups.png'), 'ARCHONITE - detail close-ups (painted face, meander belt, filigree, pearls)')
    # pose study (distinct key poses, not an animation strip)
    poses = [('idle', 0, 16), ('attack - lunge peak', 7, 16), ('cast - nova peak', 5, 12), ('charge - pierce peak', 6, 12), ('kneel - shrine', 12, 16)]
    ps = []
    for nm, fr, n in poses:
        key = nm.split(' ')[0]
        dyn2 = Dynamics(); prev2 = None
        for w in range(30): _, prev2 = frame_meshes('idle', merged, spear, dyn2, w % 16, 16, prev2, 10)
        for i in range(fr + 1): mm, prev2 = frame_meshes(key, merged, spear, dyn2, i, n, prev2, dict(idle=10, attack=20, cast=16, charge=24, kneel=12)[key])
        img = render_at(mm, mats, (0, 0, 1.0), PX_PER_M * 1.5, 240, 320, rot=math.pi * .25)
        ps.append(studio(img, nm, 'pose study'))
    sheet(ps, 5, os.path.join(out, 'archonite_pose_study.png'), 'ARCHONITE - key pose study (model renders)')
    print('hero previews done', flush=True)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    what = sys.argv[2:] or ['hero']
    if 'hero' in what: hero(out)
