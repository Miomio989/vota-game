#!/usr/bin/env python3
"""Voice of the Abyss (VotA) - v0.00.00.2 'The Drowned Grove'.  Run:  python vota.py   (requires pygame)
Controls: LMB = move / attack enemy under cursor | WASD / arrows = move | SPACE = thrust toward cursor | SHIFT = walk | F11 fullscreen | R restart | ESC quit
Headless demo/screenshots:  python vota.py --demo 900 docs/screenshots"""
import os, sys, json, math, random, time
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
DEMO = '--demo' in sys.argv
if DEMO:
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy'); os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame
ROOT = os.path.dirname(os.path.abspath(__file__)); A = lambda *p: os.path.join(ROOT, 'assets', *p)
W, H = 1280, 720; TW, TH = 96, 48; ZS = 58.8
SQ = math.sqrt(2)
clamp = lambda v, a, b: max(a, min(b, v))

def dir_of(dx, dy): return int(round(math.atan2(dy, dx) / (math.pi / 4))) % 8

# --------------------------------------------------------------------------------- assets
class Strips:
    """Animation strips (8 dirs). Frames are cropped to their bounding box at load; offsets are relative to the anchor."""
    def __init__(s, folder):
        s.folder = folder; s.meta = json.load(open(os.path.join(folder, 'meta.json'))); s.cache = {}; s.fw, s.fh = s.meta['frame_w'], s.meta['frame_h']; s.anchor = s.meta['anchor']
    def info(s, anim): return s.meta['anims'][anim]
    def get(s, anim, d):
        k = (anim, d)
        if k not in s.cache:
            img = pygame.image.load(os.path.join(s.folder, '%s_%d.png' % (anim, d))).convert_alpha(); frames = []
            for i in range(s.meta['anims'][anim]['frames']):
                f = img.subsurface((i * s.fw, 0, s.fw, s.fh)); r = f.get_bounding_rect(1)
                if r.w == 0: r = pygame.Rect(0, 0, 1, 1)
                frames.append((f.subsurface(r).copy(), r.x - s.anchor[0], r.y - s.anchor[1]))
            s.cache[k] = frames
        return s.cache[k]

class World:
    def __init__(s):
        m = json.load(open(A('world', 'map.json'))); s.m = m; s.N = m['size']; s.res = m['res']; s.x0 = m['x0']; s.objs = m['objects']; s.ponds = m['water']
        wk = pygame.image.load(A('world', 'walkable.png')).convert(); s.G = wk.get_width(); s.walk = bytearray(pygame.image.tostring(wk, 'RGB')[::3])
        g = m['ground']; s.chunk = g['chunk']; s.files = set(map(tuple, g['files'])); s.cache = {}
        s.props = json.load(open(A('sprites', 'env', 'props.json'))); s.psurf = {}
        for k, v in s.props.items(): s.psurf[k] = [pygame.image.load(A('sprites', 'env', f)).convert_alpha() for f in v['files']]
        s.wsurf = []
        for w_ in s.ponds:
            im = pygame.image.load(A('world', w_['file'])).convert_alpha(); s.wsurf.append([im.subsurface((i * w_['w'], 0, w_['w'], w_['h'])).copy() for i in range(w_['frames'])])
    def can_walk(s, x, y, r=.3):
        for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)):
            gx, gy = int((x + dx) * s.res), int((y + dy) * s.res)
            if not (0 <= gx < s.G and 0 <= gy < s.G) or s.walk[gy * s.G + gx] < 128: return False
        return True
    def to_screen(s, x, y, z=0.0): return ((x - y) * TW / 2 + s.x0, (x + y) * TH / 2 - z * ZS)
    def to_world(s, sx, sy): a = (sx - s.x0) / (TW / 2); b = sy / (TH / 2); return (a + b) / 2, (b - a) / 2
    def chunk_surf(s, cx, cy):
        k = (cx, cy)
        if k not in s.cache:
            s.cache[k] = pygame.image.load(A('world', 'ground_%d_%d.jpg' % k)).convert() if k in s.files else None
        return s.cache[k]

def glow_surf(radius, color, power=2.0):
    S = radius * 2; sf = pygame.Surface((S, S), pygame.SRCALPHA)
    for r in range(radius, 0, -1):
        a = (1 - r / radius) ** power; c = (int(color[0] * a), int(color[1] * a), int(color[2] * a), 255)
        pygame.draw.circle(sf, c, (radius, radius), r)
    return sf
def shadow_surf(w, h, alpha=120):
    sf = pygame.Surface((w, h), pygame.SRCALPHA)
    for i in range(12, 0, -1):
        k = i / 12; pygame.draw.ellipse(sf, (0, 0, 0, int(alpha * (1 - k) ** .9 / 4 + 3)), (int(w * (1 - k) / 2), int(h * (1 - k) / 2), int(w * k), int(h * k)))
    return sf

# --------------------------------------------------------------------------------- entities
class Entity:
    def __init__(s, x, y): s.x, s.y = x, y; s.dir = 3; s.anim = 'idle'; s.t = 0.0; s.flash = 0.0; s.done = False
    def set(s, a):
        if s.anim != a: s.anim = a; s.t = 0.0; s.done = False

class Hero(Entity):
    def __init__(s, x, y):
        super().__init__(x, y); s.maxhp = 150; s.hp = 150; s.mp = 62; s.maxmp = 100; s.target = None; s.atk_cd = 0.0; s.hit_done = False; s.dead = False; s.dead_t = 0; s.atk_dir = (1, 0); s.inv = 0; s.last_step = -1; s.atk_target = None

class Mosquito(Entity):
    def __init__(s, x, y):
        super().__init__(x, y); s.anim = 'fly'; s.hp = s.maxhp = 46; s.home = (x, y); s.wt = 0; s.wander = (x, y); s.cd = random.uniform(.5, 2); s.dead = False; s.hit_done = False; s.hover = random.uniform(0, 6)
        s.name = 'Gorged Culex'; s.bob = random.random() * 6

class Gnarl(Entity):
    def __init__(s, x, y):
        super().__init__(x, y); s.anim = 'idle'; s.hp = s.maxhp = 170; s.cd = 1.0; s.dead = False; s.hit_done = False; s.name = 'Gnarlroot'; s.dir = random.randint(0, 7)

# --------------------------------------------------------------------------------- game
class Game:
    def __init__(s, demo=False):
        pygame.init()
        try: pygame.mixer.init(22050, -16, 2, 512)
        except Exception: pass
        flags = pygame.SCALED | pygame.RESIZABLE if not demo else 0
        s.screen = pygame.display.set_mode((W, H), flags); pygame.display.set_caption('Voice of the Abyss - The Drowned Grove')
        s.clock = pygame.time.Clock(); s.demo = demo
        s.w = World(); s.hs = Strips(A('sprites', 'archonite')); s.ms = Strips(A('sprites', 'mosquito')); s.gs = Strips(A('sprites', 'gnarlroot'))
        ui = lambda n: pygame.image.load(A('ui', n)).convert_alpha()
        s.ui = {k: ui(v) for k, v in dict(fhp='orb_frame_hp.png', fmp='orb_frame_mp.png', lhp='liquid_hp.png', lmp='liquid_mp.png', glass='orb_glass.png', bar='bar_plate.png', spear='icon_spear.png', eb='enemy_bar.png', ebf='enemy_bar_fill.png', cur='cursor.png').items()}
        s.uij = json.load(open(A('ui', 'ui.json')))
        pygame.mouse.set_cursor(pygame.cursors.Cursor((0, 0), s.ui['cur'])) if not demo else None
        fp = pygame.font.match_font('georgia,palatino,palatinolinotype,bookantiqua,timesnewroman,dejavuserif,serif')
        s.f_big = pygame.font.Font(fp, 46); s.f_mid = pygame.font.Font(fp, 22); s.f_sm = pygame.font.Font(fp, 15); s.f_dmg = pygame.font.Font(fp, 26); s.f_dmgc = pygame.font.Font(fp, 40)
        s.shadows = {k: shadow_surf(*k) for k in ((70, 34), (96, 44), (150, 66), (50, 24))}
        s.glow = {c: glow_surf(48, c) for c in ((255, 190, 90), (60, 170, 190), (200, 50, 70), (120, 80, 200))}
        s.glow_big = glow_surf(210, (255, 235, 200), 1.6)
        s.build_overlays(); s.load_audio(); s.reset(); s.shake = 0; s.time = 0.0; s.banner = 6.0; s.freeze = 0.0
        s.decals = []; s.parts = []; s.dmgs = []; s.streak = None; s.keys_walk = False
    # ---------- setup
    def reset(s):
        st = s.w.m['start']; s.hero = Hero(*st); s.hero.dir = 7; s.ents = []
        for e in s.w.m['enemies']: s.ents.append(Mosquito(e['x'], e['y']) if e['type'] == 'mosquito' else Gnarl(e['x'], e['y']))
        s.cam = list(s.w.to_screen(*st)); s.cam[0] -= W / 2; s.cam[1] -= H / 2 + 60; s.decals = []; s.parts = []; s.dmgs = []; s.over = 0
        s.hero_hit_hint = 0
    def build_overlays(s):
        # fog layers: soft blobs painted at low res then smooth-scaled
        s.fog = []
        for seed in (1, 2):
            rnd = random.Random(seed); sf = pygame.Surface((320, 180), pygame.SRCALPHA)
            for _ in range(46):
                r = rnd.randint(14, 54); x, y = rnd.randint(0, 320), rnd.randint(0, 180); c = (96 + rnd.randint(0, 24), 124 + rnd.randint(0, 24), 128 + rnd.randint(0, 24), rnd.randint(3, 8))
                for ox in (-320, 0, 320):
                    tmp = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA); pygame.draw.circle(tmp, c, (r, r), r); sf.blit(tmp, (x - r + ox, y - r))
            s.fog.append(pygame.transform.smoothscale(sf, (1280, 720)))
        vg = pygame.Surface((W, H), pygame.SRCALPHA)
        for i in range(60):
            k = i / 59; a = int(120 * (1 - k) ** 2.4); pygame.draw.rect(vg, (4, 4, 8, a), (i * 8, i * 5, W - i * 16, H - i * 10), 10)
        s.vignette = vg
    def load_audio(s):
        s.snd = {}; s.ok_audio = pygame.mixer.get_init() is not None
        if not s.ok_audio: return
        for f in os.listdir(A('audio')):
            if f.endswith('.wav') and not f.startswith('music'): s.snd[f[:-4]] = pygame.mixer.Sound(A('audio', f))
        try:
            pygame.mixer.set_num_channels(24); s.music = pygame.mixer.Sound(A('audio', 'music_grove.wav')); s.music.set_volume(.5); s.music.play(-1)
            s.snd['ambience'].set_volume(.55); s.snd['ambience'].play(-1); s.buzz_ch = pygame.mixer.Channel(23); s.snd['mosquito_buzz'].set_volume(.0); s.buzz_ch.play(s.snd['mosquito_buzz'], -1)
        except Exception: s.ok_audio = False
    def play(s, name, x=None, y=None, vol=1.0):
        if not s.ok_audio or name not in s.snd: return
        l = r = vol
        if x is not None:
            d = math.hypot(x - s.hero.x, y - s.hero.y); v = clamp(1 - d / 22, 0, 1) ** 1.3; sx = (x - y) - (s.hero.x - s.hero.y); p = clamp(sx / 14, -1, 1); l = vol * v * (1 - max(p, 0) * .8); r = vol * v * (1 + min(p, 0) * .8)
        ch = pygame.mixer.find_channel()
        if ch: ch.play(s.snd[name]); ch.set_volume(l, r)
    # ---------- helpers
    def mouse_world(s):
        mx, my = pygame.mouse.get_pos(); return s.w.to_world(mx + s.cam[0], my + s.cam[1])
    def spawn_dmg(s, x, y, z, txt, crit=False, col=(255, 230, 160)): s.dmgs.append(dict(x=x, y=y, z=z, t=0, txt=txt, crit=crit, col=col))
    def burst(s, x, y, z, n=16, col=(255, 200, 100), spd=3.5, grav=7):
        for _ in range(n):
            a = random.uniform(0, 6.28); v = random.uniform(.4, 1) * spd; s.parts.append(dict(x=x, y=y, z=z, vx=math.cos(a) * v, vy=math.sin(a) * v, vz=random.uniform(.5, 3), life=random.uniform(.35, .8), t=0, col=col, g=grav, r=random.choice((2, 3, 4))))
    def try_move(s, e, dx, dy, r=.3):
        if s.w.can_walk(e.x + dx, e.y + dy, r): e.x += dx; e.y += dy; return True
        if dx and s.w.can_walk(e.x + dx, e.y, r): e.x += dx; return True
        if dy and s.w.can_walk(e.x, e.y + dy, r): e.y += dy; return True
        return False
    def damage_enemy(s, e, dmg, crit):
        if e.dead: return
        e.hp -= dmg; e.flash = .12; s.spawn_dmg(e.x, e.y, 2.0 if isinstance(e, Mosquito) else 3.0, str(dmg), crit); s.hero.mp = min(s.hero.maxmp, s.hero.mp + 7)
        s.burst(e.x, e.y, 1.4, 14 if not crit else 26, (255, 205, 110) if isinstance(e, Gnarl) else (255, 90, 90)); s.freeze = .06 if crit else .035; s.shake = max(s.shake, 4 if crit else 2)
        s.play('hit_flesh' if isinstance(e, Mosquito) else 'tree_hit', e.x, e.y)
        if e.hp <= 0:
            e.dead = True; e.set('death'); s.play('mosquito_death' if isinstance(e, Mosquito) else 'tree_death', e.x, e.y)
            if isinstance(e, Mosquito): s.decals.append(dict(x=e.x + .3, y=e.y, r=random.uniform(.5, .9), c=(70, 10, 20)))
            s.burst(e.x, e.y, 1.0, 34, (200, 30, 50) if isinstance(e, Mosquito) else (160, 110, 60), 4.5)
        else: e.set('hit')
    def damage_hero(s, dmg, fx, fy):
        h = s.hero
        if h.dead or h.inv > 0: return
        h.hp -= dmg; h.flash = .15; h.inv = .45; s.spawn_dmg(h.x, h.y, 2.0, str(dmg), False, (255, 90, 90)); s.shake = 6; s.play('player_hurt'); s.burst(h.x, h.y, 1.2, 12, (255, 60, 60))
        if h.hp <= 0: h.hp = 0; h.dead = True; h.set('death'); s.play('player_death'); s.over = 0
        elif h.anim != 'attack': h.set('hit')
    # ---------- update
    def update(s, dt, events, auto=None):
        s.time += dt; s.banner = max(0, s.banner - dt)
        if s.freeze > 0: s.freeze -= dt; dt *= .15
        h = s.hero; keys = pygame.key.get_pressed(); mv = [0, 0]
        if auto is None:
            if keys[pygame.K_w] or keys[pygame.K_UP]: mv[0] -= 1; mv[1] -= 1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]: mv[0] += 1; mv[1] += 1
            if keys[pygame.K_a] or keys[pygame.K_LEFT]: mv[0] -= 1; mv[1] += 1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]: mv[0] += 1; mv[1] -= 1
            s.keys_walk = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
            for ev in events:
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_SPACE and not h.dead: s.start_attack(*s.mouse_world())
                    if ev.key == pygame.K_r and h.dead: s.reset()
                    if ev.key == pygame.K_F11: pygame.display.toggle_fullscreen()
                    if ev.key == pygame.K_F12: pygame.image.save(s.screen, 'vota_screenshot_%d.png' % int(time.time()))
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and not h.dead:
                    mx, my = s.mouse_world(); tgt = s.enemy_at(mx, my)
                    if tgt: h.atk_target = tgt; h.target = None
                    else: h.target = (mx, my); h.atk_target = None
        else: mv = auto.get('mv', [0, 0]); s.keys_walk = False; h.target = auto.get('target'); h.atk_target = auto.get('atk_target')
        if not h.dead:
            h.inv = max(0, h.inv - dt); h.atk_cd = max(0, h.atk_cd - dt); h.mp = max(30, h.mp - dt * 1.5)
            if h.anim == 'attack':
                info = s.hs.info('attack'); h.t += dt * info['fps']; f = int(h.t)
                if f >= 4 and not getattr(h, 'whoosh', False): h.whoosh = True; s.play('whoosh')
                if f >= 7 and not h.hit_done: h.hit_done = True; s.resolve_attack()
                if f >= info['frames']: h.set('idle'); h.whoosh = False
            elif h.anim == 'hit':
                h.t += dt * s.hs.info('hit')['fps']
                if h.t >= s.hs.info('hit')['frames']: h.set('idle')
            if h.anim in ('idle', 'run', 'walk'):
                vx = vy = 0; moving = False
                if h.atk_target is not None and not h.atk_target.dead:
                    dx, dy = h.atk_target.x - h.x, h.atk_target.y - h.y; d = math.hypot(dx, dy)
                    if d < 2.0 and h.atk_cd <= 0: s.start_attack(h.atk_target.x, h.atk_target.y)
                    elif d >= 1.8: vx, vy = dx / d, dy / d; moving = True
                    else: h.dir = dir_of(dx, dy)
                elif h.atk_target is not None: h.atk_target = None
                if mv != [0, 0]: n = math.hypot(*mv); vx, vy = mv[0] / n, mv[1] / n; moving = True; h.target = None; h.atk_target = None
                elif h.target is not None and h.atk_target is None:
                    dx, dy = h.target[0] - h.x, h.target[1] - h.y; d = math.hypot(dx, dy)
                    if d < .25: h.target = None
                    else: vx, vy = dx / d, dy / d; moving = True
                if h.anim in ('idle', 'run', 'walk'):
                    if moving:
                        walk = s.keys_walk; sp = s.hs.meta['walk_speed' if walk else 'run_speed']; h.dir = dir_of(vx, vy); a = 'walk' if walk else 'run'
                        moved = s.try_move(h, vx * sp * dt, vy * sp * dt)
                        if not moved and h.target is not None: h.target = None
                        h.set(a) if moved else h.set('idle')
                    else: h.set('idle')
                    info = s.hs.info(h.anim); h.t += dt * info['fps']; f = int(h.t) % info['frames']
                    if h.anim in ('run', 'walk') and f in (0, 8) and f != h.last_step: s.play('step%d' % random.randint(0, 2), vol=.5)
                    h.last_step = f if h.anim in ('run', 'walk') else -1
        else:
            info = s.hs.info('death'); h.t = min(h.t + dt * info['fps'], info['frames'] - .01); h.dead_t += dt; s.over = min(1, h.dead_t / 2.0)
        h.flash = max(0, h.flash - dt)
        s.update_enemies(dt)
        # camera
        tx, ty = s.w.to_screen(h.x, h.y); tx -= W / 2; ty -= H / 2 + 50; s.cam[0] += (tx - s.cam[0]) * min(1, dt * 6); s.cam[1] += (ty - s.cam[1]) * min(1, dt * 6); s.shake = max(0, s.shake - dt * 18)
        # fx
        for p in s.parts:
            p['t'] += dt; p['x'] += p['vx'] * dt; p['y'] += p['vy'] * dt; p['z'] += p['vz'] * dt; p['vz'] -= p['g'] * dt
        s.parts = [p for p in s.parts if p['t'] < p['life']]
        for d in s.dmgs: d['t'] += dt
        s.dmgs = [d for d in s.dmgs if d['t'] < 1.1]
        s.ambient_fx(dt)
        if s.ok_audio:
            near = min([math.hypot(e.x - h.x, e.y - h.y) for e in s.ents if isinstance(e, Mosquito) and not e.dead] or [99]); s.buzz_ch.set_volume(clamp(1 - near / 15, 0, 1) ** 1.5 * .55)
    def enemy_at(s, x, y):
        best = None; bd = 1.4
        for e in s.ents:
            if e.dead: continue
            ex, ey = s.w.to_screen(e.x, e.y); mx, my = pygame.mouse.get_pos() if not s.demo else (0, 0)
            zc = 1.9 if isinstance(e, Mosquito) else 2.0; ex2, ey2 = ex - s.cam[0], ey - s.cam[1] - zc * ZS
            d = math.hypot(mx - ex2, (my - ey2) * 1.1) / 62.0 if not s.demo else 9
            if d < bd: best, bd = e, d
        return best
    def start_attack(s, tx, ty):
        h = s.hero
        if h.atk_cd > 0 or h.anim == 'attack' or h.dead: return
        dx, dy = tx - h.x, ty - h.y
        if abs(dx) + abs(dy) < .01: dx, dy = math.cos(h.dir * math.pi / 4), math.sin(h.dir * math.pi / 4)
        n = math.hypot(dx, dy); h.atk_dir = (dx / n, dy / n); h.dir = dir_of(dx, dy); h.set('attack'); h.hit_done = False; h.whoosh = False; h.atk_cd = .9; h.target = None
    def resolve_attack(s):
        h = s.hero; ax = h.x + math.cos(h.dir * math.pi / 4) * 1.55; ay = h.y + math.sin(h.dir * math.pi / 4) * 1.55; hit = False
        s.streak = dict(t=0, x=h.x, y=h.y, d=h.dir)
        for e in s.ents:
            if e.dead: continue
            if math.hypot(e.x - ax, e.y - ay) < (1.45 if isinstance(e, Mosquito) else 1.9):
                crit = random.random() < .12; dmg = int(random.randint(19, 28) * (2 if crit else 1)); s.damage_enemy(e, dmg, crit); hit = True
        if not hit: s.play('whoosh', vol=.4)
    def update_enemies(s, dt):
        h = s.hero
        for e in s.ents:
            e.flash = max(0, e.flash - dt)
            if isinstance(e, Mosquito): s.upd_mosquito(e, dt)
            else: s.upd_gnarl(e, dt)
    def upd_mosquito(s, e, dt):
        h = s.hero; info = s.ms.info(e.anim); e.t += dt * info['fps']; dx, dy = h.x - e.x, h.y - e.y; d = math.hypot(dx, dy)
        if e.anim == 'death':
            if e.t >= info['frames'] - .01: e.t = info['frames'] - .01
            return
        e.cd = max(0, e.cd - dt)
        if e.anim in ('attack', 'hit'):
            if e.anim == 'attack' and int(e.t) >= 6 and not e.hit_done:
                e.hit_done = True
                if d < 2.7 and not h.dead: s.damage_hero(random.randint(8, 13), e.x, e.y); s.play('mosquito_attack', e.x, e.y)
            if e.t >= info['frames']: e.set('fly')
            return
        aggro = d < 10 and not h.dead
        if aggro:
            e.dir = dir_of(dx, dy)
            if d > 1.9: sp = 3.4; e.x += dx / d * sp * dt; e.y += dy / d * sp * dt
            elif e.cd <= 0: e.set('attack'); e.hit_done = False; e.cd = random.uniform(1.4, 2.2); s.play('mosquito_attack', e.x, e.y, .6)
        else:
            e.wt -= dt
            if e.wt <= 0 or math.hypot(e.wander[0] - e.x, e.wander[1] - e.y) < .3: e.wt = random.uniform(2, 4); a = random.uniform(0, 6.28); r = random.uniform(1, 4); e.wander = (e.home[0] + math.cos(a) * r, e.home[1] + math.sin(a) * r)
            wx, wy = e.wander[0] - e.x, e.wander[1] - e.y; wd = math.hypot(wx, wy) + 1e-6; e.dir = dir_of(wx, wy); e.x += wx / wd * 1.1 * dt; e.y += wy / wd * 1.1 * dt
        e.x = clamp(e.x, 2, s.w.N - 2); e.y = clamp(e.y, 2, s.w.N - 2)
    def upd_gnarl(s, e, dt):
        h = s.hero; info = s.gs.info(e.anim); e.t += dt * info['fps']; dx, dy = h.x - e.x, h.y - e.y; d = math.hypot(dx, dy)
        if e.anim == 'death':
            if e.t >= info['frames'] - .01: e.t = info['frames'] - .01
            return
        e.cd = max(0, e.cd - dt)
        if e.anim == 'attack':
            if int(e.t) >= 7 and not e.hit_done:
                e.hit_done = True; s.shake = max(s.shake, 5); s.play('tree_slam', e.x, e.y)
                if d < 3.2 and not h.dead: s.damage_hero(random.randint(18, 27), e.x, e.y)
            if e.t >= info['frames']: e.set('idle')
            return
        if e.anim == 'hit':
            if e.t >= info['frames']: e.set('idle')
            return
        if e.anim == 'idle' and e.t > info['frames']: e.t -= info['frames']
        if d < 5.0 and not h.dead:
            e.dir = dir_of(dx, dy)
            if d < 3.0 and e.cd <= 0: e.set('attack'); e.hit_done = False; e.cd = 2.4; s.play('tree_creak', e.x, e.y)
    def ambient_fx(s, dt):
        # fireflies / embers around the camera (embers rise: gravity is "wrong" here)
        cx, cy = s.w.to_world(s.cam[0] + W / 2, s.cam[1] + H / 2 + 60)
        if len(s.parts) < 160 and random.random() < dt * 14:
            a = random.uniform(0, 6.28); r = random.uniform(2, 11); kind = random.random()
            if kind < .55: s.parts.append(dict(x=cx + math.cos(a) * r, y=cy + math.sin(a) * r, z=random.uniform(.3, 2.2), vx=random.uniform(-.2, .2), vy=random.uniform(-.2, .2), vz=random.uniform(-.05, .15), life=random.uniform(3, 6), t=0, col=(90, 230, 220), g=0, r=3, amb=1))
            else: s.parts.append(dict(x=cx + math.cos(a) * r, y=cy + math.sin(a) * r, z=random.uniform(0, 1), vx=random.uniform(-.1, .1), vy=random.uniform(-.1, .1), vz=random.uniform(.25, .7), life=random.uniform(3, 6), t=0, col=(255, 70, 70), g=0, r=2, amb=1))
    # ---------- draw
    def draw(s):
        scr = s.screen; ox = oy = 0
        if s.shake > 0: ox, oy = random.randint(-int(s.shake), int(s.shake)), random.randint(-int(s.shake), int(s.shake))
        cx, cy = int(s.cam[0]) + ox, int(s.cam[1]) + oy; scr.fill((8, 9, 13))
        ch = s.w.chunk
        for gy in range(cy // ch, (cy + H) // ch + 1):
            for gx in range(cx // ch, (cx + W) // ch + 1):
                sf = s.w.chunk_surf(gx, gy)
                if sf: scr.blit(sf, (gx * ch - cx, gy * ch - cy))
        # ground decals + water
        for p, w_ in zip(s.w.ponds, s.w.wsurf):
            fr = int(s.time * p['fps']) % p['frames']; scr.blit(w_[fr], (p['sx'] - p['w'] / 2 - cx, p['sy'] - p['h'] / 2 - cy))
        for d in s.decals:
            sx, sy = s.w.to_screen(d['x'], d['y']); sf = pygame.Surface((int(d['r'] * 100), int(d['r'] * 50)), pygame.SRCALPHA); pygame.draw.ellipse(sf, d['c'] + (150,), sf.get_rect()); scr.blit(sf, (sx - cx - sf.get_width() / 2, sy - cy - sf.get_height() / 2))
        # collect drawables
        items = []; vis = lambda sx, sy, m=500: -m < sx - cx < W + m and -m < sy - cy < H + m
        for o in s.w.objs:
            t = o['type']
            if t not in s.w.psurf: continue
            sx, sy = s.w.to_screen(o['x'], o['y'])
            if vis(sx, sy): items.append((o['x'] + o['y'], 'prop', o, sx, sy))
        for e in s.ents:
            sx, sy = s.w.to_screen(e.x, e.y)
            if vis(sx, sy): items.append((e.x + e.y + (.01 if isinstance(e, Gnarl) else 0), 'ent', e, sx, sy))
        h = s.hero; hx, hy = s.w.to_screen(h.x, h.y); items.append((h.x + h.y, 'hero', h, hx, hy)); items.sort(key=lambda i: i[0])
        for _, kind, o, sx, sy in items:
            if kind == 'prop':
                lst = s.w.psurf[o['type']]; im = lst[o['variant'] % len(lst)]; a = s.w.props[o['type']]['anchor']
                sh = {'willow': (150, 66), 'deadtree': (96, 44), 'boulder': (96, 44), 'sigil': (70, 34)}.get(o['type'])
                if sh: scr.blit(s.shadows[sh], (sx - cx - sh[0] / 2, sy - cy - sh[1] / 2))
                scr.blit(im, (sx - cx - a[0], sy - cy - a[1]))
            else: s.draw_entity(o, sx - cx, sy - cy, kind == 'hero')
        # occlusion reveal: re-draw the hero faintly on top so she is never lost behind canopies
        fr = s.hs.get(h.anim, h.dir); info = s.hs.info(h.anim); fi = int(h.t); fi = fi % info['frames'] if info['loop'] else min(fi, info['frames'] - 1)
        ghost = fr[fi][0].copy(); ghost.set_alpha(88); scr.blit(ghost, (hx - cx + fr[fi][1], hy - cy + fr[fi][2]))
        # spear streak + particles + damage numbers
        s.draw_fx(cx, cy)
        # fog drift
        for i, fg in enumerate(s.fog):
            off = int((s.time * (7 + i * 5) + cx * (.2 + i * .1)) % 1280); fg_ = fg; scr.blit(fg_, (-off, 0)); scr.blit(fg_, (1280 - off, 0))
        # lighting: ambient multiply + hero lantern + ember lights
        amb = 176 + int(8 * math.sin(s.time * .4)); dark = pygame.Surface((W, H)); dark.fill((amb - 10, amb + 6, amb + 18))
        dark.blit(s.glow_big, (hx - cx - 210, hy - cy - 90 - 210), special_flags=pygame.BLEND_RGB_ADD)
        for o in s.w.objs:
            if o['type'].startswith('ruin'):
                sx, sy = s.w.to_screen(o['x'] - 0.1 * o['w'], o['y']); 
                if vis(sx, sy): g = s.glow[(200, 50, 70)]; dark.blit(pygame.transform.scale(g, (150, 100)), (sx - cx - 75, sy - cy - 50), special_flags=pygame.BLEND_RGB_ADD)
        for e in s.ents:
            if isinstance(e, Gnarl) and not e.dead:
                sx, sy = s.w.to_screen(e.x, e.y); 
                if vis(sx, sy): dark.blit(pygame.transform.scale(s.glow[(200, 50, 70)], (110, 110)), (sx - cx - 55, sy - cy - 2.6 * ZS - 55), special_flags=pygame.BLEND_RGB_ADD)
        scr.blit(dark, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        # demonic breath: slow crimson pulse in the vignette
        pulse = (math.sin(s.time * .35) * .5 + .5) ** 2; vg = s.vignette; scr.blit(vg, (0, 0))
        if pulse > .02: ov = pygame.Surface((W, H)); ov.fill((int(13 * pulse), 0, int(3 * pulse))); scr.blit(ov, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        if h.hp < h.maxhp * .3 and not h.dead: ov = pygame.Surface((W, H)); ov.fill((int(40 * (math.sin(s.time * 6) * .5 + .5)), 0, 0)); scr.blit(ov, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        s.draw_ui(cx, cy)
    def draw_entity(s, e, x, y, is_hero=False):
        scr = s.screen
        if isinstance(e, Hero): st, anim, d = s.hs, e.anim, e.dir; sh = (70, 34)
        elif isinstance(e, Mosquito): st, anim, d = s.ms, e.anim, e.dir; sh = (96, 44)
        else: st, anim, d = s.gs, e.anim, e.dir; sh = (150, 66)
        info = st.info(anim); frames = st.get(anim, d); f = int(e.t)
        f = f % info['frames'] if info['loop'] else min(f, info['frames'] - 1)
        if not (isinstance(e, Mosquito) and e.anim == 'death' and f > 5) and not (isinstance(e, Hero) and e.dead):
            scr.blit(s.shadows[sh], (x - sh[0] / 2, y - sh[1] / 2 + (4 if isinstance(e, Mosquito) else 0)))
        elif isinstance(e, Hero): scr.blit(s.shadows[(96, 44)], (x - 70, y - 22))
        surf, ox, oy = frames[f]
        if e.flash > 0: surf = surf.copy(); surf.fill((110, 80, 80), special_flags=pygame.BLEND_RGB_ADD)
        if isinstance(e, Hero) and e.inv > 0 and not e.dead and int(e.inv * 24) % 2: surf = surf.copy(); surf.set_alpha(150)
        scr.blit(surf, (x + ox, y + oy))
        if not isinstance(e, Hero) and not e.dead and (e.hp < e.maxhp or s.hover_near(e)):
            top = oy - 16 if isinstance(e, Mosquito) else oy - 8; bw = s.ui['eb'].get_width(); bx = x - bw / 2; by = y + top
            scr.blit(s.ui['eb'], (bx, by)); fw = int((bw - 10) * max(0, e.hp) / e.maxhp); scr.blit(s.ui['ebf'], (bx + 5, by + 3), (0, 0, fw, 6))
            tt = s.f_sm.render(e.name, True, (236, 214, 170)); scr.blit(tt, (x - tt.get_width() / 2, by - 16))
    def hover_near(s, e):
        if s.demo: return math.hypot(e.x - s.hero.x, e.y - s.hero.y) < 8
        return s.enemy_at(0, 0) is e
    def draw_fx(s, cx, cy):
        scr = s.screen
        if s.streak:
            st = s.streak; st['t'] += 1 / 60; k = st['t'] / .22
            if k < 1:
                a = st['d'] * math.pi / 4; p0 = s.w.to_screen(st['x'] + math.cos(a) * .5, st['y'] + math.sin(a) * .5, 1.05); p1 = s.w.to_screen(st['x'] + math.cos(a) * (1.9 + 1.3 * k), st['y'] + math.sin(a) * (1.9 + 1.3 * k), .95)
                sf = pygame.Surface((W, H), pygame.SRCALPHA)
                for wd, col in ((9, (255, 170, 60, int(70 * (1 - k)))), (5, (255, 220, 140, int(140 * (1 - k)))), (2, (255, 255, 235, int(230 * (1 - k))))): pygame.draw.line(sf, col, (p0[0] - cx, p0[1] - cy), (p1[0] - cx, p1[1] - cy), wd)
                scr.blit(sf, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
            else: s.streak = None
        for p in s.parts:
            sx, sy = s.w.to_screen(p['x'], p['y'], p['z']); k = p['t'] / p['life']; col = p['col']; a = (1 - k) if not p.get('amb') else math.sin(k * math.pi)
            g = s.glow.get(tuple(col)) or s.glow.setdefault(tuple(col), glow_surf(48, col)); sz = int(p['r'] * (8 if p.get('amb') else 5) * (1.0 if p.get('amb') else (1 - k * .5)))
            if sz < 2: continue
            gs = pygame.transform.scale(g, (sz * 2, sz * 2)); gs.fill((int(255 * a),) * 3, special_flags=pygame.BLEND_RGB_MULT); scr.blit(gs, (sx - cx - sz, sy - cy - sz), special_flags=pygame.BLEND_RGB_ADD)
        for d in s.dmgs:
            sx, sy = s.w.to_screen(d['x'], d['y'], d['z'] + d['t'] * 1.6); f = s.f_dmgc if d['crit'] else s.f_dmg; al = int(255 * clamp(1.4 - d['t'], 0, 1))
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                o = f.render(d['txt'], True, (30, 8, 8)); o.set_alpha(al); scr.blit(o, (sx - cx - o.get_width() / 2 + ox, sy - cy + oy))
            t = f.render(d['txt'], True, (255, 220, 90) if d['crit'] else d['col']); t.set_alpha(al); scr.blit(t, (sx - cx - t.get_width() / 2, sy - cy))
    def orb(s, cxp, cyp, frame, liquid, fill, rad=64):
        scr = s.screen; D = rad * 2; fr = pygame.transform.smoothscale(frame, (int(frame.get_width() * rad / 88 * .92), int(frame.get_height() * rad / 88 * .92))) if False else None
        base = pygame.Surface((D, D), pygame.SRCALPHA); pygame.draw.circle(base, (14, 6, 10, 235), (rad, rad), rad); scr.blit(base, (cxp - rad, cyp - rad))
        liq = pygame.transform.smoothscale(liquid, (D, D)); top = int(D * (1 - fill)); t = s.time
        if fill > 0.005:
            wave = int(math.sin(t * 3 + cxp) * 2); y0 = clamp(top + wave, 0, D - 1); scr.blit(liq, (cxp - rad, cyp - rad + y0), (0, y0, D, D - y0))
            for x in range(0, D, 2):
                yy = top + math.sin(x * .12 + t * 3 + cxp) * 2 + math.sin(x * .05 - t * 2) * 1.5
                dx = x - rad
                if abs(dx) < rad - 2 and 0 <= yy < D: scr.fill((255, 235, 220), (cxp - rad + x, cyp - rad + int(yy), 2, 1), special_flags=pygame.BLEND_RGB_ADD)
        gl = pygame.transform.smoothscale(s.ui['glass'], (D, D)); scr.blit(gl, (cxp - rad, cyp - rad))
        FR = int(rad * 2 * 272 / 176 * 1.0); fr = pygame.transform.smoothscale(frame, (FR, FR)); scr.blit(fr, (cxp - FR // 2, cyp - FR // 2))
    def draw_ui(s, cx, cy):
        scr = s.screen; h = s.hero
        bar = s.ui['bar']; bw = int(bar.get_width() * .86); bh = int(bar.get_height() * .86); bs = pygame.transform.smoothscale(bar, (bw, bh)); bx = W // 2 - bw // 2; by = H - bh - 2
        scr.blit(bs, (bx, by))
        sc = .86
        for i, sxx in enumerate(s.uij['slots']):
            px, py = bx + int(sxx * sc), by + int(66 * sc)
            if i == 0: scr.blit(s.ui['spear'], (px - 26, py - 26)); k = s.f_sm.render('LMB', True, (236, 214, 170)); scr.blit(k, (px - k.get_width() / 2, py + 22))
            if i == 0 and h.atk_cd > 0: ov = pygame.Surface((54, int(54 * h.atk_cd / .9)), pygame.SRCALPHA); ov.fill((0, 0, 0, 150)); scr.blit(ov, (px - 27, py - 27))
        s.orb(110, H - 92, s.ui['fhp'], s.ui['lhp'], h.hp / h.maxhp, 62); s.orb(W - 110, H - 92, s.ui['fmp'], s.ui['lmp'], h.mp / h.maxmp, 62)
        t = s.f_sm.render('%d / %d' % (h.hp, h.maxhp), True, (240, 210, 190)); scr.blit(t, (110 - t.get_width() / 2, H - 20)); t = s.f_sm.render('FAITH', True, (190, 215, 245)); scr.blit(t, (W - 110 - t.get_width() / 2, H - 20))
        if s.banner > 0:
            a = int(255 * clamp(min(s.banner, 6 - s.banner) / 1.2, 0, 1)); t = s.f_big.render('T H E   D R O W N E D   G R O V E', True, (236, 200, 140)); t2 = s.f_sm.render('Archonite  -  v0.00.00.2   |   LMB move/attack   WASD move   SPACE thrust   SHIFT walk', True, (190, 170, 150))
            for tt, yy in ((t, 90), (t2, 150)):
                sh = tt.copy(); sh.fill((0, 0, 0), special_flags=pygame.BLEND_RGB_MULT); sh.set_alpha(a); tt.set_alpha(a); scr.blit(sh, (W / 2 - tt.get_width() / 2 + 2, yy + 2)); scr.blit(tt, (W / 2 - tt.get_width() / 2, yy))
        if s.over > 0:
            ov = pygame.Surface((W, H), pygame.SRCALPHA); ov.fill((50, 0, 8, int(150 * s.over))); scr.blit(ov, (0, 0)); t = s.f_big.render('Y O U   H A V E   F A L L E N', True, (230, 70, 70)); t.set_alpha(int(255 * s.over)); scr.blit(t, (W / 2 - t.get_width() / 2, H / 2 - 40))
            t = s.f_mid.render('Press R to rise again', True, (220, 190, 170)); t.set_alpha(int(255 * s.over)); scr.blit(t, (W / 2 - t.get_width() / 2, H / 2 + 20))

def autopilot(g):
    h = g.hero; alive = [e for e in g.ents if not e.dead]
    if not alive: return {'mv': [0, 0]}
    e = min(alive, key=lambda e: math.hypot(e.x - h.x, e.y - h.y)); return {'mv': [0, 0], 'atk_target': e}

def main():
    demo = DEMO; g = Game(demo)
    if demo:
        i = sys.argv.index('--demo'); frames = int(sys.argv[i + 1]); outdir = sys.argv[i + 2]; os.makedirs(outdir, exist_ok=True); shots = set(int(x) for x in os.environ.get('VOTA_SHOTS', '').split(',') if x)
        if len(sys.argv) > i + 3: g.hero.x, g.hero.y = [float(v) for v in sys.argv[i + 3].split(',')]; g.cam = list(g.w.to_screen(g.hero.x, g.hero.y)); g.cam[0] -= W / 2; g.cam[1] -= H / 2 + 60
        t0 = time.time()
        for n in range(frames):
            pygame.event.pump(); g.update(1 / 60, [], autopilot(g)); g.draw()
            if n in shots: pygame.image.save(g.screen, os.path.join(outdir, 'frame_%04d.png' % n))
        print('demo ok: %d frames in %.1fs, hero hp %d' % (frames, time.time() - t0, g.hero.hp)); return
    running = True
    while running:
        dt = min(g.clock.tick(60) / 1000.0, .05); events = pygame.event.get()
        for ev in events:
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE): running = False
        g.update(dt, events); g.draw(); pygame.display.flip()
    pygame.quit()

if __name__ == '__main__': main()
