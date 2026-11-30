"""Part 2 - "Operation Cookie": acting, camera, props and effects."""
import partcfg
import math, random, sys
import skia
from common import (W, H, FPS, LINE_TIMES as L, Anim, clamp, lerp, smooth, ease_in_out, ease_out, ease_in, ease_out_back,
                    window, word_time, line_end, noise1)
from gfx import *
import kitchen as K
import characters as CH
import stage as S
from stage import expr, arms, pulse
from timeline import build

T = build()
S.PLATE_SHADOW = False
MILO_LINES = ["p02", "p04", "p06", "p07", "p08", "p10", "p11"]
PHOEBE_LINES = ["p01", "p03", "p05", "p09"]
TW = S.TimeWarp([(T["slow0"], T["slow1"], 0.22, 0.3)], t_end=T["end"] + 2)

CH_X0, CH_Y0 = 250.0, 905.0          # chair start
CH_X1, CH_Y1 = 785.0, 838.0          # chair at the table
PLATE_EDGE = (905.0, 582.0)          # front-left edge of the tabletop
GLASS_FLOOR = (590.0, 962.0)
PHOEBE_LAND = (872.0, 925.0)
MILO_LEAP0 = (470.0, 915.0)
MILO_LAND = (1296.0, 948.0)
PLANT_X2 = 1440.0
HOLD_OFF = (84.0, -28.0)             # plate centre relative to Phoebe's paw (local units)

def chair_sc(y): return 0.95 * K.persp(y)
def seat_h(y): return K.CHAIR_SEAT * chair_sc(y)

# =================================================================== chair
def chair_anim():
    a = Anim(x=CH_X0, y=CH_Y0, tilt=0.0, collapse=0.0)
    r, b = T["roll"], T["bump"]
    a.to(r, b - r, lambda u: (u * u * 2.5 if u < 0.2 else 0.1 + (u - 0.2) / 0.8 * 0.9) if u < 1 else 1, x=CH_X1, y=CH_Y1)
    a.to(b, 0.07, "o", tilt=7.0); a.to(b + 0.07, 0.5, "el", tilt=0.0)
    a.to(T["collapse"], 0.9, "lin", collapse=1.0)
    return a

CHAIR = chair_anim()

def chair_state(t):
    x, y = CHAIR.get("x", t), CHAIR.get("y", t)
    tilt = CHAIR.get("tilt", t)
    if T["roll"] < t < T["bump"]:
        tilt += math.sin(t * 17) * 3.0 + math.sin(t * 7.3) * 1.5
    if T["creak"] <= t < T["collapse"]:
        tilt += math.sin((t - T["creak"]) * 30) * 2.5 * (t - T["creak"]) / 0.75
    return dict(x=x, y=y, sc=chair_sc(y), tilt=tilt, wheel=(x - CH_X0) / 11.0, collapse=CHAIR.get("collapse", t),
                lost=t > T["collapse"] + 0.3)

# =================================================================== Milo
PUSH_DX = 130.0                      # Milo's head sits this far behind the chair while he pushes it
PHOEBE_SEAT_DX = 34.0                   # Phoebe's head is this far ahead of the seat centre when sitting on it (local units)
PHOEBE_WALK_X = 372.0                   # where Phoebe stops before hopping onto the chair
PHOEBE_SEAT_X = CH_X0 - PHOEBE_SEAT_DX * chair_sc(CH_Y0)

def milo_anim():
    a = Anim(**CH.DEFAULTS)
    a.defaults.update(CH.FACES["smug"]); a.defaults.update(CH.ARMS["spy"])
    a.defaults.update(x=-230.0, y=935.0, scale=0.95, face=1.0, turn=0.4, sunglasses=1.0, crouch=0.45, lean=-6.0,
                      runarms=0.0, smile=0.6, tail_amp=0.2, tail_speed=10.0, talk_scale=1.0)
    si = T["slide_in"]
    a.to(si, 0.7, "o", x=420.0)                                   # spy skid, paw raised like a finger-gun
    a.to(si + 0.62, 0.2, "back", lean=0.0, crouch=0.15)
    a.to(si + 0.78, 0.16, "io", face=-1.0)
    a.to(si + 0.8, 0.25, "back", af_a=86.0, af_e=14.0)
    # turn to Phoebe, trot a step back
    f = T["face"]
    a.to(f, 0.16, "io", face=1.0); arms(a, f, 0.35, "rest"); a.to(f, 0.35, "io", crouch=0.0)
    a.to(f + 0.05, 0.45, "io", x=470.0)
    a.to(f + 0.05, 0.1, "io", walk_amt=1.0); a.to(f + 0.38, 0.12, "io", walk_amt=0.0)
    expr(a, f + 0.1, 0.3, "neutral"); a.to(f + 0.1, 0.3, "io", look_x=1.0, smile=0.4)
    # "Welcome to Operation Cookie" - nods along
    pulse(a, word_time("p01", 3), 0.12, 0.05, 0.2, head_dy=(6.0, 0.0))
    pulse(a, word_time("p01", 6), 0.12, 0.05, 0.2, head_dy=(6.0, 0.0))
    # "Got it." - sits up smartly with a paws-up
    p2 = L["p02"]
    a.to(p2 - 0.35, 0.3, "io", sit=1.0)
    arms(a, p2 - 0.12, 0.2, "thumb", "back"); expr(a, p2 - 0.1, 0.2, "smug")
    arms(a, line_end("p02") + 0.05, 0.3, "rest")
    # one sneaky step... SQUEAK
    st, sq = T["step"], T["squeak"]
    expr(a, st - 0.1, 0.2, "scheming")
    a.to(st - 0.2, 0.25, "io", sit=0.0, crouch=0.35)
    a.to(st, sq - st, "io", x=505.0, lean=4.0, tiptoe=1.0, walk_amt=1.0)
    a.to(sq, 0.05, "o", walk_amt=0.0, squash=0.93)
    a.to(sq + 0.05, 0.25, "back", squash=1.0)
    expr(a, sq + 0.02, 0.08, "shock"); a.to(sq + 0.02, 0.08, "o", mouth_o=0.0, smile=-0.3, ear_perk=0.4, tiptoe=0.0, eye_size=1.12, pupil=0.45)
    a.to(sq + 0.05, 0.25, "back", glasses_dy=15.0, glasses_rot=-4.0)
    gl = T["glare"]
    a.to(gl + 0.3, 0.35, "io", look_x=1.0, lean=0.0, crouch=0.0, ear_perk=0.0)
    expr(a, gl + 0.3, 0.35, "nervous"); a.to(gl + 0.4, 0.4, "io", smile=0.5, sweat=1.0)
    # "Fashion is painful." - sits and pushes the shades back up his nose
    p4 = L["p04"]
    a.to(T["squeak2"] - 0.05, 0.1, "o", head_tilt=-5.0)
    expr(a, p4 - 0.1, 0.3, "smug"); a.to(p4 - 0.1, 0.3, "io", sweat=0.0, head_tilt=-6.0, lid=0.2, sit=1.0)
    arms(a, p4 + 0.05, 0.3, "glasses")
    a.to(p4 + 0.3, 0.25, "o", glasses_dy=0.0, glasses_rot=0.0, eye_size=1.0, pupil=1.0)
    arms(a, line_end("p04") + 0.1, 0.35, "rest"); a.to(line_end("p04") + 0.1, 0.35, "io", head_tilt=0.0)
    # watches Phoebe walk to the chair and climb
    a.to(T["walk"] + 0.2, 0.4, "io", look_x=-0.8, turn=0.2)
    # idea! scurries behind the chair
    mg = T["milo_go"]
    expr(a, mg - 0.15, 0.2, "excited")
    a.to(mg - 0.15, 0.2, "io", sit=0.0)
    a.to(mg, 0.16, "io", face=-1.0, look_x=1.0, turn=0.4)
    push_x = CH_X0 - PUSH_DX
    a.to(mg + 0.1, T["push"] - mg - 0.45, "io", x=push_x, y=930.0, walk_amt=1.0)
    a.to(T["push"] - 0.4, 0.15, "io", walk_amt=0.0)
    a.to(T["push"] - 0.32, 0.16, "io", face=1.0)
    arms(a, T["push"] - 0.25, 0.25, "push")                       # rears up, front paws on the chair
    expr(a, T["push"] - 0.25, 0.2, "scheming")
    p = T["push"]
    a.to(p - 0.05, 0.3, "io", lean=-6.0)                         # wind up
    r = T["roll"]
    a.to(r, 0.12, "o", lean=12.0)
    a.to(r, 0.35, "o", x=CHAIR.get("x", r + 0.35) - PUSH_DX)
    # drops back onto all fours, then gallops after the runaway chair
    expr(a, r + 0.3, 0.15, "shock")
    arms(a, r + 0.3, 0.2, "rest")
    a.to(r + 0.35, 0.3, "back", lean=0.0)
    a.to(r + 0.5, 0.2, "io", walk_amt=1.0, runarms=1.0)
    a.to(r + 0.45, T["bump"] - r - 0.45, "s", x=MILO_LEAP0[0], y=MILO_LEAP0[1])
    p6 = L["p06"]
    expr(a, p6 - 0.1, 0.2, "nervous"); a.to(p6 - 0.1, 0.2, "io", mouth=0.2, ear_perk=0.7)
    b = T["bump"]
    a.to(b - 0.05, 0.2, "io", walk_amt=0.0, runarms=0.0, lean=-10.0, squash=0.9, mouth=0.0)
    a.to(b + 0.15, 0.35, "back", lean=0.0, squash=1.0, ear_perk=0.0)
    expr(a, b, 0.12, "shock"); a.to(b, 0.12, "o", mouth_o=0.6)
    a.to(T["slide"], 0.3, "io", look_x=0.9, look_y=-0.6, turn=0.3)
    a.to(T["teeter"], 0.3, "io", tremble=0.6, sweat=1.0, crouch=0.3)
    # the leap (path handled procedurally in milo_state)
    tip = T["tip"]
    a.to(tip, 0.25, "o", tremble=0.0, sweat=0.0, mouth_o=0.0, crouch=0.0, leap=1.0,
         look_x=0.8, look_y=-0.4, mouth=0.75, smile=-0.4)
    a.set(T["glass_off"], sunglasses=0.0)
    cm = T["catchM"]
    a.set(cm, mouth_cookie=1.0)
    a.to(cm, 0.25, "o", mouth=0.3, cheeks=0.35, eye_size=1.2, pupil=0.9, smile=0.2)
    lm = T["landM"]
    a.to(lm - 0.12, 0.15, "o", squash=0.85, lean=0.0, leap=0.0)
    a.to(lm + 0.05, 0.35, "back", squash=1.0)
    a.to(T["turn"], 0.16, "io", face=-1.0, look_x=1.0, look_y=0.0, turn=0.35)
    a.to(T["turn"] + 0.15, 0.35, "io", sit=1.0)
    expr(a, T["stare"], 0.2, "neutral"); a.to(T["stare"], 0.2, "io", mouth=0.3, eye_size=1.12)
    for bt in (T["stare"] + 0.55, T["stare"] + 1.05):
        a.to(bt, 0.06, "o", eye_open=0.0); a.to(bt + 0.06, 0.08, "io", eye_open=1.0)
    # "I have many talents." (mouth full)
    p10 = L["p10"]
    expr(a, p10 - 0.15, 0.25, "smug"); a.to(p10 - 0.15, 0.25, "io", mouth=0.3, eye_size=1.0)
    pulse(a, p10 + 0.3, 0.12, 0.15, 0.15, brow_asym=(1.0, 0.0))
    pulse(a, p10 + 0.75, 0.12, 0.15, 0.15, brow_asym=(1.0, 0.0))
    # gulp
    sw = T["swallow"]
    a.to(sw - 0.18, 0.14, "o", cheeks=0.95, squash=1.05)
    a.set(sw + 0.02, mouth_cookie=0.0)
    a.to(sw, 0.1, "o", cheeks=0.0, squash=0.9, closed_eyes=1.0, mouth=0.0)
    a.to(sw + 0.12, 0.3, "back", squash=1.0)
    a.to(sw + 0.02, 0.2, "o", choc=1.0)
    a.to(sw + 0.45, 0.15, "io", closed_eyes=0.0)
    expr(a, sw + 0.45, 0.2, "happy")
    # ...realisation: flops down onto his belly
    rz = T["realize"]
    expr(a, rz, 0.45, "sad"); arms(a, rz, 0.5, "slump"); a.to(rz, 0.4, "io", talk_scale=0.55)
    a.to(rz, 0.6, "io", droop=1.0, sit=0.0, crouch=0.8, head_dy=10.0, tail_amp=0.0)
    a.to(word_time("p11", 7) - 0.1, 0.4, "io", tear=1.0)
    # the chair gives up
    cr = T["creak"]
    a.to(cr + 0.1, 0.3, "io", look_x=0.7, look_y=0.2, head_dy=0.0)
    co = T["collapse"]
    expr(a, co + 0.15, 0.1, "wince"); a.to(co + 0.15, 0.1, "o", squash=0.92, tear=0.0)
    a.to(co + 0.3, 0.3, "back", squash=1.0)
    ld = T["look_door"]
    expr(a, ld - 0.3, 0.3, "nervous")
    a.to(ld - 0.1, 0.3, "io", crouch=0.0, droop=0.0)
    a.to(ld, 0.18, "io", face=1.0, turn=0.5, look_x=0.9, look_y=-0.1, lean=0.0, sweat=1.0)
    return a


def phoebe_anim():
    a = Anim(**CH.DEFAULTS)
    a.defaults.update(CH.FACES["scheming"]); a.defaults.update(CH.ARMS["spy"])
    a.defaults.update(x=1520.0, y=925.0, scale=0.95, face=-1.0, turn=0.35, napkin=1.0, crouch=0.45, lean=-6.0,
                      on_chair=0.0, tail_amp=0.25)
    si = T["slide_in"] + 0.15
    a.to(si, 0.72, "o", x=800.0)
    a.to(si + 0.64, 0.2, "back", lean=0.0, crouch=0.15)
    a.to(si + 0.8, 0.16, "io", face=1.0)
    a.to(si + 0.82, 0.25, "back", af_a=86.0, af_e=14.0)
    f = T["face"]
    a.to(f + 0.05, 0.16, "io", face=-1.0); arms(a, f, 0.35, "rest"); a.to(f, 0.35, "io", crouch=0.0)
    a.to(f + 0.1, 0.45, "io", x=740.0)
    a.to(f + 0.1, 0.1, "io", walk_amt=1.0); a.to(f + 0.43, 0.12, "io", walk_amt=0.0)
    a.to(f + 0.1, 0.3, "io", look_x=1.0)
    a.to(f + 0.5, 0.3, "io", sit=1.0)                              # sits down for the briefing
    # briefing
    p1 = L["p01"]
    arms(a, p1 - 0.1, 0.3, "present")
    arms(a, word_time("p01", 4) - 0.15, 0.25, "finger_up", "back")
    arms(a, word_time("p01", 7) - 0.12, 0.2, "shush")
    a.to(word_time("p01", 7) - 0.12, 0.2, "io", lid=0.45, smile=0.0)
    arms(a, line_end("p01") + 0.4, 0.3, "rest")
    expr(a, line_end("p01") + 0.4, 0.3, "neutral")
    # SQUEAK -> slow, deadly glare
    sq = T["squeak"]
    a.to(sq + 0.02, 0.06, "o", ear_perk=0.9, eye_size=1.15, pupil=0.6)
    gl = T["glare"]
    expr(a, gl, 0.6, "angry"); a.to(gl, 0.6, "io", droop=0.6, lean=4.0, head_tilt=-4.0)
    # "Why does your collar sound like a rubber duck?!"
    p3 = L["p03"]
    arms(a, p3 - 0.1, 0.25, "shrug", "back"); a.to(p3 - 0.1, 0.25, "io", droop=0.2, lean=0.0, head_tilt=0.0)
    arms(a, word_time("p03", 7) - 0.15, 0.2, "point_fwd")
    arms(a, line_end("p03") + 0.2, 0.3, "cross")
    expr(a, line_end("p03") + 0.2, 0.3, "deadpan"); a.to(line_end("p03") + 0.2, 0.3, "io", lean=0.0, droop=0.0)
    # sigh... then off to the chair
    sg = T["sigh"]
    a.to(sg, 0.3, "io", closed_eyes=1.0, head_dy=8.0, head_tilt=-6.0, smile=-0.3, lid=0.0)
    a.to(sg + 0.35, 0.2, "io", head_tilt=6.0); a.to(sg + 0.55, 0.15, "io", head_tilt=0.0, closed_eyes=0.0, head_dy=0.0)
    wk = T["walk"]
    arms(a, wk - 0.1, 0.25, "rest"); expr(a, wk - 0.05, 0.25, "scheming")
    a.to(wk - 0.2, 0.2, "io", sit=0.0)
    a.to(wk - 0.05, 0.16, "io", face=-1.0)
    a.to(wk, T["climb"] - wk - 0.1, "io", x=PHOEBE_WALK_X, y=918.0, walk_amt=1.0)
    a.to(T["climb"] - 0.25, 0.15, "io", walk_amt=0.0)
    # hops up onto the chair and sits on the cushion
    cl = T["climb"]; oc = T["on_chair"]
    a.to(cl - 0.05, 0.18, "o", squash=0.82, crouch=0.35)
    a.to(cl + 0.12, 0.12, "o", squash=1.1, crouch=0.0, leap=0.8)
    hop_top = seat_h(CH_Y0) + 70
    a.to(cl + 0.12, 0.33, "o", bob=hop_top, x=PHOEBE_SEAT_X)
    a.to(cl + 0.45, oc - cl - 0.45, "i", bob=seat_h(CH_Y0), y=CH_Y0 + 1)
    a.to(oc - 0.15, 0.15, "io", leap=0.0)
    a.set(oc, on_chair=1.0, bob=0.0)
    a.to(oc, 0.06, "o", squash=0.85)
    a.to(oc + 0.06, 0.3, "back", squash=1.0)
    a.to(oc + 0.05, 0.25, "io", sit=1.0)
    a.to(oc + 0.25, 0.16, "io", face=1.0)
    arms(a, oc + 0.35, 0.3, "point_up", "back"); expr(a, oc + 0.35, 0.3, "smug")
    a.to(oc + 0.35, 0.3, "io", look_x=0.9, look_y=-0.4, lean=-4.0)
    # pushed! runaway chair
    r = T["roll"]
    arms(a, r, 0.12, "rest")
    expr(a, r, 0.1, "shock"); a.to(r, 0.15, "o", lean=-10.0, flail=1.0, look_y=0.0)
    p5 = L["p05"]
    expr(a, p5 - 0.05, 0.15, "angry"); a.to(p5 - 0.05, 0.15, "io", look_x=-0.9, turn=0.0)
    a.to(word_time("p05", 1) - 0.1, 0.2, "io", lean=-6.0, look_x=0.6, turn=0.35)
    b = T["bump"]
    a.to(b, 0.08, "o", lean=20.0, flail=0.0, beg=0.6, lift_f=1.0, lift_b=1.0, af_a=98.0, af_e=22.0, ab_a=106.0, ab_e=20.0)
    a.to(b + 0.1, 0.5, "el", lean=0.0)
    a.to(b + 0.45, 0.35, "io", beg=0.0, lift_f=0.0, lift_b=0.0, af_a=10.0, af_e=0.0, ab_a=10.0, ab_e=0.0)
    expr(a, b, 0.1, "shock"); a.to(b, 0.1, "o", mouth_o=0.6)
    a.to(T["slide"], 0.3, "io", look_x=0.9, look_y=0.1)
    a.to(T["teeter"], 0.3, "io", tremble=0.5, sweat=1.0)
    # the dive (path handled procedurally in phoebe_state)
    tip = T["tip"]
    a.set(T["leapP"], on_chair=0.0)
    a.to(tip, 0.25, "o", tremble=0.0, sweat=0.0, mouth_o=0.0, sit=0.0, leap=1.0, lean=0.0,
         look_x=1.0, look_y=0.2, brow_ang=0.8, brow_y=0.0, lid=0.15, smile=-0.3, pupil=0.9, eye_size=1.1)
    cp = T["catchP"]
    a.to(cp + 0.1, 1.3, "io", leap=0.0, lift_f=1.0, af_a=78.0, af_e=24.0, lean=0.0)   # balances the plate like a waiter
    lp = T["landP"]
    a.to(lp - 0.05, 0.1, "o", squash=0.86)
    a.to(lp + 0.05, 0.35, "back", squash=1.0)
    a.to(lp, 0.3, "io", sit=1.0)
    expr(a, lp + 0.1, 0.3, "smug")
    expr(a, T["landM"], 0.15, "neutral"); a.to(T["landM"], 0.2, "io", look_x=1.0, look_y=0.0, eye_size=1.1)
    for bt in (T["stare"] + 0.5, T["stare"] + 1.0):
        a.to(bt, 0.06, "o", eye_open=0.0); a.to(bt + 0.06, 0.08, "io", eye_open=1.0)
    # "You caught the cookie?"
    p9 = L["p09"]
    expr(a, p9 - 0.1, 0.25, "excited"); a.to(p9 - 0.1, 0.25, "io", eye_size=1.18, smile=0.2, mouth=0.15)
    expr(a, line_end("p09") + 0.3, 0.3, "neutral")
    expr(a, T["realize"], 0.4, "deadpan")
    cr = T["creak"]
    a.to(cr + 0.1, 0.3, "io", look_x=-0.9, turn=0.1)
    co = T["collapse"]
    expr(a, co + 0.15, 0.1, "wince"); a.to(co + 0.15, 0.1, "o", squash=0.92)
    a.to(co + 0.3, 0.3, "back", squash=1.0)
    ld = T["look_door"]
    expr(a, ld - 0.2, 0.3, "nervous")
    a.to(ld + 0.1, 0.3, "io", look_x=1.0, look_y=-0.1, turn=0.5, sweat=1.0)
    return a


MILO_A = milo_anim()
PHOEBE_A = phoebe_anim()

# =================================================================== the dive, the plate and the cookies
TAU = lambda t: TW(t)
TAU_TIP = TW(T["tip"])

def plate_phys(dtau):
    return (PLATE_EDGE[0] + 90 * dtau, PLATE_EDGE[1] - 70 * dtau + 0.5 * 1300 * dtau * dtau, -8 - 45 * dtau)

def arc(u, a, b, h):
    return lerp(a, b, u) + 4 * h * u * (1 - u)

def _phoebe_raw(t):
    return S.char_state("phoebe", PHOEBE_A, t, PHOEBE_LINES, tw=TW, persp=False)

# solve where Phoebe must be so that her paw meets the falling plate
_TC = TW(T["catchP"]) - TAU_TIP
_PC = plate_phys(_TC)
_YC = 890.0
_s = _phoebe_raw(T["catchP"]); _s.update(x=0.0, y=_YC, bob=0.0, scale=0.95 * K.persp(_YC), squash=1.0)
_px, _py = S.paw_world(_s, "phoebe")
PHOEBE_CATCH = (_PC[0] - HOLD_OFF[0] * _s["scale"] - _px, _YC, _YC + (_py - _YC) - (_PC[1] - HOLD_OFF[1] * _s["scale"]))
_PHOEBE_START = (CH_X1 + PHOEBE_SEAT_DX * chair_sc(CH_Y1), CH_Y1 + 1, seat_h(CH_Y1))

def phoebe_state(t):
    s = _phoebe_raw(t)
    if s["on_chair"] > 0.5 and t < T["leapP"]:
        ch = chair_state(t)
        s["x"] = ch["x"] + s["face"] * PHOEBE_SEAT_DX * ch["sc"]; s["y"] = ch["y"] + 1
        s["bob"] += seat_h(ch["y"])
        s["lean"] += ch["tilt"]
    elif T["leapP"] <= t < T["landP"] + 0.001:
        ta, tc, tl = TW(T["leapP"]), TW(T["catchP"]), TW(T["landP"])
        tau = TW(t)
        if tau < tc:
            u = (tau - ta) / (tc - ta)
            s["x"] = lerp(_PHOEBE_START[0], PHOEBE_CATCH[0], u); s["y"] = lerp(_PHOEBE_START[1], PHOEBE_CATCH[1], u)
            s["bob"] = arc(u, _PHOEBE_START[2], PHOEBE_CATCH[2], 45)
        else:
            u = (tau - tc) / (tl - tc)
            s["x"] = lerp(PHOEBE_CATCH[0], PHOEBE_LAND[0], u); s["y"] = lerp(PHOEBE_CATCH[1], PHOEBE_LAND[1], u)
            s["bob"] = PHOEBE_CATCH[2] * (1 - u * u) + 30 * u * (1 - u)
    elif t >= T["landP"]:
        s["x"], s["y"] = PHOEBE_LAND
    s["scale"] *= K.persp(s["y"])
    return s

def milo_state(t):
    s = S.char_state("milo", MILO_A, t, MILO_LINES, tw=TW, persp=False)
    if T["leapM"] <= t < T["landM"]:
        ta, tl = TW(T["leapM"]), TW(T["landM"])
        u = (TW(t) - ta) / (tl - ta)
        s["x"] = lerp(MILO_LEAP0[0], MILO_LAND[0], u); s["y"] = lerp(MILO_LEAP0[1], MILO_LAND[1], u)
        s["bob"] += 4 * 410 * u * (1 - u)
        s["lean"] += (u - 0.45) * 34          # nose up on take-off, nose down for the landing
    elif t >= T["landM"]:
        s["x"], s["y"] = MILO_LAND
    s["scale"] *= K.persp(s["y"])
    return s

def plate_state(t):
    """Returns (x, y, rot_deg, mode) where mode is table / air / held."""
    x0, y0 = K.TABLE_X, K.PLATE_Y
    if t < T["slide"]:
        j = window(t, T["bump"], T["bump"] + 0.5, 0.03, 0.3)
        return x0 + math.sin(t * 57) * 4 * j, y0 - abs(math.sin(t * 43)) * 5 * j, 0.0, "table"
    if t < T["teeter"]:
        u = ease_out((t - T["slide"]) / 0.8)
        return lerp(x0, PLATE_EDGE[0], u), lerp(y0, PLATE_EDGE[1], u), math.sin(t * 40) * 1.5 * (1 - u), "table"
    if t < T["tip"]:
        u = (t - T["teeter"]) / (T["tip"] - T["teeter"])
        rot = math.sin(u * math.pi * 2 * 3.2) * (3 + 7 * u)
        return PLATE_EDGE[0] + rot * 0.4, PLATE_EDGE[1] + abs(rot) * 0.2, rot, "table"
    if t < T["catchP"]:
        dt = TW(t) - TAU_TIP
        x, y, r = plate_phys(dt)
        return x, y, r, "air"
    s = phoebe_state(t)
    px, py = S.paw_world(s, "phoebe")
    rc = plate_phys(_TC)[2]
    k = smooth((TW(t) - TW(T["catchP"])) / 0.22)
    return px + HOLD_OFF[0] * s["scale"] * s["face"], py + HOLD_OFF[1] * s["scale"], lerp(rc, 0.0, k), "held"

# cookies: 12 on the plate; #11 flies into Milo's mouth, the rest rain back onto the plate (messily)
_rnd = random.Random(21)
COOK_V = [(_rnd.uniform(30, 170), _rnd.uniform(-190, -70)) for _ in range(12)]
MESSY = [(-84, -18), (-42, -22), (-2, -16), (40, -24), (82, -17), (-60, -56), (-20, -60), (22, -54), (62, -58), (-36, -92), (10, -96)]
MESSY = [(x + _rnd.uniform(-5, 5), y + _rnd.uniform(-4, 4) - 6, _rnd.uniform(-0.8, 0.8)) for (x, y) in MESSY]

def rot_pt(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)

def _flying_start():
    px, py, pr = plate_phys(0.03)
    ox, oy = K.COOKIE_LAYOUT[11]
    rx, ry = rot_pt(ox, oy, pr)
    return px + rx, py + ry

_FC0 = _flying_start()
_ms = milo_state(T["catchM"]); _FC1 = S.mouth_world(_ms, "milo")

def cookies_state(t):
    """List of (x, y, rot, seed) for cookies drawn with the plate + the flying one separately."""
    px, py, prot, mode = plate_state(t)
    out = []
    n = 12 if t < T["tip"] else 11
    if mode == "table":
        for i in range(n):
            ox, oy = K.COOKIE_LAYOUT[i]
            j = window(t, T["bump"], T["bump"] + 0.5, 0.03, 0.3) * math.sin(t * 50 + i * 1.9) * 3
            rx, ry = rot_pt(ox + j, oy - abs(j), prot)
            out.append((px + rx, py + ry, (i * 0.7) % 1 - 0.5 + math.radians(prot), i + 1))
        return out
    dtau = TW(t) - TAU_TIP
    tc = TW(T["catchP"]) - TAU_TIP
    for i in range(11):
        ox, oy = K.COOKIE_LAYOUT[i]
        d0 = 0.02 + i * 0.012
        dd = max(0.0, min(dtau, tc) - d0)
        vx, vy = COOK_V[i]
        air_x, air_y = rot_pt(ox, oy, plate_phys(min(dtau, tc))[2])
        air_x += vx * dd; air_y += vy * dd
        spin = (i * 0.7) % 1 - 0.5 + dd * (2 + i % 3)
        if dtau <= tc:
            rx, ry = rot_pt(air_x, air_y, 0) if mode == "air" else (air_x, air_y)
            out.append((px + rx, py + ry, spin, i + 1))
        else:
            k = smooth((dtau - tc) / 0.3 - i * 0.04)
            mx, my, mr = MESSY[i]
            rx, ry = rot_pt(mx, my, prot)
            out.append((px + lerp(air_x, rx, k), py + lerp(air_y, ry, k), lerp(spin, mr, k), i + 1))
    return out

def flying_cookie(t):
    if not (T["tip"] <= t < T["catchM"]): return None
    a, b = TW(T["tip"]) + 0.03, TW(T["catchM"])
    u = clamp((TW(t) - a) / (b - a))
    cx, cy = (_FC0[0] + _FC1[0]) / 2, min(_FC0[1], _FC1[1]) - 230
    x = (1 - u) ** 2 * _FC0[0] + 2 * u * (1 - u) * cx + u * u * _FC1[0]
    y = (1 - u) ** 2 * _FC0[1] + 2 * u * (1 - u) * cy + u * u * _FC1[1]
    return x, y, u * 7.0

def glasses_state(t):
    if t < T["glass_off"]: return None
    ms0 = milo_state(T["glass_off"])
    hx, hy = S.head_world(ms0, "milo")
    g0 = (hx + 18 * ms0["scale"], hy - 6 * ms0["scale"])
    if t >= T["glass_land"]:
        return GLASS_FLOOR[0], GLASS_FLOOR[1], 0.15, 0.62
    a, b = TW(T["glass_off"]), TW(T["glass_land"])
    u = clamp((TW(t) - a) / (b - a))
    cx, cy = (g0[0] + GLASS_FLOOR[0]) / 2 - 60, min(g0[1], GLASS_FLOOR[1]) - 260
    x = (1 - u) ** 2 * g0[0] + 2 * u * (1 - u) * cx + u * u * GLASS_FLOOR[0]
    y = (1 - u) ** 2 * g0[1] + 2 * u * (1 - u) * cy + u * u * GLASS_FLOOR[1]
    return x, y, u * 3 * math.tau + 0.15 * u, lerp(0.9, 0.62, u)

def wheel_state(t):
    t0 = T["collapse"] + 0.3
    if t < t0: return None
    sc = chair_sc(CH_Y1)
    u = smooth((t - t0) / 2.4)
    x = CH_X1 + 50 * sc - 1000 * u
    return x, CH_Y1 + 2, sc, -(1000 * u) / (11 * sc)

# =================================================================== camera
def camera_anim():
    a = Anim(cx=900.0, cy=600.0, z=1.05, shake=0.0)
    a.to(T["kitchen"], 1.8, "s", cx=640.0, cy=690.0, z=1.25)
    st = T["stamp"]
    a.to(st, 0.08, "o", z=1.34, shake=0.7); a.to(st + 0.1, 0.7, "io", z=1.28, shake=0.0)
    a.to(L["p01"] - 0.3, 0.9, "io", cx=700.0, cy=690.0, z=1.65)
    a.to(L["p02"] - 0.2, 0.6, "io", cx=605.0, cy=700.0, z=1.5)
    sq = T["squeak"]
    a.to(sq, 0.12, "o", cx=512.0, cy=790.0, z=2.6)
    a.to(T["glare"] + 0.25, 0.5, "io", cx=610.0, cy=700.0, z=1.5)
    a.to(L["p03"] - 0.1, 0.5, "io", cx=660.0, cy=700.0, z=1.6)
    a.to(L["p04"] - 0.1, 0.5, "io", cx=560.0, cy=700.0, z=1.65)
    a.to(T["walk"], 1.6, "io", cx=420.0, cy=700.0, z=1.4)
    a.to(T["climb"], 0.8, "io", cx=360.0, cy=680.0, z=1.42)
    a.to(T["milo_go"] + 0.3, 1.0, "io", cx=320.0, cy=690.0, z=1.35)
    r, b = T["roll"], T["bump"]
    a.to(r, b - r, "s", cx=840.0, cy=670.0, z=1.3)
    a.to(b, 0.05, "o", shake=1.0); a.to(b + 0.1, 0.6, "io", shake=0.0)
    a.to(T["slide"] - 0.05, 0.55, "io", cx=975.0, cy=600.0, z=1.75)
    a.to(T["tip"] - 0.1, 0.9, "io", cx=980.0, cy=640.0, z=1.42)
    a.to(T["tip"] + 0.8, T["slow1"] - T["tip"] - 0.8, "s", cx=1030.0, cy=650.0, z=1.48)
    a.to(T["landM"] - 0.1, 0.6, "io", cx=1050.0, cy=700.0, z=1.4)
    a.to(L["p09"] - 0.2, 0.5, "io", cx=960.0, cy=700.0, z=1.55)
    a.to(L["p10"] - 0.2, 0.5, "io", cx=1160.0, cy=700.0, z=1.6)
    a.to(T["realize"] + 0.2, 1.2, "io", cx=1230.0, cy=690.0, z=1.85)
    a.to(T["creak"], 0.7, "io", cx=1000.0, cy=690.0, z=1.35)
    co = T["collapse"]
    a.to(co + 0.25, 0.05, "o", shake=0.7); a.to(co + 0.35, 0.6, "io", shake=0.0)
    return a

CAM = camera_anim()

# =================================================================== effects
def stamp(c, t):
    t0 = T["stamp"]; t1 = T["face"] + 0.3
    if not (t0 <= t < t1): return
    u = t - t0
    sc = lerp(2.4, 1.0, ease_out(clamp(u / 0.12)))
    a = smooth(u / 0.05) * (1 - smooth((t - (t1 - 0.3)) / 0.3))
    c.save(); c.translate(W / 2, 250); c.rotate(-7); c.scale(sc, sc)
    red = "#d43a3a"
    c.drawPath(rrect(-470, -105, 940, 210, 26), stroke(red, 14, a * 0.9))
    c.drawPath(rrect(-450, -86, 900, 172, 18), stroke(red, 4, a * 0.7))
    draw_text(c, "TOP SECRET", 0, -40, font("title", 40), fc=red, a=a * 0.85)
    draw_text(c, "OPERATION COOKIE", 0, 62, font("title", 108), fc=red, a=a * 0.92)
    rnd = random.Random(4)
    for i in range(70):   # ink speckle holes for a rubber-stamp look
        x = rnd.uniform(-460, 460); y = rnd.uniform(-95, 95)
        c.drawCircle(x, y, rnd.uniform(1.5, 5), fill("#fbe8c4", 0.55 * a))
    c.restore()

def motion_streaks(c, pts, a, col="#ffffff", w=6):
    if a <= 0.01 or len(pts) < 2: return
    c.drawPath(curve(pts), stroke(col, w, a))

def slowmo_fx(c, t):
    a = window(t, T["slow0"], T["slow1"], 0.3, 0.3)
    if a <= 0: return
    img = S.cached_full("slowmo_vig", lambda cc: cc.drawRect(skia.Rect(0, 0, W, H), skia.Paint(Shader=rad_grad(W / 2, H / 2, W * 0.62, [C("#203060", 0), C("#203060", 0), C("#101830", 0.55)], [0, 0.5, 1]))))
    c.drawImage(img, 0, 0, skia.SamplingOptions(), skia.Paint(Alphaf=a))
    S.letterbox(c, a)

# =================================================================== frame
def draw_world(c, t, cam):
    S.draw_static_bg(c, cam)
    c.save(); S.apply_camera(c, cam)
    b = T["bump"]
    rattle = window(t, b, b + 0.9, 0.04, 0.6)
    K.shelf_items(c, t, rattle)
    K.clock_hands(c, t)
    swing = math.sin((t - b) * 5.5) * 0.05 * math.exp(-(t - b) * 1.1) if t > b else 0.0
    K.lamp(c, t, swing)
    S.dust_motes(c, TW(t))
    ms, ps = milo_state(t), phoebe_state(t)
    px, py, prot, pmode = plate_state(t)
    cookies = cookies_state(t)
    def draw_plate():
        if pmode == "table":
            c.drawOval(skia.Rect.MakeLTRB(px - 135, py - 26, px + 135, py + 34), skia.Paint(AntiAlias=True, Shader=rad_grad(px, py + 4, 140, [C("#7a2020", 0.22), C("#7a2020", 0)])))
        K.plate_free(c, px, py, prot)
        for (x, y, r, seed) in cookies:
            K.cookie_at(c, x, y, r, seed)
    if pmode == "table":
        draw_plate()
        if t < T["tip"]: K.steam(c, TW(t), 1.0, px, py - 150)
    g = glasses_state(t)
    if g and t >= T["glass_land"]:
        K.glasses_obj(c, g[0], g[1], g[3], g[2])
    ch = chair_state(t)
    items = [("chair", ch["y"]), ("phoebe", ps["y"]), ("milo", ms["y"]), ("plant", K.PLANT_Y)]
    wh = wheel_state(t)
    if wh: items.append(("wheel", wh[1]))
    slow = window(t, T["slow0"], T["slow1"], 0.3, 0.3)
    for name, _ in sorted(items, key=lambda it: it[1]):
        if name == "chair":
            K.chair(c, ch["x"], ch["y"], ch["sc"], ch["tilt"], ch["wheel"], ch["collapse"], ch["lost"])
            if T["roll"] < t < T["bump"]:
                for k in range(4):
                    y = ch["y"] - (40 + k * 45) * ch["sc"]
                    c.drawLine(ch["x"] - 110 * ch["sc"] - 40 - k * 10, y, ch["x"] - 110 * ch["sc"] - 160 - k * 25, y, stroke("#ffffff", 5, 0.5))
        elif name == "phoebe":
            if slow > 0 and T["leapP"] < t < T["landP"]:
                trail = [S.head_world(phoebe_state(t - k * 0.12), "phoebe") for k in range(5)]
                motion_streaks(c, trail, 0.35 * slow, w=10)
            CH.draw_phoebe(c, ps)
        elif name == "milo":
            if ms["x"] < -150: continue
            if slow > 0 and T["leapM"] < t < T["landM"]:
                trail = [S.head_world(milo_state(t - k * 0.12), "milo") for k in range(5)]
                motion_streaks(c, trail, 0.35 * slow, w=10)
            CH.draw_milo(c, ms)
        elif name == "plant":
            K.plant(c, t, 0.0, x=PLANT_X2)
        elif name == "wheel":
            K.wheel_obj(c, wh[0], wh[1] - 11 * wh[2], wh[2], wh[3])
    if pmode != "table":
        if slow > 0 and pmode == "air":
            trail = [plate_state(t - k * 0.1)[:2] for k in range(5)]
            motion_streaks(c, trail, 0.3 * slow, w=8)
        draw_plate()
    fc = flying_cookie(t)
    if fc:
        K.cookie_at(c, fc[0], fc[1], fc[2], 12, r=24)
    if g and t < T["glass_land"]:
        K.glasses_obj(c, g[0], g[1], g[3], g[2])
    # sparkle on the shades
    for t0 in (L["p02"] + 0.1, L["p04"] + 0.3):
        if t0 <= t < t0 + 0.5:
            hx, hy = S.head_world(ms, "milo")
            u = (t - t0) / 0.5
            sparkle(c, hx + 34 * ms["scale"] * ms["face"], hy - 22 * ms["scale"], 26 * math.sin(u * math.pi), a=1, rot=u * 2)
    # onomatopoeia
    mh = S.head_world(ms, "milo"); ph = S.head_world(ps, "phoebe")
    S.onomatopoeia(c, t, "SQUEAK!", ms["x"] + 175, ms["y"] - 105, T["squeak"], dur=0.8, size=44, col="#ffe066", rot=-8)
    S.onomatopoeia(c, t, "squeak", ms["x"] + 140, ms["y"] - 110, T["squeak2"], dur=0.6, size=26, col="#ffe066", rot=10)
    S.onomatopoeia(c, t, "BONK!", CH_X1 + 70, 640, T["bump"], dur=0.8, size=56, col="#ff9f43", rot=-10)
    S.onomatopoeia(c, t, "CHOMP!", mh[0] + 100, mh[1] - 40, T["catchM"] + 0.05, dur=1.6, size=46, col="#ffd166", rot=8)
    S.onomatopoeia(c, t, "gulp!", mh[0] + 110, mh[1] + 50, T["swallow"], dur=0.9, size=40, rot=10)
    S.onomatopoeia(c, t, "CRASH!", CH_X1, 700, T["collapse"] + 0.2, dur=1.0, size=64, col="#ff9f43", rot=-6)
    S.onomatopoeia(c, t, "sigh...", ph[0] + 80, ph[1] - 60, T["sigh"] + 0.1, dur=1.0, size=30, col="#ffffff", rot=-5)
    c.restore()
    return ms, ps


def render(c, t):
    c.clear(skia.ColorBLACK)
    if t < T["kitchen"]:
        S.title_card(c, t, "PART 2:  OPERATION COOKIE", {"sunglasses": 1.0}, {"napkin": 1.0}); return
    if t >= T["end_card"]:
        S.end_card(c, t, T["end_card"], T["end"], "Next time:  THE COOKIE CRIME SCENE"); return
    cam = S.camera(CAM, t)
    ms, ps = draw_world(c, t, cam)
    c.drawImage(S.vignette_image(), 0, 0)
    slowmo_fx(c, t)
    stamp(c, t)
    S.speed_lines(c, t, T["slide_in"], 0.7)
    if t < T["title_end"]:
        r = ease_in((t - T["kitchen"]) / (T["title_end"] - T["kitchen"])) * 1250
        c.save(); p = skia.Path(); p.addCircle(W / 2, H / 2, r)
        c.clipPath(p, skia.ClipOp.kDifference, True)
        S.title_card(c, t, "PART 2:  OPERATION COOKIE", {"sunglasses": 1.0}, {"napkin": 1.0})
        c.restore()
        c.drawCircle(W / 2, H / 2, r, stroke("#5a2a1a", 10))
    io = T["iris_out"]
    if t >= io:
        a1 = S.head_world(ms, "milo"); a2 = S.head_world(ps, "phoebe")
        sx, sy = S.world_to_screen(cam, (a1[0] + a2[0]) / 2, (a1[1] + a2[1]) / 2 + 30)
        u = t - io
        if u < 0.8: r = lerp(1300, 300, ease_in_out(u / 0.8))
        elif u < 1.25: r = 300
        else: r = lerp(300, 0, ease_in(clamp((u - 1.25) / 0.3)))
        S.iris_overlay(c, t, sx, sy, r)


if __name__ == "__main__":
    out = sys.argv[1]
    times = [float(x) for x in sys.argv[2:]]
    surf = skia.Surface(W, H); c = surf.getCanvas()
    import time as _t
    for tt in times:
        t0 = _t.time(); render(c, tt); dt = _t.time() - t0
        surf.makeImageSnapshot().save(out.replace("#", "%06.2f" % tt), skia.kPNG)
        print("t=%.2f  %.0f ms" % (tt, dt * 1000), flush=True)
    print("PHOEBE_CATCH", [round(v, 1) for v in PHOEBE_CATCH], "FC1", [round(v, 1) for v in _FC1])
