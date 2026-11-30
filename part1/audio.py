"""Soundtrack for Part 1: synthesized music + foley + processed voices, mixed to a 48 kHz stereo WAV."""
import math, os, sys, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from common import SR, BUILD, LINE_TIMES as L, voice, line_end, word_time
from timeline import build, events

T = build()
DUR = T["end"] + 0.3
N = int(DUR * SR)
rng = np.random.default_rng(7)

# ================================================================ dsp helpers
def tt(d): return np.arange(int(d * SR)) / SR

def env_ad(n, a=0.005, d=0.3, curve=4.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) * curve / max(d, 1e-4))
    return e

def fade(sig, fi=0.003, fo=0.01):
    n = len(sig); a = min(n, int(fi * SR)); b = min(n, int(fo * SR))
    if a: sig[:a] *= np.linspace(0, 1, a)
    if b: sig[-b:] *= np.linspace(1, 0, b)
    return sig

def lp(x, f, order=2):
    return sosfilt(butter(order, min(f, SR / 2 - 100) / (SR / 2), "low", output="sos"), x)

def hp(x, f, order=2):
    return sosfilt(butter(order, f / (SR / 2), "high", output="sos"), x)

def bp(x, f1, f2, order=2):
    return sosfilt(butter(order, [f1 / (SR / 2), min(f2, SR / 2 - 100) / (SR / 2)], "band", output="sos"), x)

def noise(d): return rng.uniform(-1, 1, int(d * SR))

def mtof(m): return 440.0 * 2 ** ((m - 69) / 12)

NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
def nf(name):
    p, o = (name[:-1], int(name[-1]))
    return mtof(12 * (o + 1) + NOTE[p])

def chirp(f0, f1, d, shape="exp"):
    n = int(d * SR); k = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** k if shape == "exp" else f0 + (f1 - f0) * k
    return np.sin(2 * np.pi * np.cumsum(f) / SR)

def pan_gain(p):
    a = (p + 1) * np.pi / 4
    return math.cos(a), math.sin(a)

def reverb_ir(length=1.4, decay=3.0, lpf=6000, seed=1):
    r = np.random.default_rng(seed)
    n = int(length * SR); t = np.arange(n) / SR
    irs = []
    for ch in range(2):
        x = r.standard_normal(n) * np.exp(-t * decay)
        x = lp(x, lpf); x[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
        irs.append(x / np.sqrt(np.sum(x * x)))
    return irs

IR_ROOM = reverb_ir(0.9, 6.0, 5000, 1)
IR_HALL = reverb_ir(2.6, 2.2, 4500, 2)
# dialogue: a tiny, dead room (~0.35 s tail) mixed very low - just enough air that the voices don't sound pasted on,
# without the echoey tail the 1 s kitchen room gave them
IR_VOICE = reverb_ir(0.3, 20.0, 4500, 3)

def add_reverb(st, ir, wet):
    out = []
    for ch in range(2):
        y = fftconvolve(st[ch], ir[ch])[: len(st[ch])]
        out.append(st[ch] + wet * y)
    return out

# ================================================================ instruments
def ks(freq, d, decay=0.996, bright=0.6, seed=0):
    r = np.random.default_rng(seed)
    Np = max(2, int(SR / freq)); n = int(d * SR)
    buf = r.uniform(-1, 1, Np)
    if bright < 1:
        for _ in range(int((1 - bright) * 6)): buf = 0.5 * (buf + np.roll(buf, 1))
    out = np.zeros(n + Np * 2)
    out[:Np] = buf
    i = Np
    while i < n:
        prev = out[i - Np:i]
        before = out[i - Np - 1] if i - Np - 1 >= 0 else 0.0
        shifted = np.concatenate(([before], prev[:-1]))
        out[i:i + Np] = decay * 0.5 * (prev + shifted)
        i += Np
    out = out[:n]
    return fade(out - np.mean(out), 0.001, 0.03)

def pluck(freq, d=0.8, vol=1.0, bright=0.6, decay=0.996, seed=None):
    s = ks(freq, d, decay, bright, seed if seed is not None else int(freq * 10) % 9999)
    return s * vol / (np.max(np.abs(s)) + 1e-9)

def marimba(freq, d=0.5, vol=1.0):
    t = tt(d)
    s = (np.sin(2 * np.pi * freq * t) * np.exp(-t * 7) + 0.35 * np.sin(2 * np.pi * freq * 3.93 * t) * np.exp(-t * 22)
         + 0.12 * np.sin(2 * np.pi * freq * 9.2 * t) * np.exp(-t * 50))
    return fade(s * vol * np.minimum(1, t / 0.002))

def glock(freq, d=1.0, vol=1.0):
    t = tt(d)
    s = (np.sin(2 * np.pi * freq * t) * np.exp(-t * 3.5) + 0.5 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t * 7)
         + 0.25 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t * 12))
    return fade(s * vol * np.minimum(1, t / 0.001))

def celesta(freq, d=1.2, vol=1.0):
    t = tt(d)
    s = (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 3) + 0.15 * np.sin(2 * np.pi * freq * 4.01 * t) * np.exp(-t * 6))
    return fade(s * np.exp(-t * 2.6) * vol * np.minimum(1, t / 0.002))

def bass(freq, d=0.5, vol=1.0, stac=False):
    t = tt(d)
    s = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t) + 0.1 * np.sin(2 * np.pi * freq * 3 * t)
    e = np.exp(-t * (14 if stac else 3.2)) * np.minimum(1, t / 0.004)
    return fade(s * e * vol)

def pad(freqs, d, vol=1.0, att=0.6, rel=0.8, vib=5.0, formant=True):
    t = tt(d); out = np.zeros(len(t))
    for i, f in enumerate(freqs):
        for det in (-0.12, 0.0, 0.11):
            ph = 2 * np.pi * np.cumsum(f * (1 + det / 100 * 3) * (1 + 0.004 * np.sin(2 * np.pi * vib * t + i))) / SR
            # 'aah' vowel: weight harmonics by two formant bumps (~800 Hz and ~1200 Hz)
            for h in range(1, 9):
                fh = f * h
                w = (np.exp(-((fh - 800) / 350) ** 2) + 0.6 * np.exp(-((fh - 1200) / 300) ** 2) + 0.25 / h) if formant else 1 / h
                out += w * np.sin(h * ph) / 3
    e = np.minimum(1, t / att) * np.minimum(1, (d - t) / rel)
    return fade(out * e * vol / (np.max(np.abs(out)) + 1e-9))

def saw_stab(freqs, d=1.2, vol=1.0):
    t = tt(d); out = np.zeros(len(t))
    for f in freqs:
        for det in (-0.004, 0.0, 0.005):
            for h in range(1, 18):
                if f * h > 9000: break
                out += np.sin(2 * np.pi * f * (1 + det) * h * t) / h
    e = np.exp(-t * 2.2) * np.minimum(1, t / 0.01)
    out = lp(out * e, 2800)
    return fade(out * vol / (np.max(np.abs(out)) + 1e-9))

def timpani(freq=55, d=1.5, vol=1.0):
    t = tt(d)
    f = freq * (1 + 0.6 * np.exp(-t * 30))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.5)
    s += lp(noise(d), 400) * np.exp(-t * 18) * 0.5
    return fade(s * vol)

# ================================================================ mixer
class Bus:
    def __init__(self): self.L = np.zeros(N); self.R = np.zeros(N)
    def add(self, sig, t, gain=1.0, pan=0.0):
        if t >= DUR: return
        i = int(t * SR)
        if i < 0: sig = sig[-i:]; i = 0
        n = min(len(sig), N - i)
        if n <= 0: return
        gl, gr = pan_gain(pan)
        self.L[i:i + n] += sig[:n] * gain * gl; self.R[i:i + n] += sig[:n] * gain * gr
    def stereo(self): return [self.L, self.R]

voices, sfx, music = Bus(), Bus(), Bus()

# ================================================================ voices
def place_voices():
    pans = {"milo": 0.18, "phoebe": -0.22, "grandma": 0.45}
    for k in sorted(L):
        v = voice(k); a = v["audio"].astype(np.float64)
        if v["who"] == "grandma":
            a = np.tanh(a * 2.2) / np.tanh(2.2)
            a = lp(a, 5200)
            ech = np.zeros(len(a) + int(1.4 * SR))
            for j, (dly, g) in enumerate([(0, 1.0), (0.21, 0.42), (0.42, 0.24), (0.63, 0.12), (0.84, 0.06)]):
                s = int(dly * SR); ech[s:s + len(a)] += a * g
            st = add_reverb([ech, ech.copy()], IR_HALL, 0.32)
            voices.L[int(L[k] * SR): int(L[k] * SR) + len(st[0])] += st[0][: N - int(L[k] * SR)] * 0.6
            voices.R[int(L[k] * SR): int(L[k] * SR) + len(st[1])] += st[1][: N - int(L[k] * SR)] * 0.66
        else:
            voices.add(a, L[k], 1.0, pans[v["who"]])

# ================================================================ step timing from the animation
def footsteps():
    import scene
    times = []
    prev = None
    for i in range(int(T["kitchen"] * 120), int(T["hide"] * 120)):
        t = i / 120
        wa = scene.MILO_A.get("walk_amt", t); tip = scene.MILO_A.get("tiptoe", t)
        x = scene.MILO_A.get("x", t)
        if wa < 0.3: prev = None; continue
        k = 0.052 if tip < 0.5 else 0.03
        ph = x * k
        cur = math.floor((ph - math.pi / 2) / math.pi)
        if prev is not None and cur != prev:
            times.append((t, tip >= 0.5, x))
        prev = cur
    return times

# ================================================================ sfx
def sfx_sniff(n=2, who="milo"):
    out = np.zeros(int(0.5 * SR))
    for k in range(n):
        d = 0.11; s = bp(noise(d), 1800 if who == "milo" else 2600, 7000)
        e = np.linspace(0.2, 1, len(s)) ** 2; e[-200:] *= np.linspace(1, 0, 200)
        st = int(k * 0.17 * SR); out[st:st + len(s)] += s * e * (0.9 if k == 0 else 1.0)
    return out

def sfx_pop(p=1.0):
    d = 0.12; t = tt(d)
    s = np.sin(2 * np.pi * np.cumsum(900 * p * np.exp(-t * 25) + 300 * p) / SR) * np.exp(-t * 35)
    return fade(s)

def sfx_whoosh(d=0.4, f0=500, f1=3500):
    n = int(d * SR); x = noise(d); out = np.zeros(n)
    hop = 512
    for i in range(0, n, hop):
        u = i / n; fc = f0 * (f1 / f0) ** (math.sin(u * math.pi))
        seg = x[i:i + hop * 2]
        out[i:i + len(seg)] += bp(seg, max(80, fc * 0.6), fc * 1.6, 1) * np.hanning(len(seg))
    e = np.sin(np.linspace(0, np.pi, n)) ** 1.5
    return out * e

def sfx_boing(f=320, d=0.35):
    t = tt(d)
    f_t = f * (1 + 0.8 * (1 - np.exp(-t * 20))) * (1 + 0.06 * np.sin(2 * np.pi * 22 * t))
    return fade(np.sin(2 * np.pi * np.cumsum(f_t) / SR) * np.exp(-t * 8))

def sfx_step(soft=1):
    d = 0.08; s = lp(noise(d), 1200) * env_ad(int(d * SR), 0.002, 0.03)
    s += np.sin(2 * np.pi * 90 * tt(d)) * env_ad(int(d * SR), 0.002, 0.04) * 0.8
    return s * (0.6 if soft else 1)

def sfx_squeak():
    d = 0.22; t = tt(d)
    f = 1300 - 500 * t / d + 60 * np.sin(2 * np.pi * 30 * t)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.linspace(0, np.pi, len(t)))
    return s * 0.6 + bp(noise(d), 2000, 6000) * 0.15 * np.exp(-t * 10)

def sfx_ding(f=1568):
    return glock(f, 1.4, 1.0) + 0.6 * glock(f * 1.5, 1.4, 0.6)

def sfx_scratch():
    d = 0.42; t = tt(d)
    rate = np.sin(2 * np.pi * 7 * t)
    f = 300 + 900 * np.abs(rate)
    s = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.25 + bp(noise(d), 800, 5000) * np.abs(rate)
    return fade(lp(s, 6000) * np.exp(-t * 2))

def sfx_glint():
    t = tt(0.6)
    return (np.sin(2 * np.pi * 3520 * t) + 0.5 * np.sin(2 * np.pi * 5280 * t) + 0.3 * np.sin(2 * np.pi * 7040 * t)) * np.exp(-t * 9) * 0.6

def sfx_hit():
    st = saw_stab([nf("C3"), nf("Gb3"), nf("C4"), nf("Eb4")], 1.8, 1.0)
    tp = timpani(49, 1.8, 1.2)
    n = max(len(st), len(tp)); out = np.zeros(n); out[:len(st)] += st; out[:len(tp)] += tp
    return out

def sfx_clink(seed):
    r = np.random.default_rng(seed); d = 0.25; t = tt(d)
    s = np.zeros(len(t))
    for f in r.uniform(1800, 5200, 4):
        s += np.sin(2 * np.pi * f * t) * np.exp(-t * r.uniform(25, 45))
    return s * 0.3

def sfx_freeze():
    d = 1.2; t = tt(d)
    s = bp(noise(d), 5000, 12000) * np.exp(-t * 5) * 0.5
    for f in (2093, 2637, 3136, 4186):
        s += np.sin(2 * np.pi * f * t) * np.exp(-t * 4) * 0.25
    return s

def sfx_tick(tock=0):
    d = 0.06; t = tt(d)
    f = 2400 if not tock else 1700
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 120) + bp(noise(d), 3000, 9000) * np.exp(-t * 200) * 0.6)

def sfx_gulp():
    out = np.zeros(int(0.5 * SR))
    for k, (f0, f1, g) in enumerate([(700, 180, 1.0), (500, 150, 0.6)]):
        s = chirp(f0, f1, 0.13) * np.sin(np.linspace(0, np.pi, int(0.13 * SR))) * g
        st = int(k * 0.2 * SR); out[st:st + len(s)] += s
    return out

def sfx_dink():
    t = tt(0.12)
    return np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 60) * 0.6 + np.sin(2 * np.pi * 950 * t) * np.exp(-t * 40) * 0.3

def sfx_rustle(d=0.8):
    s = np.zeros(int(d * SR))
    for k in range(9):
        st = int(rng.uniform(0, d - 0.12) * SR); seg = hp(noise(0.12), 2500) * env_ad(int(0.12 * SR), 0.01, 0.05)
        s[st:st + len(seg)] += seg * rng.uniform(0.4, 1.0)
    return s

def sfx_crickets(d=2.2):
    s = np.zeros(int(d * SR)); t0 = 0.0
    while t0 < d - 0.3:
        for k in range(3):
            tc = t0 + k * 0.05; n = int(0.035 * SR)
            t = np.arange(n) / SR
            seg = np.sin(2 * np.pi * 4600 * t) * np.sin(np.linspace(0, np.pi, n)) * (0.5 + 0.5 * np.sin(2 * np.pi * 120 * t))
            i = int(tc * SR); s[i:i + n] += seg[: len(s) - i]
        t0 += rng.uniform(0.45, 0.7)
    return s

def sfx_slide(f0=1500, f1=650, d=0.7):
    t = tt(d)
    f = f0 * (f1 / f0) ** (t / d) * (1 + 0.012 * np.sin(2 * np.pi * 6 * t))
    return fade(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.linspace(0, np.pi, len(t))) ** 0.7)

def sfx_huff():
    d = 0.25; t = tt(d)
    return lp(noise(d), 1500) * np.exp(-t * 14) * np.minimum(1, t / 0.01)

def sfx_stomp():
    d = 0.3; t = tt(d)
    return np.sin(2 * np.pi * np.cumsum(110 * np.exp(-t * 8) + 40) / SR) * np.exp(-t * 14) + lp(noise(d), 600) * np.exp(-t * 30) * 0.4

def sfx_harp(base="C5", up=True, n=10, step=0.045):
    scale = [0, 2, 4, 7, 9]
    root = 12 * (int(base[-1]) + 1) + NOTE[base[:-1]]
    notes = [root + scale[i % 5] + 12 * (i // 5) for i in range(n)]
    if not up: notes = notes[::-1]
    out = np.zeros(int((n * step + 1.6) * SR))
    for i, m in enumerate(notes):
        s = pluck(mtof(m), 1.5, 0.5, bright=0.5, decay=0.998)
        st = int(i * step * SR); out[st:st + len(s)] += s
    return out

def render_sfx(ev, steps):
    for e in ev:
        nm, t = e["name"], e["t"]; pan = e.get("pan", 0.0)
        if nm == "plink":
            scale = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 26]
            sfx.add(marimba(mtof(72 + scale[e["n"] % 12]), 0.5), t, 0.28, -0.6 + e["n"] * 0.1)
        elif nm == "whoosh": sfx.add(sfx_whoosh(e.get("dur", 0.4)), t, 0.35, pan)
        elif nm == "pop": sfx.add(sfx_pop(e.get("pitch", 1.0)), t, 0.5, pan)
        elif nm == "peek":
            sfx.add(sfx_boing(420, 0.25), t, 0.22, -0.7); sfx.add(sfx_boing(520, 0.25), t + 0.12, 0.22, 0.7)
        elif nm == "iris": sfx.add(sfx_whoosh(0.6, 300, 1800), t, 0.28, 0)
        elif nm == "sniff": sfx.add(sfx_sniff(e.get("n", 2), e.get("who", "milo")), t, 0.42, pan)
        elif nm == "skid": sfx.add(sfx_squeak(), t, 0.22, pan)
        elif nm == "turn": sfx.add(sfx_whoosh(0.18, 900, 3000), t, 0.16, pan)
        elif nm == "hop": sfx.add(sfx_boing(300, 0.3), t, 0.25, pan)
        elif nm == "perk": sfx.add(sfx_boing(700, 0.18), t, 0.15, pan)
        elif nm == "boop": sfx.add(sfx_pop(1.4), t, 0.4, pan)
        elif nm == "bubble":
            for k in range(3): sfx.add(sfx_pop(0.8 + k * 0.25), t + k * 0.09, 0.35, -0.2 + k * 0.1)
        elif nm == "harp": sfx.add(sfx_harp("C5", True, 12, 0.05), t, 0.22, 0)
        elif nm == "huff": sfx.add(sfx_huff(), t, 0.45, pan)
        elif nm == "stomp": sfx.add(sfx_stomp(), t, 0.5, pan)
        elif nm == "sparkle_big":
            for k in range(14): sfx.add(glock(mtof(84 + [0, 4, 7, 11, 12, 16, 19][k % 7] + 12 * (k // 7)), 1.0), t + k * 0.04, 0.10, rng.uniform(-0.6, 0.6))
        elif nm == "twinkles":
            tk = t
            while tk < t + e["dur"]:
                sfx.add(glock(mtof(rng.choice([88, 91, 93, 96, 98, 100])), 0.8), tk, 0.06, rng.uniform(-0.7, 0.7)); tk += rng.uniform(0.15, 0.35)
        elif nm == "sigh_swoon": sfx.add(sfx_slide(1300, 700, 0.9), t, 0.12, 0.2)
        elif nm == "ding": sfx.add(sfx_ding(), t, 0.35, 0.3)
        elif nm == "swish": sfx.add(sfx_whoosh(0.22, 1200, 4000), t, 0.16, pan)
        elif nm == "scratch": sfx.add(sfx_scratch(), t, 0.5, 0)
        elif nm == "glint": sfx.add(sfx_glint(), t, 0.3, pan)
        elif nm == "hit": sfx.add(sfx_hit(), t, 0.32, 0.2)
        elif nm == "rattle":
            tk = t
            while tk < t + e["dur"]:
                sfx.add(sfx_clink(int(tk * 1000)), tk, 0.5 * max(0.2, 1 - (tk - t) / e["dur"]), pan + rng.uniform(-0.2, 0.2)); tk += rng.uniform(0.04, 0.12)
        elif nm == "freeze_hit": sfx.add(sfx_freeze(), t, 0.35, 0)
        elif nm == "tick": sfx.add(sfx_tick(e.get("tock", 0)), t, 0.6 * e.get("vol", 1.0), -0.35)
        elif nm == "gulp": sfx.add(sfx_gulp(), t, 0.5, pan)
        elif nm == "eyes": sfx.add(sfx_dink(), t, 0.3, pan)
        elif nm == "rustle": sfx.add(sfx_rustle(0.9), t, 0.7, pan)
        elif nm == "crickets": sfx.add(sfx_crickets(e["dur"]), t, 0.16, 0.5)
        elif nm == "blink": sfx.add(sfx_dink(), t, 0.10, pan)
    # footsteps derived from the animation
    for (t, tip, x) in steps:
        p = max(-0.8, min(0.8, (x - 900) / 900))
        if not tip:
            sfx.add(sfx_step(1), t, 0.22, p)
        else:
            sfx.add(sfx_step(1), t, 0.16, p)

# ================================================================ music
def strum(chord, t, d=1.0, vol=0.35, spread=0.018, bright=0.55):
    for i, m in enumerate(chord):
        music.add(pluck(mtof(m), d, 1.0, bright=bright, decay=0.9965), t + i * spread, vol, -0.25 + 0.15 * i)

CH = {"C": [48, 55, 60, 64, 67], "Am": [45, 52, 57, 60, 64], "F": [41, 48, 53, 57, 60], "G": [43, 50, 55, 59, 62],
      "G7": [43, 50, 53, 59, 62], "Dm": [50, 57, 62, 65, 69], "E7": [40, 47, 52, 56, 62], "Cmaj7": [48, 55, 59, 64, 67]}

def title_music():
    b = 60 / 140
    for i, m in enumerate([60, 64, 67, 72]):
        music.add(marimba(mtof(m), 0.4), 0.05 + i * b / 4, 0.35, -0.3 + i * 0.2)
    t0 = 0.45
    prog = ["C", "C", "F", "G"]
    mel = ["G4", "C5", "E5", "G5", "A5", "G5", "E5", "C5", "F5", "A5", "C6", "A5", "G5", "F5", "E5", "D5"]
    for bar in range(2):
        for half in range(2):
            ch = prog[bar * 2 + half]; tb = t0 + (bar * 4 + half * 2) * b
            for beat in (0, 1.5):
                strum([m + 12 for m in CH[ch][1:]], tb + beat * b, 0.5, 0.18)
            music.add(bass(mtof(CH[ch][0] - 12), b * 0.9), tb, 0.55)
            music.add(bass(mtof(CH[ch][0] - 5), b * 0.9), tb + b, 0.45)
    for i, nm in enumerate(mel):
        tm = t0 + i * b / 2
        music.add(marimba(nf(nm), 0.45), tm, 0.42, 0.1)
        music.add(glock(nf(nm) * 2, 0.6), tm, 0.06, 0.2)
    tf = t0 + 8 * b
    strum([60, 64, 67, 72, 76], tf, 1.6, 0.3, 0.012, 0.8)
    music.add(bass(mtof(36), 1.2), tf, 0.7)
    for m in (72, 76, 79, 84): music.add(glock(mtof(m), 1.6), tf + 0.01, 0.10)
    cym = hp(noise(2.0), 5000) * np.exp(-tt(2.0) * 2.5)
    music.add(cym, tf, 0.10)
    # little fanfare for the subtitle banner
    for i, m in enumerate([79, 84, 88]): music.add(marimba(mtof(m), 0.4), 2.25 + i * 0.07, 0.25)

def cozy(t0, t1, melody=None, vol=1.0):
    b = 60 / 96; bar = 4 * b
    prog = ["C", "Am", "F", "G"]
    k = 0; tb = t0
    while tb < t1:
        ch = CH[prog[k % 4]]
        pattern = [1, 3, 4, 3, 2, 3, 4, 3]
        for j, idx in enumerate(pattern):
            tn = tb + j * b / 2
            if tn >= t1: break
            music.add(pluck(mtof(ch[idx] + 12), 0.9, 1.0, bright=0.45, decay=0.995), tn, 0.12 * vol, -0.3 + 0.08 * idx)
        for j, off in enumerate((0, 2)):
            tn = tb + off * b
            if tn < t1: music.add(bass(mtof(ch[0] - 12 + (7 if j else 0)), b * 1.8), tn, 0.30 * vol)
        tb += bar; k += 1
    if melody:
        for (tm, nm, d) in melody:
            if tm < t1: music.add(celesta(nf(nm), d + 0.8), tm, 0.16 * vol, 0.25)

def sneaky(t0, t1, vol=1.0):
    b = 60 / 112; bar = 4 * b
    prog = [("Am", [45, 48, 52, 48]), ("Dm", [50, 53, 57, 53]), ("E7", [40, 44, 47, 50]), ("Am", [45, 52, 48, 45])]
    k = 0; tb = t0
    while tb < t1:
        name, line = prog[k % 4]
        for j, m in enumerate(line):
            tn = tb + j * b
            if tn >= t1: break
            music.add(bass(mtof(m - 12), 0.25, stac=True), tn, 0.34 * vol)
            music.add(pluck(mtof(m + 12), 0.3, 1.0, bright=0.3, decay=0.99), tn + b / 2, 0.08 * vol, 0.3)
        for off in (1, 3):
            tn = tb + off * b
            if tn < t1:
                music.add(marimba(mtof(CH[name][2] + 12), 0.25), tn, 0.05 * vol, -0.3)
        tb += bar; k += 1

def dreamy(t0, t1):
    music.add(sfx_harp("C4", True, 14, 0.06), t0, 0.30, -0.1)
    music.add(pad([nf("C4"), nf("E4"), nf("G4"), nf("B4")], t1 - t0 + 0.6, 1.0, 0.8, 1.0), t0 + 0.2, 0.22, 0)
    music.add(pad([nf("C3"), nf("G3")], t1 - t0 + 0.6, 1.0, 1.0, 1.0, formant=False), t0 + 0.2, 0.12, 0)
    arp = [72, 76, 79, 83, 84, 83, 79, 76]
    tk = t0 + 0.6; i = 0
    while tk < t1:
        music.add(celesta(mtof(arp[i % 8]), 1.0), tk, 0.10, -0.4 + (i % 4) * 0.25); tk += 0.3; i += 1

def tension(t0, t1):
    d = t1 - t0; t = tt(d)
    s = (np.sin(2 * np.pi * 1760 * t) + 0.7 * np.sin(2 * np.pi * 1865 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t))
    s *= np.minimum(1, t / 0.8) * np.minimum(1, (d - t) / 0.3)
    music.add(s, t0, 0.018)

def tiptoe_music(steps):
    line = [64, 65, 64, 63, 64, 67, 66, 65, 64, 60, 59, 57]
    k = 0
    for (t, tip, x) in steps:
        if not tip: continue
        m = line[k % len(line)]
        music.add(pluck(mtof(m), 0.35, 1.0, bright=0.35, decay=0.985), t, 0.42, 0.25)
        if k % 2 == 0: music.add(bass(mtof(33 + (0 if k % 4 == 0 else 7)), 0.3, stac=True), t, 0.5)
        k += 1

def end_music(t0):
    b = 60 / 120
    mel = ["G4", "C5", "E5", "G5", "A5", "G5", "E5", "C5", "D5", "E5", "D5", "B4"]
    prog = ["C", "F", "G"]
    for i, ch in enumerate(prog):
        strum([m + 12 for m in CH[ch][1:]], t0 + i * 2 * b, 1.0, 0.14)
        music.add(bass(mtof(CH[ch][0] - 12), 2 * b), t0 + i * 2 * b, 0.4)
    for i, nm in enumerate(mel):
        music.add(marimba(nf(nm), 0.45), t0 + i * b / 2, 0.30, 0.1)
    tf = t0 + 6 * b
    strum([60, 64, 67, 72, 76], tf, 2.2, 0.25, 0.012, 0.8)
    music.add(bass(mtof(36), 2.0), tf, 0.6)
    for m in (72, 76, 79, 84): music.add(glock(mtof(m), 2.0), tf + 0.02, 0.09)

def ambience():
    # gentle room tone + birds outside the window during the calm part of the scene
    t0, t1 = T["kitchen"], L["l10"]
    d = t1 - t0
    room = lp(noise(d), 300) * 0.02
    music.add(room, t0, 1.0)
    tb = t0 + 0.8
    while tb < t1 - 1:
        for k in range(rng.integers(2, 4)):
            f0 = rng.uniform(3200, 4200)
            s = chirp(f0, f0 * rng.uniform(1.15, 1.4), 0.07) * np.sin(np.linspace(0, np.pi, int(0.07 * SR)))
            sfx.add(s, tb + k * 0.11, 0.025, -0.8)
        tb += rng.uniform(2.5, 5.0)

# ================================================================ build
def main():
    ev = events()
    steps = footsteps()
    place_voices()
    render_sfx(ev, steps)
    title_music()
    st = T["stare"]
    w4 = word_time("l05", 4)
    melody = []
    b = 60 / 96
    for (beat, nm, d) in [(0, "E5", 1.5), (1.5, "D5", 0.5), (2, "C5", 1), (3, "G4", 1), (4, "A4", 1), (5, "C5", 1), (6, "E5", 2)]:
        melody.append((T["kitchen"] + 0.3 + beat * b, nm, d * b))
    cozy(T["kitchen"] + 0.3, st + 0.1, melody)
    dreamy(st + 0.05, w4 - 0.35)
    sneaky(w4 - 0.35, T["scratch"])
    tension(T["freeze"] + 0.4, T["sneak"] + 0.2)
    tiptoe_music(steps)
    end_music(T["end_card"] + 0.1)
    ambience()
    # ---- duck music under dialogue
    vb = np.abs(voices.L) + np.abs(voices.R)
    win = int(0.12 * SR)
    env = fftconvolve(vb, np.ones(win) / win, mode="same")
    env = np.clip(env / 0.05, 0, 1)
    k = int(0.25 * SR)
    env = fftconvolve(env, np.hanning(k) / np.sum(np.hanning(k)), mode="same")
    duck = 1 - 0.45 * np.clip(env, 0, 1)
    mus = [music.L * duck, music.R * duck]
    # hard cut of the music at the record scratch (except the cue that follows)
    voc = add_reverb(voices.stereo(), IR_VOICE, 0.04)
    fx = add_reverb(sfx.stereo(), IR_ROOM, 0.12)
    mus = add_reverb(mus, IR_ROOM, 0.18)
    # title music sits a little lower so it doesn't overpower the dialogue that follows
    tg = np.ones(N); i0, i1 = int(4.2 * SR), int(5.2 * SR)
    tg[:i0] = 0.5; tg[i0:i1] = np.linspace(0.5, 1.0, i1 - i0)
    mus = [m * tg for m in mus]
    mix = [voc[c] * 1.5 + fx[c] * 1.0 + mus[c] * 0.8 for c in range(2)]
    # master: set dialogue section to about -20 dBFS RMS, then soft-limit the peaks
    a0, a1 = int(8 * SR), int(40 * SR)
    rms = math.sqrt(float(np.mean((mix[0][a0:a1] ** 2 + mix[1][a0:a1] ** 2) / 2)))
    g = 10 ** (-20 / 20) / rms
    def limit(x, th=0.72):
        ax = np.abs(x)
        return np.where(ax > th, np.sign(x) * (th + (1 - th) * np.tanh((ax - th) / (1 - th))), x)
    mix = [limit(m * g) * 0.9 for m in mix]
    print("master gain %.2f dB" % (20 * math.log10(g)))
    fo = int(0.8 * SR)
    for m in mix: m[-fo:] *= np.linspace(1, 0, fo)
    out = np.stack(mix, axis=1)
    os.makedirs(os.path.join(BUILD, "audio"), exist_ok=True)
    path = os.path.join(BUILD, "audio", "mix.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())
    print("wrote", path, "%.2fs" % DUR, "steps:", len(steps))

if __name__ == "__main__":
    main()
