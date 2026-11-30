"""Soundtrack for Part 2 - Operation Cookie."""
import partcfg
import math, os
import numpy as np
from common import SR, LINE_TIMES as L, line_end, word_time
from synth import *
from timeline import build, events

T = build()
DUR = T["end"] + 0.3

# ---------------------------------------------------------------- new foley
def sfx_duck_squeak(big=1):
    d = 0.32 if big else 0.18; t = tt(d)
    f = (1150 + 520 * np.sin(np.pi * t / d) ** 0.7) * (1 + 0.03 * np.sin(2 * np.pi * 28 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = sum(np.sin(h * ph) / h ** 0.8 for h in range(1, 9))
    s = bp(s, 900, 4200) + bp(noise(d), 2500, 6000) * 0.12
    e = np.sin(np.linspace(0, np.pi, len(t))) ** 0.5
    return fade(s * e / (np.max(np.abs(s)) + 1e-9))

def sfx_stamp():
    d = 0.35; t = tt(d)
    thump = np.sin(2 * np.pi * np.cumsum(140 * np.exp(-t * 20) + 55) / SR) * np.exp(-t * 16)
    slap = bp(noise(d), 700, 5000) * np.exp(-t * 45)
    return thump + slap * 0.7

def sfx_wood_hit(f=180):
    d = 0.4; t = tt(d)
    s = sum(np.sin(2 * np.pi * f * r * t) * np.exp(-t * dec) for r, dec in ((1, 18), (2.3, 30), (3.9, 45), (5.4, 60)))
    return s * 0.5 + bp(noise(d), 300, 3000) * np.exp(-t * 60) * 0.6

def sfx_bonk():
    a = sfx_wood_hit(170); b = sfx_boing(260, 0.45)
    out = np.zeros(max(len(a), len(b))); out[:len(a)] += a; out[:len(b)] += b * 0.6
    return out

def sfx_roll(d):
    n = int(d * SR); t = np.arange(n) / SR
    rumble = lp(noise(d), 180) * 1.8
    clack = np.zeros(n)
    k = 0.0
    while k < d - 0.05:
        i = int(k * SR); seg = sfx_tick(int(k * 10) % 2) * 0.25
        m = min(len(seg), n - i); clack[i:i + m] += seg[:m]; k += 0.085 + 0.02 * math.sin(k * 7)
    e = np.minimum(1, t / 0.15) * np.minimum(1, (d - t) / 0.05)
    return (rumble + clack + bp(noise(d), 1500, 4000) * 0.05) * e

def sfx_scrape(d):
    t = tt(d)
    f = 1700 + 300 * np.sin(2 * np.pi * 3 * t)
    sq = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.5 + 0.5 * np.sin(2 * np.pi * 37 * t))
    s = bp(noise(d), 1200, 5000) * 0.8 + sq * 0.12
    return s * np.sin(np.linspace(0, np.pi, len(t))) ** 0.6

def sfx_tink():
    t = tt(0.35)
    return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, k in ((2850, 14), (4100, 20), (6200, 28))) * 0.4

def sfx_plate_clink():
    t = tt(0.9)
    s = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, k in ((1760, 4.5), (2640, 6), (3990, 9), (5300, 13)))
    return s * 0.45 + bp(noise(0.9), 3000, 9000) * np.exp(-t * 40) * 0.3

def sfx_chomp():
    out = np.zeros(int(0.45 * SR))
    for k in range(3):
        d = 0.08; s = bp(noise(d), 600, 4500) * np.exp(-tt(d) * 30)
        i = int(k * 0.11 * SR); out[i:i + len(s)] += s * (1.0 - k * 0.25)
    return out

def sfx_thud():
    d = 0.35; t = tt(d)
    return np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 9) + 45) / SR) * np.exp(-t * 12) + lp(noise(d), 500) * np.exp(-t * 25) * 0.5

def sfx_cookie_clatter():
    out = np.zeros(int(0.7 * SR))
    for k in range(11):
        tc = rng.uniform(0, 0.5); s = sfx_wood_hit(rng.uniform(500, 900))[: int(0.12 * SR)] * rng.uniform(0.15, 0.35)
        i = int(tc * SR); out[i:i + len(s)] += s
    return out

def sfx_plastic_clatter():
    out = np.zeros(int(0.6 * SR))
    for k, tc in enumerate((0.0, 0.12, 0.2, 0.26)):
        s = sfx_clink_small(); i = int(tc * SR); out[i:i + len(s)] += s * (1 - k * 0.2)
    return out

def sfx_clink_small():
    t = tt(0.15)
    return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 60) for f in (2300, 3700, 5100)) * 0.3

def sfx_creak(d):
    t = tt(d)
    f0 = 95 + 40 * np.sin(2 * np.pi * 1.3 * t)
    pulses = np.zeros(len(t)); ph = 0.0; i = 0
    while i < len(t):
        pulses[i] = 1.0; i += int(SR / f0[i])
    s = bp(np.convolve(pulses, np.exp(-np.arange(200) / 30), mode="same"), 300, 2200)
    return s / (np.max(np.abs(s)) + 1e-9) * np.sin(np.linspace(0, np.pi, len(t))) ** 0.4

def sfx_crash():
    d = 1.6; out = np.zeros(int(d * SR))
    for k in range(9):
        tc = [0, 0.05, 0.12, 0.2, 0.31, 0.42, 0.55, 0.7, 0.86][k]
        s = sfx_wood_hit(rng.uniform(120, 420)) * (1.2 - k * 0.1)
        i = int(tc * SR); out[i:i + len(s)] += s[: len(out) - i]
    out += lp(noise(d), 900) * np.exp(-tt(d) * 6) * 0.5
    return out

def sfx_wheel_roll(d):
    n = int(d * SR); s = np.zeros(n); k = 0.0; step = 0.09
    while k < d - 0.05:
        seg = sfx_tick(1) * 0.2; i = int(k * SR); m = min(len(seg), n - i); s[i:i + m] += seg[:m] * (1 - k / d)
        k += step; step *= 1.06
    return s + lp(noise(d), 300) * np.linspace(1, 0, n) * 0.4

def sfx_sigh():
    d = 0.9; t = tt(d)
    s = bp(noise(d), 300, 1800) * np.sin(np.linspace(0, np.pi, len(t))) ** 0.8 * np.exp(-t * 1.2)
    return s * 0.8

def sfx_heartbeat(slow=1.0):
    d = 0.5 * slow; t = tt(d)
    def thump(f, g): return np.sin(2 * np.pi * f * t) * np.exp(-t * 18 / slow) * g
    s = thump(55, 1.0); s2 = np.zeros(len(t)); o = int(0.16 * slow * SR); s2[o:] = thump(50, 0.7)[: len(t) - o]
    return s + s2

def sfx_slow_whoosh():
    s = sfx_whoosh(1.6, 120, 700)
    return lp(s, 1200) * 2.0

# ---------------------------------------------------------------- music
def spy_groove(mx, t0, t1, tempo=118, vol=1.0, chase=False):
    b = 60 / tempo
    line = [40, 40, 43, 45, 46, 45, 43, 40]   # E E G A Bb A G E (pizzicato bass)
    k = 0; tb = t0
    while tb < t1:
        for j in range(8):
            tn = tb + j * b / 2
            if tn >= t1: break
            m = line[j] + (2 if (k % 4 == 3 and chase) else 0)
            mx.music.add(bass(mtof(m - 12 + 12), b * 0.45, stac=True), tn, 0.42 * vol)
            # brushed hats (swung)
            sw = tn + (0.06 if j % 2 else 0.0)
            hat = hp(noise(0.05), 6000) * env_ad(int(0.05 * SR), 0.001, 0.03)
            mx.music.add(hat, sw, (0.06 if j % 2 else 0.035) * vol, 0.3)
        for beat in (1, 3):
            sn = bp(noise(0.18), 1500, 7000) * env_ad(int(0.18 * SR), 0.002, 0.08)
            if tb + beat * b < t1: mx.music.add(sn, tb + beat * b, 0.07 * vol, -0.2)
        if k % 2 == 1 and tb + 3.5 * b < t1:
            for m in (64, 67, 71, 74, 78):   # Em9 vibraphone stab
                mx.music.add(marimba(mtof(m), 0.6) * (1 + 0.3 * np.sin(2 * np.pi * 6 * tt(0.6))), tb + 3.5 * b, 0.05 * vol, 0.2)
        if chase:
            for j in range(4):
                tn = tb + j * b
                if tn < t1: mx.music.add(saw_stab([mtof(52 + (j % 2) * 3), mtof(59 + (j % 2) * 3)], 0.25, 1.0), tn, 0.05 * vol, 0.1)
        tb += 4 * b; k += 1

def tension_teeter(mx, t0, t1):
    tension(mx, t0, t1, vol=0.03)
    tb = t0
    while tb < t1:
        mx.sfx.add(sfx_heartbeat(1.0), tb, 0.5, 0); tb += 0.55

def slowmo_music(mx, t0, t1):
    d = t1 - t0
    mx.music.add(pad([nf("E3"), nf("G3"), nf("B3"), nf("E4")], d + 0.3, 1.0, 1.2, 0.25), t0, 0.32, 0)
    mx.music.add(pad([nf("E2"), nf("B2")], d + 0.3, 1.0, 1.5, 0.25, formant=False), t0, 0.25, 0)
    tb = t0 + 0.3
    while tb < t1 - 0.3:
        mx.sfx.add(sfx_heartbeat(2.4), tb, 0.6, 0); tb += 1.25

def sad_cue(mx, t0):
    mel = [("E5", 0.6), ("D5", 0.6), ("C5", 0.6), ("B4", 1.2), ("A4", 0.6), ("C5", 0.6), ("B4", 0.6), ("A4", 1.6)]
    tm = t0
    for nm, d in mel:
        f = nf(nm); t = tt(d + 0.3)
        vib = 1 + 0.006 * np.sin(2 * np.pi * 5 * t)
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        s = (np.sin(ph) + 0.35 * np.sin(3 * ph) + 0.15 * np.sin(5 * ph)) * np.minimum(1, t / 0.06) * np.minimum(1, (d + 0.3 - t) / 0.25)
        mx.music.add(lp(s, 3000), tm, 0.09, 0.15); tm += d
    mx.music.add(pad([nf("A3"), nf("C4"), nf("E4")], tm - t0 + 0.5, 1.0, 1.0, 1.0, formant=False), t0, 0.06, 0)


def main():
    mx = Mixer(DUR)
    mx.place_voices(L)
    for e in events():
        nm, t = e["name"], e["t"]; pan = e.get("pan", 0.0)
        if nm == "plink":
            scale = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 26]
            mx.sfx.add(marimba(mtof(72 + scale[e["n"] % 12]), 0.5), t, 0.28, -0.6 + e["n"] * 0.1)
        elif nm == "whoosh": mx.sfx.add(sfx_whoosh(e.get("dur", 0.4)), t, 0.35, pan)
        elif nm == "pop": mx.sfx.add(sfx_pop(e.get("pitch", 1.0)), t, 0.5, pan)
        elif nm == "peek": mx.sfx.add(sfx_boing(420, 0.25), t, 0.22, -0.7); mx.sfx.add(sfx_boing(520, 0.25), t + 0.12, 0.22, 0.7)
        elif nm == "iris": mx.sfx.add(sfx_whoosh(0.6, 300, 1800), t, 0.28, 0)
        elif nm == "skid": mx.sfx.add(sfx_squeak(), t, 0.18, pan)
        elif nm == "stamp": mx.sfx.add(sfx_stamp(), t, 0.7, 0)
        elif nm == "turn": mx.sfx.add(sfx_whoosh(0.18, 900, 3000), t, 0.16, pan)
        elif nm == "dink": mx.sfx.add(sfx_dink(), t, 0.25, pan)
        elif nm == "shh": mx.sfx.add(hp(noise(0.5), 2500) * np.sin(np.linspace(0, np.pi, int(0.5 * SR))) * 0.5, t, 0.25, pan)
        elif nm == "glint": mx.sfx.add(sfx_glint(), t, 0.25, pan)
        elif nm == "step": mx.sfx.add(sfx_step(1), t, 0.2, pan)
        elif nm == "squeak": mx.sfx.add(sfx_duck_squeak(e.get("big", 1)), t, 0.55 if e.get("big", 1) else 0.3, pan)
        elif nm == "eyes": mx.sfx.add(sfx_dink(), t, 0.25, pan)
        elif nm == "sigh": mx.sfx.add(sfx_sigh(), t, 0.4, pan)
        elif nm == "hop": mx.sfx.add(sfx_boing(330, 0.3), t, 0.25, pan)
        elif nm == "cushion": mx.sfx.add(sfx_thud(), t, 0.25, pan)
        elif nm == "idea": mx.sfx.add(glock(mtof(88), 0.6) + glock(mtof(95), 0.6), t, 0.15, pan)
        elif nm == "roll": mx.sfx.add(sfx_roll(e["dur"]), t, 0.5, 0)
        elif nm == "bonk": mx.sfx.add(sfx_bonk(), t, 0.6, 0)
        elif nm == "rattle":
            tk = t
            while tk < t + e["dur"]:
                mx.sfx.add(sfx_clink(int(tk * 1000)), tk, 0.35, pan + rng.uniform(-0.2, 0.2)); tk += rng.uniform(0.04, 0.1)
        elif nm == "scrape": mx.sfx.add(sfx_scrape(e["dur"]), t, 0.35, 0.2)
        elif nm == "tink": mx.sfx.add(sfx_tink(), t, 0.45, pan)
        elif nm == "slide_whistle": mx.sfx.add(sfx_slide(1500, 500, 0.6), t, 0.12, 0.2)
        elif nm == "slow_whoosh": mx.sfx.add(sfx_slow_whoosh(), t, 0.5, 0)
        elif nm == "glass_whoosh": mx.sfx.add(lp(sfx_whoosh(1.2, 300, 1500), 1500) * 1.5, t, 0.3, -0.4)
        elif nm == "clink": mx.sfx.add(sfx_plate_clink(), t, 0.5, pan)
        elif nm == "chomp": mx.sfx.add(sfx_chomp(), t, 0.6, pan)
        elif nm == "thud": mx.sfx.add(sfx_thud(), t, 0.55, pan)
        elif nm == "clatter": mx.sfx.add(sfx_cookie_clatter(), t, 0.6, pan)
        elif nm == "glasses_clatter": mx.sfx.add(sfx_plastic_clatter(), t, 0.5, pan)
        elif nm == "blink": mx.sfx.add(sfx_dink(), t, 0.12, pan)
        elif nm == "gulp": mx.sfx.add(sfx_gulp(), t, 0.55, pan)
        elif nm == "creak": mx.sfx.add(sfx_creak(e["dur"]), t, 0.4, -0.2)
        elif nm == "crash": mx.sfx.add(sfx_crash(), t, 0.6, -0.2)
        elif nm == "wheel_roll": mx.sfx.add(sfx_wheel_roll(e["dur"]), t, 0.35, -0.6)
        elif nm == "boop": mx.sfx.add(sfx_pop(1.4), t, 0.4, pan)
    # footsteps for walks/runs (from the animation)
    import scene
    for who, anim, k in (("milo", scene.MILO_A, 0.052), ("phoebe", scene.PHOEBE_A, 0.052)):
        prev = None
        for i in range(int(T["kitchen"] * 120), int(T["tip"] * 120)):
            t = i / 120
            if anim.get("walk_amt", t) < 0.3 or anim.get("tiptoe", t) > 0.5: prev = None; continue
            ph = anim.get("x", t) * k
            cur = math.floor((ph - math.pi / 2) / math.pi)
            if prev is not None and cur != prev:
                mx.sfx.add(sfx_step(1), t, 0.16, -0.3 if who == "phoebe" else 0.0)
            prev = cur
    # music
    title_music(mx)
    spy_groove(mx, T["slide_in"] - 0.25, T["squeak"], vol=0.9)
    spy_groove(mx, T["sigh"] + 0.6, T["push"] + 0.2, vol=0.6)
    spy_groove(mx, T["roll"], T["bump"], tempo=150, vol=1.0, chase=True)
    tension_teeter(mx, T["slide"] + 0.2, T["tip"])
    slowmo_music(mx, T["slow0"], T["slow1"] + 0.1)
    sad_cue(mx, T["realize"] + 0.2)
    end_music(mx, T["end_card"] + 0.1)
    ambience(mx, T["kitchen"], T["end_card"], birds=True)
    mx.master(os.path.join(partcfg.BUILD, "audio", "mix.wav"), dialogue=(8.0, 47.0), title_end=T["title_end"],
              extra_voice_wet=(L["p07"], line_end("p08") + 0.2, 0.45))


if __name__ == "__main__":
    main()
