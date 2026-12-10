"""Additive / physical-model synthesis of the VotA sound set (numpy only): music loop, SFX, ambience.
Usage: python build_audio.py <assets_dir>"""
import sys, os, wave, math
import numpy as np
SR = 22050
rng = np.random.RandomState(7)
def T(d): return np.arange(int(d * SR)) / SR
def env(n, a=.01, d=.1, s=.6, r=.2):
    t = np.arange(n) / SR; e = np.minimum(t / max(a, 1e-4), 1) * (s + (1 - s) * np.exp(-np.maximum(t - a, 0) / max(d, 1e-4))); tail = n / SR - r
    return e * np.clip((n / SR - t) / max(r, 1e-4), 0, 1)
def noise(n): return rng.randn(n)
def fft_filter(x, lo=None, hi=None, order=2, bp_q=None):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); g = np.ones_like(f)
    if hi: g *= 1 / (1 + (f / hi) ** (2 * order))
    if lo: g *= 1 - 1 / (1 + (f / lo) ** (2 * order))
    return np.fft.irfft(X * g, len(x))
def formant(x, freqs, bws, gains):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); g = np.zeros_like(f)
    for fc, bw, ga in zip(freqs, bws, gains): g += ga * np.exp(-.5 * ((f - fc) / bw) ** 2)
    return np.fft.irfft(X * g, len(x))
def mixpad(*arrs):
    n = max(len(a) for a in arrs); return sum(np.pad(a, (0, n - len(a))) for a in arrs)
def save(path, x, stereo=False, peak=.92):
    x = np.asarray(x); x = x / max(np.abs(x).max(), 1e-6) * peak
    with wave.open(path, 'wb') as w:
        w.setnchannels(2 if stereo else 1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
def reverb(x, secs=3.2, wet=.45, stereo=True):
    n = int(secs * SR); t = np.arange(n) / SR
    irs = [noise(n) * np.exp(-t * 3.6 / secs * 2.0) * (1 - np.exp(-t * 60)) for _ in range(2)]
    irs = [fft_filter(i, hi=5200) for i in irs]; irs = [i / np.sqrt((i ** 2).sum()) for i in irs]
    L = len(x) + n; out = []
    for ir in irs:
        y = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L); y[:len(x)] += y[len(x):len(x) + 0].sum() * 0
        out.append(y)
    res = np.stack([x[:, None][:, 0].tolist() + [0] * n if False else np.concatenate([x, np.zeros(n)]) for _ in range(2)], 1)
    wetm = np.stack(out, 1); mix = res * (1 - wet) + wetm * wet * 1.6
    # wrap the tail around so the loop is seamless
    tail = mix[len(x):]; mix = mix[:len(x)].copy(); mix[:len(tail)] += tail[:len(mix)]
    return mix

# ----------------------------------------------------------------------------- music
def midi(m): return 440 * 2 ** ((m - 69) / 12)
def pad_note(f, dur, vib=.0, bright=.5):
    n = int(dur * SR); t = np.arange(n) / SR; y = np.zeros(n)
    for det in (-.007, 0, .006):
        ph = 2 * np.pi * f * (1 + det) * t + vib * np.sin(2 * np.pi * 5.1 * t) * .4
        for k in range(1, 14):
            if f * k > 5000: break
            y += np.sin(ph * k + k) * k ** -1.55 * (bright + (1 - bright) * np.exp(-k * .3))
    return y * env(n, 2.2, 1, .85, 2.8) / 3
def choir_note(f, dur, vowel=0):
    n = int(dur * SR); t = np.arange(n) / SR; ph = 2 * np.pi * f * t + .012 * np.sin(2 * np.pi * 5.4 * t) * np.minimum(t, 1) * 20
    src = sum(np.sin(ph * k) * k ** -1.0 for k in range(1, 30) if f * k < 6000) + .15 * fft_filter(noise(n), lo=1500, hi=5000)
    F = [(730, 1090, 2440), (570, 840, 2410), (300, 870, 2240)][vowel]
    y = formant(src, F, (90, 110, 160), (1.0, .55, .25)); return y * env(n, 2.8, 1, .9, 3.0)
def bell(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR; y = np.zeros(n)
    for ratio, amp, dec in ((1, 1, 1.0), (2.01, .5, .7), (2.76, .35, .55), (4.07, .22, .4), (5.4, .12, .3), (.5, .4, 1.4)):
        y += amp * np.sin(2 * np.pi * f * ratio * t + .3) * np.exp(-t * 2.2 / (dec * dur * .55))
    return y * np.minimum(t / .004, 1)
def cimbalom(f, dur=1.6):
    n = int(dur * SR); t = np.arange(n) / SR; y = np.zeros(n)
    for k, a in ((1, 1), (2, .6), (3, .45), (4.01, .3), (5.02, .22), (6.03, .15), (7.1, .1)): y += a * np.sin(2 * np.pi * f * k * t + k) * np.exp(-t * (3 + k * 1.5))
    return (y + .25 * fft_filter(noise(n), lo=2000, hi=6000) * np.exp(-t * 80)) * np.minimum(t / .001, 1)
def flute(f, dur, vib=1):
    n = int(dur * SR); t = np.arange(n) / SR; vv = vib * .006 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(t * 1.5, 1)
    y = np.sin(2 * np.pi * f * (t + vv * t * 0)) + .25 * np.sin(4 * np.pi * f * t) + .06 * np.sin(6 * np.pi * f * t)
    y = y * (1 + .12 * np.sin(2 * np.pi * 5.2 * t)) + .09 * fft_filter(noise(n), lo=f * 1.2, hi=f * 4) * 1.5
    return y * env(n, .12, .5, .75, .6)
def taiko(dur=2.4):
    n = int(dur * SR); t = np.arange(n) / SR; fr = 46 + 70 * np.exp(-t * 14); y = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 2.1)
    return y + .22 * fft_filter(noise(n), hi=900) * np.exp(-t * 11)

def music(path):
    dur = 96.0; n = int(dur * SR); L = np.zeros(n); R = np.zeros(n); bar = 4.0     # 60 bpm, 24 bars
    def add(x, t0, pan=0, g=1.0):
        i = int(t0 * SR)
        if i < 0: x = x[-i:]; i = 0
        m = min(len(x), n - i)
        if m <= 0: return
        L[i:i + m] += x[:m] * g * (1 - max(pan, 0)); R[i:i + m] += x[:m] * g * (1 + min(pan, 0))
    D = 38  # D2   Hungarian-minor / Phrygian-dominant colour: D Eb F# G A Bb C#
    prog = [(0, 7, 15), (-2, 5, 12), (-4 + 5, 8, 15), (-2, 5, 10)]            # offsets over D: i, bVI-ish, bII..., chosen for a restless modal drift
    chords = [[D + 12, D + 19, D + 27 - 12 + 12], [D + 8 + 12 - 12 + 12, D + 15 + 12, D + 20 + 12], [D + 1 + 12, D + 8 + 12, D + 13 + 12], [D + 7 + 12, D + 14 + 12, D + 19 + 12]]
    chords = [[50, 57, 62, 65], [46, 53, 58, 62], [49, 56, 61, 64], [45, 52, 57, 61]]     # Dm, Bb, C#dim-ish (Db), A(add b2) -> drifts
    chords = [[50, 57, 62, 66 - 1], [46, 53, 58, 63], [51, 58, 62, 67], [45, 52, 57, 61]]
    for b in range(24):
        ch = chords[(b // 2) % 4]
        if b % 2 == 0:
            for k, m in enumerate(ch): add(pad_note(midi(m), 9.0, vib=.3, bright=.35), b * bar, pan=(-.4 + k * .27), g=.30)
            add(choir_note(midi(ch[0] + 12), 9.0, (b // 2) % 3), b * bar + .4, pan=.15, g=.12)
            add(choir_note(midi(ch[2] + 12), 9.0, (b // 2 + 1) % 3), b * bar + .8, pan=-.2, g=.09)
        add(np.sin(2 * np.pi * midi(ch[0] - 24) * T(bar + 1.0)) * env(int((bar + 1) * SR), 1.2, 1, .8, 1.5), b * bar, g=.55)    # sub drone
    # lonely flute motif (D Phrygian dominant): every 4 bars from bar 4
    scale = [62, 63, 66, 67, 69, 70, 73, 74]
    motif = [(0, 2, 7.0), (1, 2, 1.5), (0, 1, 1), (0, 5.0, 3), (3, 2.5, 4), (2, 1, 1), (1, 4, 2)]
    for ph in range(5):
        t0 = (3 + ph * 4.5) * bar; idxs = [4, 3, 2, 1, 2, 3, 4, 5, 3][:(5 + ph % 3)]; tt = t0
        for j, ix in enumerate(idxs):
            d_ = [3.0, 1.2, 1.0, 4.0, 1.5, 1.0, 2.0, 5.0, 4.0][j]; add(flute(midi(scale[ix]), d_ + 1.2), tt, pan=.28, g=.20); tt += d_
    for q in range(40):    # cimbalom sprinkles
        t0 = 2 + q * 2.3 + rng.rand() * 1.5; m = [50, 57, 62, 63, 66, 69, 74][rng.randint(7)] + (12 if rng.rand() < .3 else 0)
        add(cimbalom(midi(m)), t0, pan=rng.uniform(-.6, .6), g=.14)
    for b in range(0, 24, 4):                       # taiko + bell
        add(taiko(), b * bar + .0, g=.7); add(taiko(), b * bar + 2.0, g=.4)
        add(bell(midi(74 if b % 8 else 62), 7.0), b * bar + 1.0, pan=-.3, g=.22)
    for k in range(96): add(taiko(.5) * .22, k * 1.0 + (0 if k % 2 == 0 else .0), g=.35 if k % 4 else .5) if False else None
    for k in range(0, 96, 2):   # distant heartbeat
        h = np.sin(2 * np.pi * 52 * T(.35)) * np.exp(-T(.35) * 18); add(h, k * 1.0, g=.14); add(h * .7, k * 1.0 + .22, g=.1)
    for b in range(0, 24, 6):    # rising rumble swells
        sw = fft_filter(noise(int(14 * SR)), hi=380) * np.sin(np.linspace(0, math.pi, int(14 * SR))) ** 2; add(sw, b * bar - 1, g=.9)
    mix = np.stack([L, R], 1); mix = reverb(mix[:, 0] * 0 + (mix[:, 0] + mix[:, 1]) / 2, 3.8, .5) * .75 + mix * .55
    save(path, mix, True, .85)

# ----------------------------------------------------------------------------- SFX
def sfx(out):
    def S_(name, x, peak=.9): save(os.path.join(out, name + '.wav'), x, False, peak)
    for k in range(3):   # mud footsteps: thump + squelch
        n = int(.32 * SR); t = np.arange(n) / SR; th = np.sin(2 * np.pi * (70 + k * 9) * t * (1 - t)) * np.exp(-t * 22)
        sq = fft_filter(noise(n), lo=300 + 80 * k, hi=1800 + 300 * k) * np.exp(-t * 14) * (1 + .6 * np.sin(2 * np.pi * (28 + 5 * k) * t * (1 + t * 6)))
        S_('step%d' % k, th * .8 + sq * .7 + .15 * fft_filter(noise(n), lo=2500) * np.exp(-t * 60))
    n = int(.5 * SR); t = np.arange(n) / SR; sw = fft_filter(noise(n), lo=500, hi=2600) * (1 - t / .5) + fft_filter(noise(n), lo=2200, hi=7500) * (t / .5); S_('whoosh', sw * np.sin(np.pi * np.clip(t / .42, 0, 1)) ** 1.3)
    n = int(.4 * SR); t = np.arange(n) / SR; S_('hit_flesh', np.sin(2 * np.pi * 95 * t * (1 - t * .8)) * np.exp(-t * 24) + .6 * fft_filter(noise(n), lo=200, hi=2500) * np.exp(-t * 28) + .25 * np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 90))
    def voice(f0, dur, vowel, drop=0.3, gain=1.0):
        n = int(dur * SR); t = np.arange(n) / SR; f = f0 * (1 - drop * (t / dur)); ph = 2 * np.pi * np.cumsum(f) / SR
        src = sum(np.sin(ph * k) * k ** -1.1 for k in range(1, 28)) + .25 * fft_filter(noise(n), lo=1200, hi=6000)
        F = {'a': (800, 1200, 2800), 'o': (500, 900, 2600), 'e': (550, 1800, 2600)}[vowel]
        return formant(src, F, (110, 140, 200), (1, .6, .3)) * env(n, .015, .25, .5, .12) * gain
    S_('player_hurt', voice(330, .42, 'a', .35)); d_ = voice(300, 1.1, 'o', .6); S_('player_death', mixpad(d_, np.concatenate([np.zeros(int(.7 * SR)), np.sin(2 * np.pi * 60 * T(.6)) * np.exp(-T(.6) * 9) * .8 + .3 * fft_filter(noise(len(T(.6))), hi=600) * np.exp(-T(.6) * 10)])))
    n = int(1.0 * SR); t = np.arange(n) / SR; bz = np.zeros(n); fm = 460 + 40 * np.sin(2 * np.pi * 7 * t) + 18 * np.sin(2 * np.pi * 3 * t)
    ph = 2 * np.pi * np.cumsum(fm) / SR
    for k in range(1, 9): bz += np.sin(ph * k + k) * k ** -1.15
    bz = bz * (1 + .55 * np.sin(2 * np.pi * 92 * t)) + .12 * fft_filter(noise(n), lo=3000)
    bz[-200:] *= np.linspace(1, 0, 200); S_('mosquito_buzz', bz * .6)
    n = int(.55 * SR); t = np.arange(n) / SR; fr = 900 + 2400 * t / .55; ph = 2 * np.pi * np.cumsum(fr) / SR
    S_('mosquito_attack', (np.sin(ph) + .5 * np.sin(2 * ph)) * np.sin(np.pi * np.clip(t / .5, 0, 1)) * .5 + .5 * fft_filter(noise(n), lo=3500) * np.exp(-t * 6) * (t > .3))
    n = int(1.0 * SR); t = np.arange(n) / SR; fr = 520 * np.exp(-t * 2.6); ph = 2 * np.pi * np.cumsum(fr) / SR; y = sum(np.sin(ph * k) * k ** -1.2 for k in range(1, 7)) * np.exp(-t * 3.0) * (1 + .6 * np.sin(2 * np.pi * 70 * t))
    S_('mosquito_death', y * .7 + fft_filter(noise(n), lo=150, hi=1800) * np.exp(-t * 24) * .9 + np.sin(2 * np.pi * 55 * t) * np.exp(-t * 14) * .6)
    n = int(.4 * SR); t = np.arange(n) / SR; S_('mosquito_hurt', (np.sin(2 * np.pi * np.cumsum(1500 - 900 * t / .4) / SR)) * np.exp(-t * 9) * .6 + .3 * fft_filter(noise(n), lo=2500) * np.exp(-t * 30))
    n = int(1.4 * SR); t = np.arange(n) / SR; base = fft_filter(noise(n), lo=60, hi=420) * (.6 + .4 * np.sin(2 * np.pi * 7 * t ** 1.2)); S_('tree_creak', formant(base + .2 * noise(n) * 0, [140, 310, 520], (40, 60, 90), (1, .8, .4)) * np.sin(np.pi * t / 1.4))
    n = int(.9 * SR); t = np.arange(n) / SR; S_('tree_slam', np.sin(2 * np.pi * 48 * t * (1 - t * .5)) * np.exp(-t * 6) + .7 * fft_filter(noise(n), hi=900) * np.exp(-t * 9) + .5 * fft_filter(noise(n), lo=800, hi=4000) * np.exp(-t * 30) * (1 + np.sin(2 * np.pi * 90 * t) * .5))
    n = int(.35 * SR); t = np.arange(n) / SR; S_('tree_hit', (np.sin(2 * np.pi * 180 * t) * .6 + np.sin(2 * np.pi * 311 * t) * .4) * np.exp(-t * 26) + .4 * fft_filter(noise(n), lo=500, hi=3000) * np.exp(-t * 40))
    n = int(2.6 * SR); t = np.arange(n) / SR; crack = fft_filter(noise(n), lo=500, hi=5000) * (rng.rand(n) < .004 + .012 * (t < .8)) * 0 + fft_filter(noise(n), lo=400, hi=4500) * np.exp(-t * 3) * (np.abs(np.sin(t * 90 * (1 + t))) > .85)
    S_('tree_death', mixpad(fft_filter(noise(n), lo=50, hi=380) * np.sin(np.pi * np.clip(t / 2.2, 0, 1)) * .9 + crack * .6, np.concatenate([np.zeros(int(1.7 * SR)), np.sin(2 * np.pi * 44 * T(.9)) * np.exp(-T(.9) * 5) + .6 * fft_filter(noise(len(T(.9))), hi=700) * np.exp(-T(.9) * 7)])))
    n = int(.12 * SR); t = np.arange(n) / SR; S_('ui_click', np.sin(2 * np.pi * 880 * t) * np.exp(-t * 40) + .5 * np.sin(2 * np.pi * 1320 * t) * np.exp(-t * 55))
    # ambience: crickets, frogs, wind, far bell
    n = 24 * SR; t = np.arange(n) / SR; cr = np.zeros(n)
    for k, f in enumerate((4100, 4400, 3700)): cr += np.sin(2 * np.pi * f * t + 3 * np.sin(2 * np.pi * 31 * t)) * (np.sin(2 * np.pi * (14 + k * 2.3) * t) > .6) * (np.sin(2 * np.pi * (.11 + .03 * k) * t + k) > .1) * .06
    fr = np.zeros(n)
    for _ in range(14):
        t0 = rng.uniform(0, 22); m = int(.5 * SR); tt = np.arange(m) / SR; i = int(t0 * SR); f0 = rng.uniform(120, 200)
        pulse = np.sin(2 * np.pi * f0 * tt * (1 + .3 * tt)) * (np.sin(2 * np.pi * 26 * tt) > 0) * np.exp(-tt * 5); fr[i:i + m] += formant(pulse, (480, 1100), (150, 300), (1, .5)) * .18
    wind = fft_filter(noise(n), lo=120, hi=900) * (.4 + .6 * (np.sin(2 * np.pi * t / 12) * .5 + .5)) * .35 + fft_filter(noise(n), lo=2000, hi=5000) * .02
    far = np.zeros(n)
    for t0, m_ in ((3.0, 62), (13.5, 63)):
        b_ = bell(midi(m_ + 12), 8.0) * .06; i = int(t0 * SR); far[i:i + len(b_)] += b_[:n - i]
    amb = cr + fr + wind + far
    # make loop seamless via crossfade
    f = int(2 * SR); amb[:f] = amb[:f] * np.linspace(0, 1, f) + amb[-f:] * np.linspace(1, 0, f); amb = amb[:-f]
    amb = np.stack([amb, np.roll(amb, 997)], 1); amb = reverb(amb[:, 0], 2.0, .25) * .8 + amb * .4
    save(os.path.join(out, 'ambience.wav'), amb, True, .6)

if __name__ == '__main__':
    out = os.path.join(sys.argv[1], 'audio'); os.makedirs(out, exist_ok=True)
    sfx(out); print('sfx done', flush=True); music(os.path.join(out, 'music_grove.wav')); print('music done')
