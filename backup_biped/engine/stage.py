"""Shared stage utilities for every part: acting helpers, character state, camera, cached layers, effects, cards."""
import math, random
import numpy as np
import skia
from common import (W, H, FPS, Anim, clamp, lerp, smooth, ease_in_out, ease_out, ease_in, ease_out_back,
                    ease_out_elastic, window, mouth_at, noise1)
from gfx import *
import kitchen as K
import characters as CH

WORLD = (-300, -80, W + 300, H + 80)
PLATE_SHADOW = True   # part 2+ draw the plate (and its shadow) dynamically
SS = 2.0          # supersampling of the cached static background

# =================================================================== acting helpers
def expr(a, t, dur, name, ease="io"):
    a.to(t, dur, ease, **CH.FACES[name])

def arms(a, t, dur, name, ease="io"):
    a.to(t, dur, ease, **CH.ARMS[name])

def pulse(a, t, up, hold, down, ease_up="o", ease_down="io", **props):
    """Go to props, hold, then return to the given 'rest' values (props given as (peak, rest))."""
    a.to(t, up, ease_up, **{k: v[0] for k, v in props.items()})
    a.to(t + up + hold, down, ease_down, **{k: v[1] for k, v in props.items()})


def blink_amount(t, seed):
    rnd = random.Random(seed)
    bt = 1.0 + rnd.uniform(0, 2)
    while bt < t + 1:
        if bt <= t < bt + 0.16:
            u = (t - bt) / 0.16
            return math.sin(u * math.pi)
        bt += rnd.uniform(2.4, 4.6)
    return 0.0



def char_state(who, anim, t, lines, still=(), tw=None, persp=False):
    """Resolve a character's pose at time t: keyframed props + lip sync, blinks, breathing, walk cycles...
    tw: optional time-warp (slow motion) applied to procedural motion. persp: scale with floor depth."""
    s = dict(CH.DEFAULTS); s.update(anim.state(t))
    still_t = None
    for (t0, t1) in still:
        if t0 <= t < t1: still_t = t0
    wt = tw(t) if tw else t
    s["_t"] = wt if still_t is None else (tw(still_t) if tw else still_t)
    lt = s["_t"]
    op, wd = mouth_at(lines, t)
    s["talk"] = op * 0.95 * s.get("talk_scale", 1.0); s["talk_w"] = wd
    if op > 0:
        s["head_dy"] -= op * 4
        s["head_tilt"] += noise1(t * 2.2, 3 if who == "milo" else 7) * 3
    if still_t is None:
        s["squash"] *= 1 + 0.012 * math.sin(lt * 2.3 + (0 if who == "milo" else 1.7))
        if s["happy_eyes"] < 0.5 and s["closed_eyes"] < 0.5 and s["lid"] < 0.9:
            b = blink_amount(lt, 11 if who == "milo" else 29)
            s["eye_open"] = min(s["eye_open"], 1 - b)
    if s["walk_amt"] > 0.01:
        k = 0.052 if s["tiptoe"] < 0.5 else 0.03
        s["walk"] = s["x"] * k
        amp = 7 if s["tiptoe"] < 0.5 else 12
        s["bob"] += abs(math.sin(s["walk"])) * amp * s["walk_amt"]
        s["head_tilt"] += math.sin(s["walk"] * 2) * 2 * s["walk_amt"]
    if s["scramble"] > 0.01:
        s["walk"] = lt * 26; s["walk_amt"] = max(s["walk_amt"], s["scramble"])
    if s.get("lick", 0) > 0.01:
        s["af_e"] += math.sin(lt * 10) * 14 * s["lick"]
        s["head_tilt"] += math.sin(lt * 10 + 0.8) * 3 * s["lick"]
    if s.get("wave", 0) > 0.01:
        s["af_e"] += math.sin(lt * 15) * 22 * s["wave"]
    if s.get("laughing", 0) > 0.01:
        s["head_dy"] += math.sin(lt * 32) * 3 * s["laughing"]
        s["bob"] += abs(math.sin(lt * 16)) * 4 * s["laughing"]
    if s.get("dart", 0) > 0.01:
        d = clamp(math.sin(lt * 3.3) * 4, -1, 1) * 0.9
        s["look_x"] = lerp(s["look_x"], d, s["dart"])
    if s["flail"] > 0.01:
        f = s["flail"]
        s["af_a"] = lerp(s["af_a"], 150 + math.sin(lt * 13) * 60, f); s["af_e"] = lerp(s["af_e"], 30, f)
        s["ab_a"] = lerp(s["ab_a"], -150 + math.sin(lt * 13 + 2.2) * 60, f); s["ab_e"] = lerp(s["ab_e"], -30, f)
        s["cross"] = 0.0; s["arm_over"] = 0.0
    if s.get("runarms", 0) > 0.01:
        r = s["runarms"]; ph = s["walk"]
        s["af_a"] = lerp(s["af_a"], 20 + math.sin(ph) * 55, r); s["af_e"] = lerp(s["af_e"], 70, r)
        s["ab_a"] = lerp(s["ab_a"], 20 - math.sin(ph) * 55, r); s["ab_e"] = lerp(s["ab_e"], 70, r)
    if persp:
        s["scale"] *= K.persp(s["y"])
    return s


def head_world(s, who):
    """World position of the head centre (approx.), used for bubbles, iris etc."""
    sc = s["scale"]
    by = -230 if who == "milo" else -222
    hy = by + s["crouch"] * (42 if who == "milo" else 40) + s["head_dy"]
    return s["x"] + s["face"] * sc * s["head_dx"], s["y"] - s["bob"] + sc * hy


def nose_world(s, who):
    hx, hy = head_world(s, who)
    sc = s["scale"]
    tx = s["turn"] * (18 if who == "milo" else 17) * 1.45
    ang = math.radians(s["head_tilt"] - s["nose_up"] * 14) * s["face"]
    nx, ny = s["face"] * tx * sc, 14 * sc
    return hx + nx * math.cos(ang) - ny * math.sin(ang), hy + nx * math.sin(ang) + ny * math.cos(ang)



def mouth_world(s, who):
    hx, hy = head_world(s, who)
    sc = s["scale"]
    tx = s["turn"] * (18 if who == "milo" else 17) * 1.45
    ang = math.radians(s["head_tilt"] - s["nose_up"] * 14) * s["face"]
    nx, ny = s["face"] * (tx + 8) * sc, 42 * sc
    return hx + nx * math.cos(ang) - ny * math.sin(ang), hy + nx * math.sin(ang) + ny * math.cos(ang)


def paw_world(s, who, front=True):
    """World position of a paw (matches characters.begin_char + draw_arm)."""
    if who == "milo":
        sx, sy = (38, -134) if front else (-36, -134)
        body_dy = s["crouch"] * 42
    else:
        sx, sy = (35, -132) if front else (-34, -132)
        body_dy = s["crouch"] * 40
    a, e = (s["af_a"], s["af_e"]) if front else (s["ab_a"], s["ab_e"])
    _, _, p, _ = CH.arm_points(sx, sy + body_dy, a, e)
    lx, ly = p
    ang = math.radians(s["lean"])
    rx, ry = lx * math.cos(ang) - ly * math.sin(ang), lx * math.sin(ang) + ly * math.cos(ang)
    sq = s["squash"]
    return s["x"] + rx * s["scale"] * s["face"] / math.sqrt(sq), s["y"] - s["bob"] + ry * s["scale"] * sq


# =================================================================== camera
def camera(cam_anim, t):
    cx, cy, z, sh = cam_anim.get("cx", t), cam_anim.get("cy", t), cam_anim.get("z", t), cam_anim.get("shake", t)
    hw, hh = W / 2 / z, H / 2 / z
    cx = clamp(cx, WORLD[0] + hw + 2, WORLD[2] - hw - 2)
    cy = clamp(cy, WORLD[1] + hh + 2, WORLD[3] - hh - 2)
    sx = noise1(t * 38, 1) * 16 * sh; sy = noise1(t * 41, 2) * 12 * sh
    return cx, cy, z, sx, sy


def apply_camera(c, cam):
    cx, cy, z, sx, sy = cam
    c.translate(W / 2 + sx, H / 2 + sy); c.scale(z, z); c.translate(-cx, -cy)


def world_to_screen(cam, x, y):
    cx, cy, z, sx, sy = cam
    return (x - cx) * z + W / 2 + sx, (y - cy) * z + H / 2 + sy


class Cache:
    static = None
    vignette = None
    bg_key = None
    bg_img = None
    cookie = {}

def static_image():
    if Cache.static is None:
        wx0, wy0, wx1, wy1 = WORLD
        surf = skia.Surface(int((wx1 - wx0) * SS), int((wy1 - wy0) * SS))
        c = surf.getCanvas()
        c.scale(SS, SS); c.translate(-wx0, -wy0)
        back = K.build_static_picture(plate_shadow=PLATE_SHADOW)
        c.drawPicture(back)
        Cache.static = surf.makeImageSnapshot()
    return Cache.static

def vignette_image():
    if Cache.vignette is None:
        surf = skia.Surface(W, H); c = surf.getCanvas(); c.clear(skia.ColorTRANSPARENT)
        sh = rad_grad(W / 2, H / 2, W * 0.62, [C("#000000", 0), C("#000000", 0), C("#2a1206", 0.38)], [0, 0.62, 1])
        c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=sh))
        Cache.vignette = surf.makeImageSnapshot()
    return Cache.vignette

LIN = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kNone)

def draw_static_bg(c, cam):
    key = tuple(round(v, 4) for v in cam)
    if Cache.bg_key != key:
        surf = skia.Surface(W, H); bc = surf.getCanvas()
        bc.save(); apply_camera(bc, cam)
        wx0, wy0, wx1, wy1 = WORLD
        bc.drawImageRect(static_image(), skia.Rect(wx0, wy0, wx1, wy1), LIN)
        bc.restore()
        Cache.bg_img = surf.makeImageSnapshot(); Cache.bg_key = key
    c.drawImage(Cache.bg_img, 0, 0)



# =================================================================== effects
def aroma_ribbon(c, t, x1, y1, amt):
    if amt <= 0.01: return
    x0, y0 = K.TABLE_X, K.PLATE_Y - 120
    N = 26
    pts = []
    for i in range(N + 1):
        u = i / N
        bx = lerp(x0, x1, u); by = lerp(y0, y1, u) - math.sin(u * math.pi) * 70
        dx, dy = x1 - x0, y1 - y0; ln = math.hypot(dx, dy) + 1e-6
        nx, ny = -dy / ln, dx / ln
        off = math.sin(u * 11 - t * 5.5) * 16 * (0.35 + u * 0.65)
        pts.append((bx + nx * off, by + ny * off))
    # reveal from the plate outward
    vis = int(N * clamp(amt * 1.6)) + 1
    for i in range(min(vis, N)):
        u = i / N
        a = amt * 0.6 * smooth(u / 0.15) * (0.45 + 0.55 * smooth((1 - u) / 0.2))
        p = skia.Path(); p.moveTo(*pts[i]); p.lineTo(*pts[i + 1])
        c.drawPath(p, stroke("#fff6dc", 26 - u * 8, a * 0.55))
        c.drawPath(p, stroke("#ffe2a6", 9 - u * 3, a))
    for k in range(4):
        u = (t * 0.35 + k / 4) % 1.0
        i = min(N, int(u * N))
        if i < vis:
            px, py = pts[i]
            sparkle(c, px, py, 9 * amt, a=amt * math.sin(u * math.pi), rot=t)


def dust_motes(c, t):
    rnd = random.Random(5)
    for i in range(34):
        bx = rnd.uniform(160, 900); by = rnd.uniform(160, 760)
        # keep them roughly inside the diagonal sunbeam
        x = bx + math.sin(t * 0.3 + i) * 18 + t * 4 % 40
        y = by + math.cos(t * 0.25 + i * 1.7) * 14
        if not (x - 120 < (y - 120) * 1.05 + 280 and x - 120 > (y - 120) * 0.75 - 40): continue
        a = 0.35 + 0.35 * math.sin(t * 1.7 + i * 2.3)
        c.drawCircle(x, y, 2.2 + (i % 3) * 0.8, fill("#fffbe6", a))


def heaven(c, t, amt):
    if amt <= 0.01: return
    x, y = K.TABLE_X, K.PLATE_Y - 60
    for i in range(9):
        a0 = math.radians(-90 + (i - 4) * 13 + math.sin(t * 0.8 + i) * 2)
        p = poly([(x, y), (x + math.cos(a0 - 0.05) * 700, y + math.sin(a0 - 0.05) * 700), (x + math.cos(a0 + 0.05) * 700, y + math.sin(a0 + 0.05) * 700)])
        c.drawPath(p, skia.Paint(AntiAlias=True, Shader=rad_grad(x, y, 600, [C("#fff6c2", 0.4 * amt), C("#fff6c2", 0)])))
    c.drawCircle(x, y - 10, 260, skia.Paint(AntiAlias=True, Shader=rad_grad(x, y - 10, 260, [C("#fff3b0", 0.55 * amt), C("#fff3b0", 0)])))


def onomatopoeia(c, t, word, x, y, t0, dur=0.75, size=40, col="#ffffff", rot=-10):
    if not (t0 <= t < t0 + dur): return
    u = (t - t0) / dur
    a = smooth(u / 0.15) * (1 - smooth((u - 0.6) / 0.4))
    sc = ease_out_back(min(1, u / 0.25), 3.0)
    c.save(); c.translate(x, y - u * 30); c.rotate(rot + math.sin(u * 6) * 4); c.scale(sc, sc)
    draw_text(c, word, 0, 0, font("title", size), fc=col, oc="#5a2a1a", ow=7, a=a)
    c.restore()


def iris_overlay(c, t, cx, cy, r, ring=True):
    p = skia.Path(); p.setFillType(skia.PathFillType.kEvenOdd)
    p.addRect(skia.Rect(-50, -50, W + 50, H + 50)); p.addCircle(cx, cy, max(r, 0.01))
    c.drawPath(p, fill("#120a06"))
    if ring and r > 1:
        c.drawCircle(cx, cy, r, stroke("#f2c26b", 6))



def speed_lines(c, t, t0, dur=0.32, seed_rate=60):
    if not (t0 <= t < t0 + dur): return
    u = (t - t0) / dur
    a = math.sin(u * math.pi)
    rnd = random.Random(int(t * seed_rate))
    for i in range(26):
        y = rnd.uniform(0, H); x = rnd.uniform(-200, W); ln = rnd.uniform(200, 700)
        c.drawLine(x, y, x + ln, y, stroke("#ffffff", rnd.uniform(3, 9), 0.55 * a))


def letterbox(c, amt, h=95):
    if amt <= 0.001: return
    hh = h * amt
    c.drawRect(skia.Rect(0, 0, W, hh), fill("#000000")); c.drawRect(skia.Rect(0, H - hh, W, H), fill("#000000"))


def shaky_text(c, t, t0, t1, lines, fc="#ffd84d", oc="#3b1f2b", cx=W / 2, jitter=5.0, echoes=True, rot=0.0):
    """Big cartoon text that pops in, shakes and fades. lines = [(text, y, size)]"""
    if not (t0 - 0.02 <= t < t1): return
    u = t - t0
    a = smooth(u / 0.06) * (1 - smooth((t - (t1 - 0.3)) / 0.3))
    sc = ease_out_back(clamp(u / 0.22), 2.2)
    c.save(); c.translate(cx, H / 2); c.rotate(rot); c.translate(-cx, -H / 2)
    for echo in ((2, 1, 0) if echoes else (0,)):
        es = sc * (1 + echo * 0.09 * clamp(u / 0.4)); ea = a * (0.22 if echo == 2 else 0.4 if echo == 1 else 1.0)
        for li, (txt, y, size) in enumerate(lines):
            f = font("title", max(1, size * es))
            total = f.measureText(txt); x = cx - total / 2
            for i, ch in enumerate(txt):
                cw = f.measureText(ch)
                jx = noise1(t * 40 + i * 3.1, li) * jitter; jy = noise1(t * 37 + i * 2.7, li + 5) * jitter * 1.2
                yy = H / 2 + (y - H / 2) * es + jy
                if echo == 0:
                    c.drawString(ch, x + jx + 6, yy + 8, f, fill(oc, ea * 0.5))
                    c.drawString(ch, x + jx, yy, f, stroke(oc, max(4, size * 0.1), ea))
                    c.drawString(ch, x + jx, yy, f, fill(fc, ea))
                else:
                    c.drawString(ch, x + jx, yy, f, stroke(fc, 6, ea))
                x += cw
    c.restore()


class TimeWarp:
    """Slow-motion: maps real time to action time. segments = [(t0, t1, speed, ramp)]"""
    def __init__(self, segments, t_end=200.0, dt=0.001):
        n = int(t_end / dt) + 2
        ts = np.arange(n) * dt
        sp = np.ones(n)
        for (a, b, v, r) in segments:
            w = np.clip(np.minimum((ts - a) / r, (b - ts) / r), 0, 1)
            w = w * w * (3 - 2 * w)
            sp = sp * (1 - w) + v * w * 1.0 + sp * 0 * w
        self.ts = ts; self.tau = np.concatenate(([0.0], np.cumsum(sp[:-1]) * dt)); self.speed = sp
    def __call__(self, t):
        return float(np.interp(t, self.ts, self.tau))
    def rate(self, t):
        return float(np.interp(t, self.ts, self.speed))


# =================================================================== title & end cards
def cached_full(key, painter):
    img = Cache.cookie.get(key)
    if img is None:
        surf = skia.Surface(W, H); cc = surf.getCanvas(); cc.clear(skia.ColorTRANSPARENT)
        painter(cc)
        img = surf.makeImageSnapshot(); Cache.cookie[key] = img
    return img

def _title_bg(c):
    c.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=rad_grad(W / 2, H / 2 - 60, 1150, ["#ffd28a", "#f59a4a", "#c8582a"], [0, 0.55, 1])))
    c.save(); c.translate(W / 2, H / 2 - 40)
    for i in range(16):
        a0 = i / 16 * math.tau
        p = poly([(0, 0), (math.cos(a0) * 1400, math.sin(a0) * 1400), (math.cos(a0 + math.tau / 32) * 1400, math.sin(a0 + math.tau / 32) * 1400)])
        c.drawPath(p, fill("#fff1c9", 0.13))
    c.restore()

def title_card(c, t, subtitle="PART 1:  THE TEMPTATION", milo_extra=None, pip_extra=None):
    c.save()
    c.drawImage(cached_full("title_bg", _title_bg), 0, 0)
    # falling crumbs
    rnd = random.Random(9)
    for i in range(40):
        x = rnd.uniform(0, W); sp = rnd.uniform(60, 160); ph = rnd.uniform(0, H + 200)
        y = (ph + t * sp) % (H + 200) - 100
        r = rnd.uniform(5, 14)
        c.save(); c.translate(x + math.sin(t * 2 + i) * 20, y); c.rotate(t * 90 + i * 40)
        c.drawPath(blob([(-r, 0), (0, -r * 0.8), (r, -r * 0.2), (r * 0.5, r * 0.9), (-r * 0.6, r * 0.7)]), fill("#c98a48" if i % 3 else "#4a2716", 0.85))
        c.restore()
    # big cookie
    cs = ease_out_back(clamp((t - 0.05) / 0.5), 1.8)
    if cs > 0:
        c.save(); c.translate(W / 2, H / 2 - 40); c.scale(cs, cs); c.rotate(t * 6)
        c.drawCircle(10, 18, 300, fill("#5a2a10", 0.25))
        K.cookie(c, 0, 0, 300, seed=4, outline=10)
        c.restore()
    # "THE GREAT"
    u = clamp((t - 0.25) / 0.4)
    if u > 0:
        y = lerp(-100, 300, ease_out_back(u, 1.6))
        draw_text(c, "THE GREAT", W / 2, y, font("title", 100), fc="#fff4dc", oc="#5a2a1a", ow=16, shadow=(6, 10, "#5a2a1a", 0.6))
    # "COOKIE CAPER" letter by letter
    word = "COOKIE CAPER"; f = font("title", 205)
    total = f.measureText(word); x = W / 2 - total / 2
    for i, ch in enumerate(word):
        cw = f.measureText(ch)
        u = clamp((t - (0.55 + i * 0.075)) / 0.42)
        if u > 0 and ch != " ":
            y = lerp(-250, 590, ease_out_back(u, 2.0)) + math.sin(t * 3 + i * 0.6) * 6 * smooth(u)
            c.save(); c.translate(x + cw / 2, y); c.rotate((1 - u) * (20 if i % 2 else -20) + math.sin(t * 2.5 + i) * 2)
            col = "#ffcf5a" if i < 6 else "#ff8a5b"
            c.drawString(ch, -cw / 2 + 8, 12, f, fill("#5a2a1a", 0.6))
            c.drawString(ch, -cw / 2, 0, f, stroke("#5a2a1a", 22))
            c.drawString(ch, -cw / 2, 0, f, fill(col))
            c.drawString(ch, -cw / 2, 0, f, stroke("#fff6d8", 4, 0.6))
            c.restore()
        x += cw
    # ribbon banner
    u = clamp((t - 2.2) / 0.35)
    if u > 0:
        sc = ease_out_back(u, 2.4)
        c.save(); c.translate(W / 2, 760); c.scale(sc, sc)
        for side in (-1, 1):
            tail = poly([(side * 330, -30), (side * 420, -30), (side * 390, 8), (side * 420, 46), (side * 330, 46)])
            c.drawPath(tail, fill("#b23a3a")); c.drawPath(tail, stroke("#5a1a1a", 6))
        band = blob([(-360, -48), (0, -62), (360, -48), (360, 40), (0, 26), (-360, 40)], tension=0.4)
        c.drawPath(band, fill("#e2574c")); c.drawPath(band, stroke("#5a1a1a", 7))
        draw_text(c, subtitle, 0, 14, font("title", 58), fc="#fff4dc", oc="#5a1a1a", ow=8)
        c.restore()
    # Milo and Pip peek in from the bottom corners
    pk = clamp((t - 2.85) / 0.45)
    if pk > 0:
        e = ease_out_back(pk, 2.0)
        ms = dict(CH.DEFAULTS); ms.update(CH.FACES["excited"]); ms.update(CH.ARMS["hands_up"])
        ms.update(x=250, y=H + 290 - e * 150, scale=1.15, face=1, turn=0.5, look_x=0.6, look_y=-0.6, _t=t, tail_amp=0.6, tail_speed=16)
        if milo_extra: ms.update(milo_extra)
        CH.draw_milo(c, ms)
        ps = dict(CH.DEFAULTS); ps.update(CH.FACES["smug"]); ps.update(CH.ARMS["rest"])
        ps.update(x=W - 250, y=H + 285 - e * 150, scale=1.15, face=-1, turn=0.5, look_x=0.6, look_y=-0.6, _t=t)
        if blink_amount(t, 3) > 0: ps["eye_open"] = 1 - blink_amount(t, 3)
        if pip_extra: ps.update(pip_extra)
        CH.draw_pip(c, ps)
    c.restore()


def end_card(c, t, t0, t_end, next_text):
    u = t - t0
    c.drawImage(cached_full("end_bg", lambda cc: cc.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=rad_grad(W / 2, H / 2, 1100, ["#5a3420", "#2a160c"])))), 0, 0)
    rnd = random.Random(2)
    for i in range(30):
        x = rnd.uniform(0, W); y = rnd.uniform(0, H)
        c.drawCircle(x, y, rnd.uniform(1.5, 3.5), fill("#ffd28a", 0.25 + 0.25 * math.sin(t * 2 + i)))
    cs = ease_out_back(clamp(u / 0.5), 1.8)
    if cs > 0:
        c.save(); c.translate(W / 2, 360); c.scale(cs, cs); c.rotate(math.sin(u * 1.5) * 6)
        bite = skia.Path()
        for (bx, by, r) in ((128, -70, 46), (150, -10, 40), (100, -120, 34)): bite.addCircle(bx, by, r)
        c.save(); c.clipPath(bite, skia.ClipOp.kDifference, True)
        K.cookie(c, 0, 0, 160, seed=4, outline=7)
        c.restore()
        c.restore()
    a = smooth((u - 0.35) / 0.4)
    txt = "TO BE CONTINUED..."
    f = font("title", 110); total = f.measureText(txt); x = W / 2 - total / 2
    for i, ch in enumerate(txt):
        cw = f.measureText(ch)
        y = 690 + math.sin(u * 4 - i * 0.5) * 8
        c.drawString(ch, x, y, f, stroke("#2a160c", 16, a)); c.drawString(ch, x, y, f, fill("#fff1d0", a))
        x += cw
    b = smooth((u - 1.1) / 0.4)
    draw_text(c, next_text, W / 2, 800, font("title", 54), fc="#ffb35c", oc="#2a160c", ow=10, a=b)
    fade = smooth((u - (t_end - t0 - 0.9)) / 0.9)
    if fade > 0: c.drawRect(skia.Rect(0, 0, W, H), fill("#000000", fade))


