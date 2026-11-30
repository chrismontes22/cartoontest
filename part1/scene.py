"""Part 1 - "The Temptation": shot list, character acting, camera and effects."""
import math, random, sys
import skia
from common import (W, H, FPS, LINE_TIMES as L, Anim, clamp, lerp, smooth, ease_in_out, ease_out, ease_in, ease_out_back,
                    ease_out_elastic, window, mouth_at, talking, word_time, line_end, noise1)
from gfx import *
import kitchen as K
import characters as CH
from timeline import build

T = build()
MILO_LINES = ["l01", "l03", "l05", "l07", "l09"]
PHOEBE_LINES = ["l02", "l04", "l06", "l08"]
WORLD = (-300, -80, W + 300, H + 80)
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


def milo_anim():
    a = Anim(**CH.DEFAULTS)
    a.defaults.update(CH.FACES["sniff"]); a.defaults.update(CH.ARMS["rest"])
    a.defaults.update(x=-180.0, y=948.0, scale=0.95, face=1.0, turn=0.4, nose_up=0.7, sniff=1.0, walk_amt=1.0,
                      tail_amp=0.45, tail_speed=14.0, look_x=0.6, wave=0.0, laughing=0.0, dart=0.0, lick=0.0, smile=0.8)
    m, s = T["milo_in"], T["milo_stop"]
    a.to(m, s - m, lambda u: 1 - (1 - u) ** 1.6, x=905.0)
    a.to(s - 0.3, 0.3, "io", walk_amt=0.0)
    a.to(s - 0.06, 0.08, "o", squash=0.86, lean=-7.0)
    a.to(s + 0.04, 0.3, "back", squash=1.0, lean=0.0)
    a.to(s + 0.05, 0.2, "io", nose_up=0.0, sniff=0.0)
    expr(a, s + 0.06, 0.14, "excited")
    a.to(s + 0.22, 0.16, "io", face=-1.0)
    # --- l01 "Phoebe! Do you smell that?"
    l = L["l01"]
    a.to(l, 0.1, "o", bob=26.0); a.to(l + 0.1, 0.2, "i", bob=0.0)
    a.to(l, 0.28, "back", lift_f=1.0, af_a=106.0, af_e=24.0)
    ws = word_time("l01", 3)
    a.to(ws - 0.05, 0.2, "io", nose_up=0.45, sniff=1.0, closed_eyes=1.0)
    a.to(ws + 0.5, 0.25, "io", nose_up=0.0, sniff=0.0, closed_eyes=0.0)
    a.to(line_end("l01") - 0.1, 0.4, "io", lift_f=0.0, af_a=10.0, af_e=0.0)
    # --- l02 (Phoebe talks) Milo listens, then sniffs along, then gets sceptical
    l2 = L["l02"]
    expr(a, l2 + 0.2, 0.4, "happy"); a.to(l2 + 0.2, 0.4, "io", look_x=1.0)
    w4 = word_time("l02", 4)
    a.to(w4 - 0.7, 0.25, "io", nose_up=0.5, sniff=1.0, closed_eyes=1.0, tail_amp=0.9, tail_speed=18.0)
    a.to(w4 + 0.35, 0.3, "io", nose_up=0.0, sniff=0.0, closed_eyes=0.0)
    expr(a, word_time("l02", 6) + 0.1, 0.35, "deadpan")
    a.to(word_time("l02", 6) + 0.1, 0.35, "io", tail_amp=0.15, tail_speed=8.0)
    # --- l03 "Your nose once told you a sock was a sandwich."
    l3 = L["l03"]
    a.to(l3 - 0.1, 0.4, "io", head_tilt=-5.0, lean=3.0)
    pulse(a, word_time("l03", 6) - 0.05, 0.12, 0.25, 0.3, brow_asym=(1.0, 0.0))
    pulse(a, word_time("l03", 9) - 0.05, 0.12, 0.35, 0.3, brow_y=(0.8, -0.2))
    # --- l04 (Phoebe) Milo stays deadpan, then glances at the camera
    a.to(L["l04"] + 0.1, 0.3, "io", head_tilt=0.0, lean=0.0, lid=0.55)
    a.to(word_time("l04", 4), 0.25, "io", turn=0.0, look_x=0.0, look_y=0.05)
    a.to(T["bubble_out"] + 0.05, 0.2, "io", turn=0.4, look_x=1.0, look_y=0.0)
    # --- the sparkly stare
    st = T["stare"]
    a.to(st, 0.18, "io", face=1.0)
    expr(a, st + 0.1, 0.55, "dreamy")
    arms(a, st + 0.1, 0.4, "clasp"); a.to(st + 0.1, 0.4, "io", sit=1.0)
    a.to(st + 0.1, 0.5, "io", look_x=0.55, look_y=-0.75, nose_up=0.32, turn=0.45, lean=4.0, tail_amp=0.9, tail_speed=19.0)
    a.to(T["stare_cookies"] - 0.2, 1.0, "s", bob=14.0)
    a.to(T["stare_back"] + 0.2, 0.8, "s", bob=0.0)
    # --- l05 "Just one little cookie... Grandma won't even notice."
    w2 = word_time("l05", 2); w4 = word_time("l05", 4)
    arms(a, w2 - 0.25, 0.25, "pinch")
    a.to(w2 - 0.25, 0.3, "io", look_y=-0.3, nose_up=0.1)
    a.to(w4 - 0.45, 0.18, "io", face=-1.0)
    expr(a, w4 - 0.4, 0.3, "scheming")
    arms(a, w4 - 0.35, 0.3, "present")
    a.to(w4 - 0.4, 0.3, "io", look_x=1.0, look_y=0.0, nose_up=0.0, lean=5.0, tail_amp=0.4, tail_speed=12.0)
    # --- l06 (Phoebe) "there are twelve cookies" -> Milo glances back over his shoulder at the plate
    l6 = L["l06"]
    arms(a, l6 - 0.1, 0.35, "rest"); expr(a, l6, 0.3, "neutral"); a.to(l6, 0.3, "io", lean=0.0)
    w3 = word_time("l06", 3)
    a.to(w3 - 0.2, 0.22, "io", look_x=-1.0, look_y=-0.7, turn=0.1)
    a.to(line_end("l06") - 0.1, 0.25, "io", look_x=1.0, look_y=0.0, turn=0.4)
    # --- l07 "Exactly! She won't notice one missing."
    l7 = L["l07"]
    expr(a, l7 - 0.08, 0.15, "excited"); arms(a, l7 - 0.08, 0.18, "finger_up", "back")
    a.to(l7 - 0.06, 0.1, "o", bob=22.0); a.to(l7 + 0.06, 0.2, "i", bob=0.0)
    w1 = word_time("l07", 1)
    expr(a, w1 - 0.1, 0.3, "smug"); arms(a, w1 - 0.1, 0.3, "wave_off")
    a.to(w1 - 0.1, 0.3, "io", wave=1.0, head_tilt=4.0, tail_amp=0.6)
    a.to(line_end("l07") - 0.1, 0.3, "io", wave=0.0, head_tilt=0.0)
    arms(a, line_end("l07"), 0.35, "rest")
    # --- l08 (Phoebe) "What if she counts them?" Milo smug
    expr(a, L["l08"], 0.3, "happy")
    # --- l09 "Who counts cookies?!"
    l9 = L["l09"]
    expr(a, l9 - 0.12, 0.15, "laugh"); arms(a, l9 - 0.1, 0.25, "shrug", "back")
    a.to(l9 - 0.1, 0.3, "io", lean=-7.0, head_tilt=-7.0, laughing=1.0)
    # --- Grandma! (off screen) -> shock, frozen in mid-air
    l10 = L["l10"]
    expr(a, l10 - 0.02, 0.06, "shock")
    arms(a, l10 - 0.02, 0.08, "rest", "o")
    a.to(l10 - 0.02, 0.08, "o", bob=46.0, laughing=0.0, lean=0.0, head_tilt=0.0, sit=0.0, splay=1.0, tail=1.2, tail_amp=0.0, look_x=0.15)
    fr = T["freeze"]
    a.set(fr, freeze=1.0, shock=1.0)
    a.to(fr + 1.2, 0.5, "io", sweat=1.0)
    ed = T["eyes_dart"]
    a.to(ed, 0.12, "o", look_x=-1.0); a.to(ed + 0.25, 0.12, "o", look_x=0.4); a.to(ed + 0.5, 0.12, "o", look_x=-1.0)
    # --- sneak to the (tiny) plant
    sn = T["sneak"]
    a.to(sn, 0.35, "io", freeze=0.0, shock=0.0)
    a.to(sn, 0.6, "io", bob=0.0, splay=0.0, tail=0.0, crouch=0.3, pupil=0.75, eye_size=1.1)
    expr(a, sn + 0.2, 0.3, "nervous")
    a.to(sn + 0.35, 0.18, "io", face=1.0, look_x=0.9)
    a.to(sn + 0.4, 0.4, "io", sweat=0.0, tiptoe=1.0, lean=5.0)
    sw, hd = T["sneak_walk"], T["hide"]
    a.to(sw, 0.3, "io", walk_amt=1.0)
    a.to(sw, hd - sw - 0.05, "s", x=1318.0, y=936.0)
    a.to(hd - 0.25, 0.25, "io", walk_amt=0.0, tiptoe=0.0)
    # --- hide!
    a.to(hd, 0.3, "back", crouch=1.0, turn=0.1, lean=0.0, squash=0.96, head_dy=6.0)
    arms(a, hd, 0.3, "hide")
    a.to(hd + 0.1, 0.4, "io", dart=1.0, tail_amp=0.35, tail_speed=20.0)
    io = T["iris_out"]
    a.to(io + 0.7, 0.3, "io", dart=0.0, look_x=0.0, look_y=0.0, smile=0.7, brow_y=0.6, brow_ang=-0.6, blush=0.6)
    return a


def phoebe_anim():
    a = Anim(**CH.DEFAULTS)
    a.defaults.update(CH.FACES["sniff"]); a.defaults.update(CH.ARMS["lick"])
    a.defaults.update(x=560.0, y=925.0, scale=0.95, face=1.0, turn=0.25, lick=1.0, nose_up=0.0, sniff=0.0, smile=0.5, sit=1.0,
                      look_x=0.7, wave=0.0, laughing=0.0, dart=0.0, tail_amp=0.15, head_tilt=4.0)
    l = L["l01"]
    a.to(l + 0.05, 0.12, "o", lick=0.0, ear_perk=0.8, bob=10.0, head_tilt=0.0)
    a.to(l + 0.17, 0.18, "i", bob=0.0)
    expr(a, l + 0.05, 0.12, "neutral")
    arms(a, l + 0.1, 0.3, "rest")
    a.to(l + 0.1, 0.2, "io", look_x=1.0, turn=0.35)
    a.to(l + 0.55, 0.4, "io", ear_perk=0.0)
    # --- l02 connoisseur sniffing
    l2 = L["l02"]
    expr(a, l2 - 0.25, 0.3, "sniff")
    arms(a, l2 - 0.2, 0.4, "sommelier")
    a.to(l2 - 0.25, 0.4, "io", nose_up=0.75)
    for wi in (1, 2, 4):
        ts = word_time("l02", wi) - 0.62
        a.to(ts, 0.12, "o", sniff=1.0, nose_up=1.0)
        a.to(ts + 0.42, 0.2, "io", sniff=0.0, nose_up=0.75)
    w6 = word_time("l02", 6); w7 = word_time("l02", 7)
    expr(a, w6 - 0.12, 0.2, "smug")
    a.to(w6 - 0.12, 0.25, "io", nose_up=0.15, look_x=1.0)
    a.to(w7 - 0.16, 0.14, "o", arm_over=1.0, paw_face=1.0, paw_fx=4.0, paw_fy=12.0)
    a.to(w7 + 0.22, 0.2, "io", arm_over=0.0, paw_face=0.0, paw_fy=58.0, af_a=72.0, af_e=68.0)
    arms(a, line_end("l02") + 0.05, 0.4, "rest")
    a.to(line_end("l02") + 0.05, 0.4, "io", nose_up=0.0)
    # --- l03 Milo: "...a sock was a sandwich" -> Phoebe flusters
    pulse(a, word_time("l03", 6) - 0.02, 0.1, 0.4, 0.3, eye_size=(1.15, 1.0), ear_perk=(0.6, 0.0), lid=(0.0, 0.0), smile=(-0.3, -0.2))
    expr(a, word_time("l03", 9), 0.25, "nervous"); a.to(word_time("l03", 9), 0.25, "io", blush=0.9)
    # --- l04 "It was a very convincing sock!"
    l4 = L["l04"]
    arms(a, l4 - 0.22, 0.14, "cross")
    a.to(l4 - 0.22, 0.1, "o", bob=8.0); a.to(l4 - 0.12, 0.14, "i", bob=0.0)
    expr(a, l4 - 0.2, 0.2, "indignant")
    a.to(l4 - 0.2, 0.3, "io", head_tilt=-6.0, nose_up=0.35, turn=0.15)
    w5 = word_time("l04", 5)
    a.to(w5, 0.06, "o", squash=0.9); a.to(w5 + 0.06, 0.25, "back", squash=1.0)
    a.to(T["bubble_out"], 0.3, "io", head_tilt=0.0, nose_up=0.0, turn=0.35)
    expr(a, T["stare"] + 0.35, 0.35, "deadpan"); a.to(T["stare"] + 0.35, 0.35, "io", blush=0.0, look_x=1.0)
    # --- l05 Milo turns to her conspiratorially -> sceptical eyebrow
    expr(a, word_time("l05", 4), 0.3, "skeptical")
    # --- l06 "Milo, there are twelve cookies." (points at the plate)
    l6 = L["l06"]
    arms(a, l6 - 0.15, 0.3, "point_up", "back"); expr(a, l6 - 0.1, 0.25, "deadpan")
    a.to(l6 - 0.1, 0.3, "io", look_x=0.9, look_y=-0.45)
    a.to(word_time("l06", 3) + 0.4, 0.3, "io", look_y=0.0)
    arms(a, line_end("l06") + 0.25, 0.35, "rest")
    # --- l08 "What if she counts them?"
    l8 = L["l08"]
    arms(a, l8 - 0.2, 0.2, "cross"); expr(a, l8 - 0.15, 0.25, "skeptical")
    a.to(l8 - 0.15, 0.35, "io", lean=5.0, head_tilt=-4.0)
    a.to(L["l09"], 0.3, "io", lean=0.0, head_tilt=0.0, lid=0.5)
    # --- Grandma -> shock, frozen in mid-air
    l10 = L["l10"]
    expr(a, l10 - 0.02, 0.06, "shock")
    arms(a, l10 - 0.02, 0.08, "rest", "o")
    a.to(l10 - 0.02, 0.08, "o", bob=40.0, tail_amp=0.0, lean=0.0, look_x=0.3, sit=0.0, splay=1.0, tail=1.4)
    fr = T["freeze"]
    a.set(fr, freeze=1.0, shock=1.0)
    a.to(T["sneak"] + 0.6, 1.2, "io", look_x=1.0)
    rv = T["reveal"]
    a.to(rv - 0.55, 0.25, "io", freeze=0.0, shock=0.0)
    a.to(rv - 0.5, 0.2, "i", bob=0.0, splay=0.0, tail=0.0, sit=1.0)
    expr(a, rv - 0.3, 0.2, "deadpan")
    arms(a, rv - 0.3, 0.01, "cross")
    a.to(rv - 0.3, 0.2, "io", lid=0.5, look_x=1.0, turn=0.45, tail_amp=0.15)
    a.to(rv + 1.35, 0.25, "io", eye_open=0.0); a.to(rv + 1.75, 0.3, "io", eye_open=1.0)
    return a


MILO_A = milo_anim()
PHOEBE_A = phoebe_anim()
STILL = {"milo": [(T["freeze"], T["sneak"])], "phoebe": [(T["freeze"], T["reveal"] - 0.55)]}


def blink_amount(t, seed):
    rnd = random.Random(seed)
    bt = 1.0 + rnd.uniform(0, 2)
    while bt < t + 1:
        if bt <= t < bt + 0.16:
            u = (t - bt) / 0.16
            return math.sin(u * math.pi)
        bt += rnd.uniform(2.4, 4.6)
    return 0.0


def char_state(who, t):
    a = MILO_A if who == "milo" else PHOEBE_A
    s = dict(CH.DEFAULTS); s.update(a.state(t))
    still = None
    for (t0, t1) in STILL[who]:
        if t0 <= t < t1: still = t0
    s["_t"] = t if still is None else still
    lt = s["_t"]
    lines = MILO_LINES if who == "milo" else PHOEBE_LINES
    op, wd = mouth_at(lines, t)
    s["talk"] = op * 0.95; s["talk_w"] = wd
    if op > 0:
        s["head_dy"] -= op * 4
        s["head_tilt"] += noise1(t * 2.2, 3 if who == "milo" else 7) * 3
    if still is None:
        s["squash"] *= 1 + 0.012 * math.sin(t * 2.3 + (0 if who == "milo" else 1.7))
        if s["happy_eyes"] < 0.5 and s["closed_eyes"] < 0.5 and s["lid"] < 0.9:
            b = blink_amount(t, 11 if who == "milo" else 29)
            s["eye_open"] = min(s["eye_open"], 1 - b)
    if s["walk_amt"] > 0.01:
        k = 0.052 if s["tiptoe"] < 0.5 else 0.03
        s["walk"] = s["x"] * k; s["stride_w"] = math.pi / (2 * k)
        amp = 7 if s["tiptoe"] < 0.5 else 12
        s["bob"] += abs(math.sin(s["walk"])) * amp * s["walk_amt"]
        s["head_tilt"] += math.sin(s["walk"] * 2) * 2 * s["walk_amt"]
    if s.get("lick", 0) > 0.01:
        s["paw_fy"] += math.sin(lt * 10) * 6 * s["lick"]
        s["head_tilt"] += math.sin(lt * 10 + 0.8) * 3 * s["lick"]
    if s.get("wave", 0) > 0.01:
        s["af_e"] += math.sin(lt * 15) * 22 * s["wave"]
    if s.get("laughing", 0) > 0.01:
        s["head_dy"] += math.sin(lt * 32) * 3 * s["laughing"]
        s["bob"] += abs(math.sin(lt * 16)) * 4 * s["laughing"]
    if s.get("dart", 0) > 0.01:
        d = clamp(math.sin(lt * 3.3) * 4, -1, 1) * 0.9
        s["look_x"] = lerp(s["look_x"], d, s["dart"])
    return s


def head_world(s, who):
    """World position of the head centre (from the quadruped rig), used for bubbles, iris etc."""
    return CH.head_world(s, who)


def nose_world(s, who):
    return CH.nose_world(s, who)


# =================================================================== camera
def camera_anim():
    a = Anim(cx=960.0, cy=560.0, z=1.0, shake=0.0)
    a.to(T["kitchen"], 3.2, "s", cx=900.0, cy=600.0, z=1.07)
    a.to(7.55, 0.75, "io", cx=735.0, cy=712.0, z=1.42)
    a.to(L["l02"] - 0.25, 1.0, "io", cx=650.0, cy=690.0, z=1.75)
    a.to(L["l03"] - 0.25, 0.6, "io", cx=740.0, cy=640.0, z=1.4)
    a.to(L["l04"] - 0.1, 0.45, "o", cx=700.0, cy=650.0, z=1.48)
    st = T["stare"]
    a.to(st - 0.05, 0.85, "io", cx=915.0, cy=690.0, z=2.45)
    a.to(T["stare_cookies"], 0.75, "io", cx=1088.0, cy=455.0, z=2.2)
    a.to(T["stare_back"], 0.75, "io", cx=885.0, cy=680.0, z=1.8)
    a.to(word_time("l05", 4) - 0.45, 0.85, "io", cx=800.0, cy=660.0, z=1.32)
    a.to(L["l07"] - 0.1, 1.4, "s", cx=815.0, cy=690.0, z=1.42)
    a.to(L["l08"] - 0.1, 0.6, "io", cx=755.0, cy=700.0, z=1.5)
    a.to(L["l09"] - 0.05, 0.4, "io", cx=800.0, cy=700.0, z=1.44)
    wp = T["whip"]
    a.to(wp, 0.26, "io", cx=1690.0, cy=440.0, z=1.8)
    a.to(L["l10"], 0.05, "o", shake=1.0); a.to(L["l10"] + 0.5, 0.8, "io", shake=0.0)
    fr = T["freeze"]
    a.set(fr, cx=745.0, cy=700.0, z=1.45)
    a.to(fr + 0.05, T["sneak"] - fr, "s", cx=760.0, cy=688.0, z=1.6)
    a.to(T["sneak"] + 0.2, T["hide"] - T["sneak"] - 0.2, "s", cx=1130.0, cy=700.0, z=1.35)
    a.to(T["hide"] - 0.05, 0.7, "io", cx=1320.0, cy=790.0, z=1.95)
    a.to(T["reveal"], 0.85, "io", cx=960.0, cy=640.0, z=1.12)
    return a

CAM = camera_anim()


def camera(t):
    cx, cy, z, sh = CAM.get("cx", t), CAM.get("cy", t), CAM.get("z", t), CAM.get("shake", t)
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


# =================================================================== cached layers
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
        back = K.build_static_picture()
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


def badge_12(c, t):
    t0 = word_time("l06", 3) + 0.05
    t1 = L["l07"] + 0.9
    if not (t0 <= t < t1): return
    u = (t - t0) / 0.35
    sc = ease_out_back(u, 2.6) * (1 - smooth((t - (t1 - 0.25)) / 0.25))
    if sc <= 0.01: return
    x, y = K.TABLE_X + 150, 345 + math.sin(t * 3) * 6
    c.save(); c.translate(x, y); c.scale(sc, sc); c.rotate(math.sin(t * 2.5) * 5)
    c.drawPath(star(0, 0, 66, 52, n=12), fill("#e2574c")); c.drawPath(star(0, 0, 66, 52, n=12), stroke("#5a2a1a", 5))
    c.drawCircle(0, 0, 44, fill("#ffd166")); c.drawCircle(0, 0, 44, stroke("#5a2a1a", 4))
    draw_text(c, "12", 0, 22, font("title", 62), fc="#ffffff", oc="#5a2a1a", ow=9)
    c.restore()


def onomatopoeia(c, t, word, x, y, t0, dur=0.75, size=40, col="#ffffff", rot=-10):
    if not (t0 <= t < t0 + dur): return
    u = (t - t0) / dur
    a = smooth(u / 0.15) * (1 - smooth((u - 0.6) / 0.4))
    sc = ease_out_back(min(1, u / 0.25), 3.0)
    c.save(); c.translate(x, y - u * 30); c.rotate(rot + math.sin(u * 6) * 4); c.scale(sc, sc)
    draw_text(c, word, 0, 0, font("title", size), fc=col, oc="#5a2a1a", ow=7, a=a)
    c.restore()


def thought_bubble(c, t, milo_head):
    t0, t1 = T["bubble_in"], T["bubble_out"]
    if not (t0 <= t < t1 + 0.25): return
    bx, by = 712, 452
    if t < t1:
        sc = ease_out_back(clamp((t - t0) / 0.38), 2.0); a = 1.0
    else:
        u = (t - t1) / 0.18
        sc = 1 + 0.15 * u; a = 1 - clamp(u)
        if u < 1.4:
            for k in range(10):
                ang = k / 10 * math.tau
                r0, r1 = 190 + u * 60, 215 + u * 90
                c.drawLine(bx + math.cos(ang) * r0, by + math.sin(ang) * r0 * 0.7, bx + math.cos(ang) * r1, by + math.sin(ang) * r1 * 0.7,
                           stroke("#ffffff", 6, clamp(1.3 - u)))
    if a <= 0.01: return
    # trail of little puffs from Milo's head
    hx, hy = milo_head
    for i, r in enumerate((10, 15, 21)):
        u = (i + 1) / 4
        px, py = lerp(hx - 40, bx + 60, u), lerp(hy - 110, by + 120, u)
        app = clamp((t - t0) / 0.3 - i * 0.25)
        if app > 0:
            c.drawCircle(px, py, r * app, fill("#ffffff", a)); c.drawCircle(px, py, r * app, stroke("#5a6b80", 4, a))
    c.save(); c.translate(bx, by); c.scale(sc, sc)
    rx, ry = 188, 118
    puffs = []
    for i in range(14):
        ang = i / 14 * math.tau
        puffs.append((math.cos(ang) * rx, math.sin(ang) * ry, 52 + 10 * math.sin(i * 2.3)))
    for (x, y, r) in puffs: c.drawCircle(x, y, r, stroke("#5a6b80", 10, a))
    for (x, y, r) in puffs: c.drawCircle(x, y, r, fill("#ffffff", a))
    inner = oval(0, 0, rx + 10, ry + 8)
    c.drawPath(inner, fill("#ffffff", a))
    c.save(); c.clipPath(oval(0, 0, rx - 4, ry - 6), doAntiAlias=True)
    c.drawPath(oval(0, 0, rx, ry), skia.Paint(AntiAlias=True, Shader=lin_grad(0, -ry, 0, ry, [C("#e9f6ff", a), C("#cfe7f7", a)])))
    c.drawPath(oval(0, 120, rx * 1.2, 50), fill("#bfdcc0", a))
    # memory: Phoebe happily about to chomp a sock sandwich
    lt = t - t0
    ps = dict(CH.DEFAULTS); ps.update(CH.FACES["happy"]); ps.update(CH.ARMS["present"])
    chomp = 0.5 + 0.5 * math.sin(lt * 9)
    ps.update(x=-60, y=118, scale=0.5, face=1, turn=0.5, _t=t, happy_eyes=1, mouth=0.4 + 0.7 * chomp, smile=1.0, blush=0.7,
              alpha=a, af_a=82, af_e=55, lift_f=1.0, sit=1.0, head_tilt=6)
    CH.draw_phoebe(c, ps)
    sx, sy = 40 + chomp * -8, -18
    c.save(); c.translate(sx, sy); c.rotate(-8)
    # sandwich: bread, lettuce, and a very convincing striped sock
    c.drawPath(rrect(-50, 6, 100, 22, 10), fill("#e8b66a", a)); c.drawPath(rrect(-50, 6, 100, 22, 10), stroke("#8a5a2a", 3.5, a))
    sock = blob([(-20, -2), (40, -6), (78, -12), (92, 0), (86, 16), (44, 14), (-20, 14)])
    c.save(); c.clipPath(sock, doAntiAlias=True)
    c.drawPaint(fill("#ffffff", a))
    for k in range(-2, 8):
        c.drawRect(skia.Rect.MakeXYWH(-24 + k * 16, -20, 8, 50), fill("#e2574c", a))
    c.restore(); c.drawPath(sock, stroke("#8a2a2a", 3.5, a))
    c.drawPath(curve([(-52, 4), (-30, -4), (-10, 6), (10, -4), (30, 6), (52, 2)]), stroke("#6cc067", 7, a))
    c.drawPath(rrect(-52, -22, 104, 26, 12), fill("#f0c47a", a)); c.drawPath(rrect(-52, -22, 104, 26, 12), stroke("#8a5a2a", 3.5, a))
    for k in range(4): c.drawCircle(-30 + k * 20, -12, 2, fill("#fff3d6", a))
    c.restore()
    c.restore()
    c.restore()


def grandma_in_doorway(c, t):
    t0 = L["l10"] - 0.25; t1 = T["freeze"] + 0.1
    if not (t0 <= t < t1): return
    a = smooth((t - t0) / 0.2) * (1 - smooth((t - (t1 - 0.2)) / 0.2))
    x, y = 1712, 420
    c.save(); c.clipPath(K.door_path(0), doAntiAlias=True)
    sil = "#140e1c"
    c.drawPath(blob([(x - 110, 700), (x - 92, 520), (x - 60, 478), (x + 60, 478), (x + 92, 520), (x + 110, 700)]), fill(sil, 0.62 * a))
    c.drawCircle(x, y, 58, fill(sil, 0.7 * a)); c.drawCircle(x, y - 70, 30, fill(sil, 0.7 * a))
    c.restore()
    gl = smooth((t - (L["l10"] - 0.12)) / 0.12) * a
    for dx in (-30, 30):
        cx = x + dx
        c.drawCircle(cx, y + 2, 34, skia.Paint(AntiAlias=True, Shader=rad_grad(cx, y + 2, 34, [C("#fff9d6", 0.5 * gl), C("#fff9d6", 0)])))
        c.drawCircle(cx, y + 2, 21, fill("#fffbe8", gl)); c.drawCircle(cx, y + 2, 21, stroke("#c9b27a", 4, gl))
    c.drawLine(x - 9, y + 2, x + 9, y + 2, stroke("#c9b27a", 4, gl))
    tg = t - (L["l10"] - 0.12)
    if 0 < tg < 0.5:
        sparkle(c, x - 40, y - 10, 30 * math.sin(tg / 0.5 * math.pi), a=1, rot=tg * 3)


def shout_text(c, t):
    t0 = L["l10"]; t1 = t0 + 1.55
    if not (t0 - 0.02 <= t < t1): return
    u = t - t0
    a = smooth(u / 0.06) * (1 - smooth((u - 1.25) / 0.3))
    sc = ease_out_back(clamp(u / 0.22), 2.2)
    lines = [("I COUNT", 330, 150), ("EVERYTHING!", 500, 175)]
    for echo in (2, 1, 0):
        es = sc * (1 + echo * 0.09 * clamp(u / 0.4)); ea = a * (0.22 if echo == 2 else 0.4 if echo == 1 else 1.0)
        for li, (txt, y, size) in enumerate(lines):
            f = font("title", size * es)
            total = f.measureText(txt); x = W / 2 + 120 - total / 2
            for i, ch in enumerate(txt):
                cw = f.measureText(ch)
                jx = noise1(t * 40 + i * 3.1, li) * 5; jy = noise1(t * 37 + i * 2.7, li + 5) * 6
                yy = H / 2 + (y - H / 2) * es + jy
                if echo == 0:
                    c.drawString(ch, x + jx + 6, yy + 8, f, fill("#3b1f2b", ea * 0.5))
                    c.drawString(ch, x + jx, yy, f, stroke("#3b1f2b", 16, ea))
                    c.drawString(ch, x + jx, yy, f, fill("#ffd84d", ea))
                else:
                    c.drawString(ch, x + jx, yy, f, stroke("#ffd84d", 6, ea))
                x += cw


def speed_lines(c, t):
    t0 = T["whip"]
    if not (t0 <= t < t0 + 0.32): return
    u = (t - t0) / 0.32
    a = math.sin(u * math.pi)
    rnd = random.Random(int(t * 60))
    for i in range(26):
        y = rnd.uniform(0, H); x = rnd.uniform(-200, W); ln = rnd.uniform(200, 700)
        c.drawLine(x, y, x + ln, y, stroke("#ffffff", rnd.uniform(3, 9), 0.55 * a))


def freeze_fx(c, t):
    t0 = T["freeze"]
    if t0 <= t < t0 + 0.12:
        c.drawRect(skia.Rect(0, 0, W, H), fill("#ffffff", 0.75 * (1 - (t - t0) / 0.12)))
    if t0 <= t < T["sneak"] + 0.4:
        a = smooth((t - t0) / 0.1) * (1 - smooth((t - T["sneak"]) / 0.4))
        img = cached_full("freeze_vig", lambda cc: cc.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=rad_grad(W / 2, H / 2, W * 0.65, [C("#7fa8d8", 0), C("#7fa8d8", 0), C("#6a8fc4", 0.35)], [0, 0.55, 1]))))
        c.drawImage(img, 0, 0, skia.SamplingOptions(), skia.Paint(Alphaf=a))


def iris_overlay(c, t, cx, cy, r, ring=True):
    p = skia.Path(); p.setFillType(skia.PathFillType.kEvenOdd)
    p.addRect(skia.Rect(-50, -50, W + 50, H + 50)); p.addCircle(cx, cy, max(r, 0.01))
    c.drawPath(p, fill("#120a06"))
    if ring and r > 1:
        c.drawCircle(cx, cy, r, stroke("#f2c26b", 6))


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

def title_card(c, t):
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
        draw_text(c, "PART 1:  THE TEMPTATION", 0, 14, font("title", 58), fc="#fff4dc", oc="#5a1a1a", ow=8)
        c.restore()
    # Milo and Phoebe peek in from the bottom corners
    pk = clamp((t - 2.85) / 0.45)
    if pk > 0:
        e = ease_out_back(pk, 2.0)
        ms = dict(CH.DEFAULTS); ms.update(CH.FACES["excited"]); ms.update(CH.ARMS["hands_up"])
        ms.update(x=250, y=H + 290 - e * 150, scale=1.15, face=1, turn=0.5, look_x=0.6, look_y=-0.6, _t=t, tail_amp=0.6, tail_speed=16)
        ms.update(af_a=108 + math.sin(t * 9) * 14, af_e=28)
        CH.draw_milo(c, ms)
        ps = dict(CH.DEFAULTS); ps.update(CH.FACES["smug"]); ps.update(CH.ARMS["rest"])
        ps.update(x=W - 250, y=H + 285 - e * 150, scale=1.15, face=-1, turn=0.5, look_x=0.6, look_y=-0.6, _t=t, sit=1.0)
        if blink_amount(t, 3) > 0: ps["eye_open"] = 1 - blink_amount(t, 3)
        CH.draw_phoebe(c, ps)
    c.restore()


def end_card(c, t):
    u = t - T["end_card"]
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
    draw_text(c, "Next time:  OPERATION COOKIE", W / 2, 800, font("title", 54), fc="#ffb35c", oc="#2a160c", ow=10, a=b)
    fade = smooth((u - (T["end"] - T["end_card"] - 0.9)) / 0.9)
    if fade > 0: c.drawRect(skia.Rect(0, 0, W, H), fill("#000000", fade))


# =================================================================== frame
def draw_world(c, t, cam):
    draw_static_bg(c, cam)
    c.save(); apply_camera(c, cam)
    l10 = L["l10"]
    rattle = window(t, l10, l10 + 1.4, 0.05, 0.5)
    K.shelf_items(c, t, rattle)
    K.clock_hands(c, t)
    swing = 0.0
    if t > l10: swing = math.sin((t - l10) * 5.5) * 0.06 * math.exp(-(t - l10) * 0.9)
    K.lamp(c, t, swing)
    dust_motes(c, t)
    grandma_in_doorway(c, t)
    # cookies
    st = T["stare"]
    heav = window(t, T["stare_cookies"] - 0.5, T["stare_back"] + 0.4, 0.5)
    heaven(c, t, heav)
    K.steam(c, t, 1.0)
    glow = window(t, st, L["l05"], 0.6)
    K.plate_and_cookies(c, t, 12, jiggle=rattle, glow=glow, sparkle_amt=0.35 + 0.65 * glow)
    badge_12(c, t)
    ms = char_state("milo", t); ps = char_state("phoebe", t)
    # scent trail: first to Milo's nose (he follows it in), then to Phoebe's
    if t < L["l02"]:
        amt = window(t, T["kitchen"], L["l01"] + 0.6, 1.0, 0.6)
        nx, ny = nose_world(ms, "milo")
        aroma_ribbon(c, t, nx + 8, ny - 4, amt)
    pa = window(t, L["l02"] - 0.3, word_time("l02", 6), 0.6, 0.6)
    if pa > 0:
        nx, ny = nose_world(ps, "phoebe"); aroma_ribbon(c, t, nx + 6, ny - 4, pa)
    order = sorted([("phoebe", ps), ("milo", ms)], key=lambda p: p[1]["y"])
    for who, s in order:
        if s["x"] < -150 and who == "milo": continue
        (CH.draw_milo if who == "milo" else CH.draw_phoebe)(c, s)
    rust = window(t, T["hide"], T["hide"] + 0.7, 0.05, 0.5)
    K.plant(c, t, rust)
    # sparkles around dreamy Milo
    dg = window(t, st + 0.3, L["l05"] + 1.0, 0.4)
    if dg > 0:
        hx, hy = head_world(ms, "milo")
        for i in range(7):
            ang = i / 7 * math.tau + t * 0.6
            r = 150 + 25 * math.sin(t * 2 + i)
            k = (t * 1.3 + i * 0.37) % 1
            sparkle(c, hx + math.cos(ang) * r, hy + math.sin(ang) * r * 0.8, 18 * dg * math.sin(k * math.pi), a=dg, rot=t, col="#fff6c9")
    thought_bubble(c, t, head_world(ms, "milo"))
    # onomatopoeia
    for k, s0 in enumerate((6.0, 6.75, 7.45)):
        nx, ny = nose_world(ms, "milo")
        onomatopoeia(c, t, "sniff!", nx + 30, ny - 50 - k * 6, s0, size=38, rot=-12 + k * 8)
    for wi in (1, 2, 4):
        s0 = word_time("l02", wi) - 0.62
        nx, ny = nose_world(ps, "phoebe")
        onomatopoeia(c, t, "sniff", nx + 50, ny - 60, s0, size=32, rot=-8)
    onomatopoeia(c, t, "gulp!", head_world(ms, "milo")[0] + 175, head_world(ms, "milo")[1] + 70, T["freeze"] + 1.35, dur=0.9, size=40, rot=10)
    c.restore()
    return ms, ps


def render(c, t):
    c.clear(skia.ColorBLACK)
    if t < T["kitchen"]:
        title_card(c, t); return
    if t >= T["end_card"]:
        end_card(c, t); return
    cam = camera(t)
    ms, ps = draw_world(c, t, cam)
    c.drawImage(vignette_image(), 0, 0)
    speed_lines(c, t)
    shout_text(c, t)
    freeze_fx(c, t)
    # title -> kitchen iris
    if t < T["title_end"]:
        r = ease_in((t - T["kitchen"]) / (T["title_end"] - T["kitchen"])) * 1250
        c.save(); p = skia.Path(); p.addCircle(W / 2, H / 2, r)
        c.clipPath(p, skia.ClipOp.kDifference, True)
        title_card(c, t)
        c.restore()
        c.drawCircle(W / 2, H / 2, r, stroke("#5a2a1a", 10))
    # iris out on Milo hiding
    io = T["iris_out"]
    if t >= io:
        hx, hy = head_world(ms, "milo")
        sx, sy = world_to_screen(cam, hx, hy + 20)
        u = t - io
        if u < 0.8: r = lerp(1300, 170, ease_in_out(u / 0.8))
        elif u < 1.25: r = 170
        else: r = lerp(170, 0, ease_in(clamp((u - 1.25) / 0.3)))
        iris_overlay(c, t, sx, sy, r)


if __name__ == "__main__":
    out = sys.argv[1]
    times = [float(x) for x in sys.argv[2:]]
    surf = skia.Surface(W, H); c = surf.getCanvas()
    import time as _t
    for tt in times:
        t0 = _t.time(); render(c, tt); dt = _t.time() - t0
        surf.makeImageSnapshot().save(out.replace("#", "%06.2f" % tt), skia.kPNG)
        print("t=%.2f  %.0f ms" % (tt, dt * 1000), flush=True)
    print({k: round(v, 2) for k, v in T.items()})
    print({k: round(v, 2) for k, v in L.items()})
