"""Milo the puppy and Pip the kitten: procedural vector rigs drawn with skia.

Coordinates are local to the character: origin at the feet, +x is the direction the character faces,
y grows downwards (so the head is at negative y). Scale 1 = about 300 px tall.
"""
import math
import skia
from common import clamp, lerp, smooth
from gfx import C, mix, fill, stroke, draw, oval, circle, rrect, poly, blob, curve, limb, sparkle, star, rad_grad

DEFAULTS = dict(
    x=0.0, y=0.0, scale=1.0, face=1.0, lean=0.0, squash=1.0, bob=0.0, crouch=0.0, alpha=1.0,
    head_tilt=0.0, head_dx=0.0, head_dy=0.0, turn=0.35,
    eye_open=1.0, lid=0.0, lid_ang=0.0, look_x=0.4, look_y=0.0, pupil=1.0, eye_size=1.0, sparkle=0.0,
    happy_eyes=0.0, closed_eyes=0.0,
    brow_y=0.0, brow_ang=0.0, brow_asym=0.0,
    mouth=0.0, smile=0.4, mouth_w=0.5, mouth_o=0.0, talk=0.0, talk_w=0.5,
    ab_a=-10.0, ab_e=0.0, af_a=10.0, af_e=0.0, paw_f="paw", paw_b="paw", cross=0.0,
    walk=0.0, walk_amt=0.0, tiptoe=0.0,
    tail=0.0, tail_amp=0.0, tail_speed=8.0,
    ear_perk=0.0, ear_swing=0.0,
    blush=0.0, sweat=0.0, freeze=0.0, tremble=0.0, sniff=0.0, nose_up=0.0,
    shock=0.0, arm_over=0.0,
    sunglasses=0.0, glasses_dy=0.0, glasses_rot=0.0, napkin=0.0, mouth_cookie=0.0, cheeks=0.0, choc=0.0, tear=0.0,
    droop=0.0, flail=0.0, scramble=0.0,
)

FREEZE_TINT = "#a9bfdc"


class Painter:
    """Colour helper applying the 'freeze' tint."""
    def __init__(self, s):
        self.f = s["freeze"] * 0.6
        self.a = s["alpha"]
    def col(self, h):
        return mix(h, FREEZE_TINT, self.f) if self.f > 0 else h
    def fill(self, h, a=1.0):
        return fill(self.col(h), a * self.a)
    def stroke(self, h, w, a=1.0):
        return stroke(self.col(h), w, a * self.a)
    def draw(self, c, path, fc=None, oc=None, ow=5):
        if fc: c.drawPath(path, self.fill(fc))
        if oc and ow: c.drawPath(path, self.stroke(oc, ow))
    def limb(self, c, pts, w, fc, oc, ow=5):
        path = curve(pts) if len(pts) > 2 else blob(pts, close=False)
        c.drawPath(path, self.stroke(oc, w + ow * 2))
        c.drawPath(path, self.stroke(fc, w))


def shade(c, P, path, color, dx, dy, a=1.0):
    """Shadow crescent: inside path but outside path shifted towards the light."""
    c.save()
    c.clipPath(path, doAntiAlias=True)
    sp = skia.Path(path); sp.offset(dx, dy)
    c.clipPath(sp, skia.ClipOp.kDifference, True)
    c.drawPaint(P.fill(color, a))
    c.restore()


def ellipse_pts(cx, cy, rx, ry, n=16, jitter=None):
    pts = []
    for i in range(n):
        a = i / n * math.tau
        k = jitter(a) if jitter else 1.0
        pts.append((cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k))
    return pts


def dirv(theta_deg):
    t = math.radians(theta_deg)
    return math.sin(t), math.cos(t)


def arm_points(sx, sy, a, e, l1=34, l2=32):
    d1 = dirv(a); d2 = dirv(a + e)
    ex, ey = sx + d1[0] * l1, sy + d1[1] * l1
    px, py = ex + d2[0] * l2, ey + d2[1] * l2
    return (sx, sy), (ex, ey), (px, py), d2


def draw_arm(c, P, sx, sy, a, e, paw, fur, ol, ow, w=17, pawr=11.5):
    s, el, p, d2 = arm_points(sx, sy, a, e)
    P.limb(c, [s, el, p], w, fur, ol, ow)
    if paw == "point":
        fx, fy = p[0] + d2[0] * 14, p[1] + d2[1] * 14
        P.limb(c, [p, (fx, fy)], 8, fur, ol, ow * 0.8)
    P.draw(c, circle(p[0], p[1], pawr), fur, ol, ow)
    if paw in ("paw", "point"):
        # little toe lines
        for k in (-1, 1):
            ang = math.atan2(d2[1], d2[0]) + k * 0.45
            c.drawLine(p[0] + math.cos(ang) * pawr * 0.35, p[1] + math.sin(ang) * pawr * 0.35,
                       p[0] + math.cos(ang) * pawr * 0.95, p[1] + math.sin(ang) * pawr * 0.95, P.stroke(ol, 2.2, 0.6))


def draw_crossed_arms(c, P, fur, ol, ow, y=-118, w=17):
    # back forearm first, then front one on top
    P.limb(c, [(-40, -132), (-30, y + 8), (26, y + 2)], w, fur, ol, ow)
    P.draw(c, circle(30, y + 2, 11.5), fur, ol, ow)
    P.limb(c, [(40, -132), (34, y + 14), (-24, y - 6)], w, fur, ol, ow)
    P.draw(c, circle(-28, y - 6, 11.5), fur, ol, ow)


# ------------------------------------------------------------------ eyes / mouth
def draw_eye(c, P, cx, cy, rx, ry, s, side, cat=False, ol="#000", lidcol="#fff", iris="#6b3e26"):
    happy = s["happy_eyes"]; closed = s["closed_eyes"]
    if happy > 0.5:
        p = skia.Path(); p.moveTo(cx - rx * 0.9, cy + ry * 0.25)
        p.quadTo(cx, cy - ry * 0.9, cx + rx * 0.9, cy + ry * 0.25)
        c.drawPath(p, P.stroke(ol, 6.5)); return
    if closed > 0.5:
        p = skia.Path(); p.moveTo(cx - rx * 0.9, cy - ry * 0.05)
        p.quadTo(cx, cy + ry * 0.55, cx + rx * 0.9, cy - ry * 0.05)
        c.drawPath(p, P.stroke(ol, 5.5))
        if cat:  # lash
            c.drawLine(cx + side * rx * 0.85, cy - ry * 0.05, cx + side * rx * 1.15, cy - ry * 0.3, P.stroke(ol, 4))
        return
    ey = oval(cx, cy, rx, ry)
    c.drawPath(ey, P.fill("#ffffff"))
    c.save(); c.clipPath(ey, doAntiAlias=True)
    lx = s["look_x"] * rx * 0.38; ly = s["look_y"] * ry * 0.32
    tremble = s["tremble"]
    if tremble or s["sparkle"] > 0.3:
        lx += math.sin(s["_t"] * 70 + side) * 1.2 * (tremble + s["sparkle"] * 0.6)
    pc = s["pupil"]
    spk = s["sparkle"]
    if cat:
        ir = rx * 0.74 * (0.75 + 0.25 * pc) * (1 + spk * 0.12)
        c.drawCircle(cx + lx, cy + ly, ir, P.fill(iris))
        c.drawCircle(cx + lx, cy + ly + ir * 0.35, ir * 0.7, P.fill(mix(iris, "#e9ffb0", 0.35), 0.6))
        prx = rx * 0.24 * pc * (1 + spk * 0.9); pry = ry * 0.5 * min(1.25, pc) * (1 + spk * 0.2)
        c.drawPath(oval(cx + lx, cy + ly, prx, pry), P.fill("#1e1a24"))
    else:
        ir = rx * 0.8 * (0.6 + 0.4 * pc) * (1 + spk * 0.12)
        c.drawCircle(cx + lx, cy + ly, ir, P.fill(iris))
        c.drawCircle(cx + lx, cy + ly + ir * 0.3, ir * 0.72, P.fill(mix(iris, "#d9a066", 0.45), 0.55))
        c.drawCircle(cx + lx, cy + ly, ir * 0.6 * min(1.2, pc) * (1 + spk * 0.25), P.fill("#1b1311"))
    # highlights
    hr = rx * (0.3 + spk * 0.12)
    c.drawCircle(cx + lx + rx * 0.28, cy + ly - ry * 0.3, hr, P.fill("#ffffff"))
    c.drawCircle(cx + lx - rx * 0.3, cy + ly + ry * 0.28, hr * 0.45, P.fill("#ffffff"))
    if spk > 0.05:
        tw = 0.75 + 0.25 * math.sin(s["_t"] * 7 + side)
        sparkle(c, cx + lx - rx * 0.32, cy + ly + ry * 0.18, rx * 0.36 * spk * tw, a=spk, rot=0.0)
        c.drawCircle(cx + lx + rx * 0.05, cy + ly + ry * 0.42, hr * 0.3 * spk, P.fill("#ffffff"))
        # wobbly tear-shine at the bottom
        wob = math.sin(s["_t"] * 9) * 1.5
        c.drawPath(curve([(cx - rx * 0.7, cy + ry * 0.55 + wob), (cx, cy + ry * 0.72 - wob), (cx + rx * 0.7, cy + ry * 0.55 + wob)]),
                   P.stroke("#cfefff", 3.2, 0.9 * spk))
    # lids
    lid = clamp(max(s["lid"], 1 - s["eye_open"]))
    if lid > 0.01:
        yl = cy - ry + 2 * ry * lid
        slope = s["lid_ang"] * side * 0.45
        y_out = yl - slope * rx; y_in = yl + slope * rx
        xo, xi = cx + side * rx * 1.2, cx - side * rx * 1.2
        lp = poly([(xo, cy - ry * 1.5), (xi, cy - ry * 1.5), (xi, y_in), (xo, y_out)])
        c.drawPath(lp, P.fill(lidcol))
        c.drawLine(xo, y_out, xi, y_in, P.stroke(ol, 4.5))
    c.restore()
    c.drawPath(ey, P.stroke(ol, 4.2))
    if cat:  # lashes at the outer corner
        a = 1 - lid * 0.6
        c.drawLine(cx + side * rx * 0.82, cy - ry * 0.55 * a, cx + side * rx * 1.2, cy - ry * 0.85 * a, P.stroke(ol, 4))
        c.drawLine(cx + side * rx * 0.95, cy - ry * 0.25 * a, cx + side * rx * 1.32, cy - ry * 0.42 * a, P.stroke(ol, 4))


def mouth_path(mx, my, s, cat=False):
    o = clamp(max(s["mouth"], s["talk"]), 0, 1.15)
    sm = s["smile"]
    hw = (15 + 10 * s["mouth_w"] + 5 * o) * (0.8 if cat else 1.0)
    if s["talk"] > 0.01: hw *= 0.85 + 0.3 * s["talk_w"]
    corner_y = my - 7 * sm
    return o, hw, corner_y


def draw_mouth(c, P, mx, my, s, ol, cat=False):
    o, hw, cy_ = mouth_path(mx, my, s, cat)
    sm = s["smile"]
    if s["mouth_o"] > 0.3:     # little 'o' mouth (shock / ooh)
        r = 6 + 10 * s["mouth_o"] * (1 + o * 0.4)
        p = oval(mx, my + r * 0.7, r * 0.75, r)
        c.drawPath(p, P.fill("#6e2430")); c.drawPath(p, P.stroke(ol, 4)); return
    if o < 0.06:
        p = skia.Path()
        if cat:
            p.moveTo(mx - hw, cy_ - 2); p.quadTo(mx - hw / 2, my + 9, mx, my); p.quadTo(mx + hw / 2, my + 9, mx + hw, cy_ - 2)
        else:
            p.moveTo(mx - hw, cy_); p.quadTo(mx - hw / 2, my + 10 + sm * 2, mx, my + 2); p.quadTo(mx + hw / 2, my + 10 + sm * 2, mx + hw, cy_)
        c.drawPath(p, P.stroke(ol, 4.5))
        return
    depth = 8 + 34 * o * (0.75 if cat else 1)
    p = skia.Path()
    p.moveTo(mx - hw, cy_)
    p.quadTo(mx - hw / 2, my + 5, mx, my + 1)
    p.quadTo(mx + hw / 2, my + 5, mx + hw, cy_)
    p.cubicTo(mx + hw * 0.9, cy_ + depth * 0.9, mx + hw * 0.35, my + depth * 1.25, mx, my + depth * 1.2)
    p.cubicTo(mx - hw * 0.35, my + depth * 1.25, mx - hw * 0.9, cy_ + depth * 0.9, mx - hw, cy_)
    p.close()
    c.drawPath(p, P.fill("#6e2430"))
    c.save(); c.clipPath(p, doAntiAlias=True)
    c.drawPath(oval(mx + 3, my + depth * 1.2, hw * 0.65, depth * 0.55 + 4), P.fill("#f27f93"))
    if cat:
        for k in (-1, 1):
            c.drawPath(poly([(mx + k * hw * 0.55 - 4, my + 2), (mx + k * hw * 0.55 + 4, my + 2), (mx + k * hw * 0.55, my + 10)]), P.fill("#ffffff"))
    c.restore()
    c.drawPath(p, P.stroke(ol, 4.5))


def draw_brows(c, P, cx, cy, s, col, w=7, spread=33, length=15):
    for side in (-1, 1):
        by = cy - 8 * s["brow_y"] - (10 * s["brow_asym"] if side == 1 else 0)
        ang = s["brow_ang"] * 0.45 * side      # positive = angry (inner end down)
        bx = cx + side * spread
        x0, x1 = bx - side * length, bx + side * length
        y0 = by + ang * length; y1 = by - ang * length
        p = skia.Path(); p.moveTo(x0, y0); p.quadTo(bx, by - 5, x1, y1)
        c.drawPath(p, P.stroke(col, w))


def draw_sweat(c, P, x, y, a, t):
    if a <= 0.01: return
    dy = (t * 40) % 30 * a
    p = blob([(x, y - 14 + dy), (x + 8, y + 4 + dy), (x, y + 10 + dy), (x - 8, y + 4 + dy)])
    c.drawPath(p, fill("#9fdcff", a)); c.drawPath(p, stroke("#3d7fb0", 3, a))
    c.drawCircle(x - 2, y + 2 + dy, 2.5, fill("#ffffff", a))


def draw_shock_lines(c, x, y, a, t):
    if a <= 0.01: return
    for i, ang in enumerate((-60, -90, -120)):
        r0 = 18 + (t * 6 % 1) * 6
        d = math.radians(ang)
        c.drawLine(x + math.cos(d) * r0, y + math.sin(d) * r0, x + math.cos(d) * (r0 + 22), y + math.sin(d) * (r0 + 22),
                   stroke("#3a2a2a", 6, a))


# ------------------------------------------------------------------ shared body pieces
def legs_and_feet(c, P, s, fur, foot, ol, ow, hip_y, spread=21, foot_w=27):
    ph = s["walk"]; amt = s["walk_amt"]; tip = s["tiptoe"]
    lift = 12 + 26 * tip; stride = 15 + 4 * tip
    for k, side in ((0, -1), (1, 1)):
        phase = ph + (math.pi if k else 0)
        fx = side * spread + math.sin(phase) * stride * amt
        fy = -max(0.0, math.cos(phase)) * lift * amt
        col = mix(fur, "#000000", 0.06) if side < 0 else fur
        P.limb(c, [(side * spread * 0.9, hip_y), (fx, fy - 12)], 24, col, ol, ow)
        fp = oval(fx + 6, fy - 9, foot_w * (1 - tip * 0.25), 12.5 + tip * 2)
        P.draw(c, fp, foot if side > 0 else mix(foot, "#000000", 0.06), ol, ow)


def ground_shadow(c, s, rx=70):
    # drawn untransformed by squash so it stays on the floor
    sc = s["scale"]; lift = max(0.0, -s["bob"])
    a = 0.22 * s["alpha"] * (1 - min(0.6, lift / 120))
    r = rx * sc * (1 - min(0.3, lift / 200))
    sh = rad_grad(s["x"], s["y"], r, [C("#4a2a14", a), C("#4a2a14", a * 0.6), C("#4a2a14", 0)], [0, 0.55, 1])
    c.save(); c.translate(s["x"], s["y"]); c.scale(1, 0.22); c.translate(-s["x"], -s["y"])
    c.drawCircle(s["x"], s["y"], r, fill("#000", 1, ) if False else skia.Paint(AntiAlias=True, Shader=sh))
    c.restore()


def begin_char(c, s):
    c.save()
    tr = s["tremble"]
    jx = math.sin(s["_t"] * 83) * 2.2 * tr; jy = math.cos(s["_t"] * 71) * 1.2 * tr
    c.translate(s["x"] + jx, s["y"] + jy - s["bob"])
    fx = s["face"]
    sq = s["squash"]
    c.scale(s["scale"] * fx / math.sqrt(sq), s["scale"] * sq)
    c.rotate(s["lean"])


# ------------------------------------------------------------------ accessories
def draw_sunglasses(c, P, tx, y, s, ol):
    a = s["sunglasses"]
    if a <= 0.01: return
    c.save(); c.translate(0, s["glasses_dy"]); c.rotate(s["glasses_rot"])
    lenses = []
    for side in (-1, 1):
        cx = side * 34 + tx
        lens = rrect(cx - 30, y - 21, 60, 40, 15)
        lenses.append(lens)
        c.drawPath(lens, P.fill("#1c2130", a))
        c.save(); c.clipPath(lens, doAntiAlias=True)
        c.drawPath(poly([(cx - 30, y + 6), (cx - 4, y - 24), (cx + 8, y - 24), (cx - 18, y + 10)]), P.fill("#8fa6d6", 0.45 * a))
        c.drawPath(poly([(cx + 2, y + 14), (cx + 26, y - 14), (cx + 31, y - 8), (cx + 10, y + 18)]), P.fill("#5a6f9c", 0.35 * a))
        c.restore()
        c.drawPath(lens, P.stroke("#0d0f16", 5, a))
    br = skia.Path(); br.moveTo(tx - 6, y - 10); br.quadTo(tx, y - 16, tx + 6, y - 10)
    c.drawPath(br, P.stroke("#0d0f16", 5, a))
    for side in (-1, 1):
        c.drawLine(side * 64 + tx, y - 12, side * 84 + tx * 0.4, y - 20, P.stroke("#0d0f16", 4.5, a))
    c.restore()


def draw_napkin(c, P, head, tx, t, ol):
    band = curve([(-100, -26), (tx * 0.5, -62), (100, -26)])
    c.save(); c.clipPath(head, doAntiAlias=True)
    c.drawPath(band, P.stroke(ol, 30))
    c.drawPath(band, P.stroke("#e2574c", 22))
    dash = P.stroke("#ffffff", 22, 0.55); dash.setPathEffect(skia.DashPathEffect.Make([11, 11], 0)); dash.setStrokeCap(skia.Paint.kButt_Cap)
    c.drawPath(band, dash)
    c.restore()
    c.drawPath(head, P.stroke(ol, 5))
    # knot + flapping tails at the back of the head
    kx, ky = -80 + tx * 0.2, -30
    for k, (ang, ln) in enumerate(((200, 46), (228, 40))):
        a = math.radians(ang + math.sin(t * 8 + k * 1.3) * 9)
        ex, ey = kx + math.cos(a) * ln, ky + math.sin(a) * ln
        nx, ny = -math.sin(a), math.cos(a)
        tail = blob([(kx + nx * 7, ky + ny * 7), (ex + nx * 9, ey + ny * 9), (ex - nx * 9 + math.cos(a) * 6, ey - ny * 9 + math.sin(a) * 6), (kx - nx * 7, ky - ny * 7)], tension=0.7)
        P.draw(c, tail, "#e2574c", ol, 4)
        c.drawLine(kx + math.cos(a) * 14, ky + math.sin(a) * 14, ex, ey, P.stroke("#ffffff", 3, 0.6))
    P.draw(c, circle(kx, ky, 11), "#e2574c", ol, 4)


def draw_tear(c, P, x, y, a, t):
    if a <= 0.01: return
    dy = ((t * 0.6) % 1.0) * 40
    p = blob([(x, y - 10 + dy), (x + 7, y + 4 + dy), (x, y + 10 + dy), (x - 7, y + 4 + dy)])
    c.drawPath(p, P.fill("#9fdcff", a)); c.drawPath(p, P.stroke("#3d7fb0", 3, a))


# ------------------------------------------------------------------ Milo
MILO = dict(fur="#f3d3a0", light="#fff2dc", shade_c="#d9a86e", brown="#a86b43", brown_d="#7d4a2c",
            ol="#4a2f22", nose="#2b201e", collar="#e2574c", tag="#f7c948", iris="#6b3e26")

def draw_milo(c, s):
    M = MILO; P = Painter(s); ol = M["ol"]; ow = 5
    t = s["_t"]
    ground_shadow(c, s, 72)
    begin_char(c, s)
    crouch = s["crouch"]
    hip_y = -58 + crouch * 30
    body_dy = crouch * 42
    # ---- tail (behind)
    wag = s["tail"] + math.sin(t * s["tail_speed"]) * s["tail_amp"]
    c.save(); c.translate(-42, -70 + body_dy); c.rotate(-20 + wag * 35)
    P.limb(c, [(0, 0), (-18, -14), (-26, -40)], 15, M["fur"], ol, ow)
    c.drawCircle(-26, -40, 7.5, P.fill(M["brown"]))
    c.restore()
    # ---- legs
    legs_and_feet(c, P, s, M["fur"], M["light"], ol, ow, hip_y)
    # ---- body
    c.save(); c.translate(0, body_dy)
    body = blob([(0, -162), (34, -152), (50, -118), (56, -80), (46, -48), (18, -38), (-20, -38), (-48, -50), (-54, -84), (-46, -124), (-30, -154)])
    c.drawPath(body, P.fill(M["fur"]))
    shade(c, P, body, M["shade_c"], 14, -8, 0.8)
    c.drawPath(oval(10, -90, 31, 38), P.fill(M["light"]))
    c.drawPath(body, P.stroke(ol, ow))
    # collar
    col = skia.Path(); col.addOval(skia.Rect.MakeLTRB(-40, -160, 42, -138))
    c.save(); c.clipPath(body, doAntiAlias=True)
    c.drawPath(col, P.stroke(M["collar"], 11)); c.restore()
    tx = s["turn"] * 16
    tag = circle(14 + tx, -137, 8.5)
    P.draw(c, tag, M["tag"], ol, 3.5)
    c.drawCircle(11 + tx, -140, 2.4, P.fill("#fff6c9"))
    # ---- arms (in front of the body)
    if s["cross"] > 0.5:
        draw_crossed_arms(c, P, M["fur"], ol, ow)
    else:
        draw_arm(c, P, -36, -134, s["ab_a"], s["ab_e"], s["paw_b"], mix(M["fur"], "#000000", 0.05), ol, ow)
        if s["arm_over"] < 0.5:
            draw_arm(c, P, 38, -134, s["af_a"], s["af_e"], s["paw_f"], M["fur"], ol, ow)
    c.restore()
    # ---- head
    sniff = s["sniff"]
    hy = -230 + body_dy + s["head_dy"] - math.sin(t * 22) * 2.5 * sniff
    c.save(); c.translate(s["head_dx"], hy)
    c.rotate(s["head_tilt"] - s["nose_up"] * 14)
    tx = s["turn"] * 18
    ear_sw = s["ear_swing"] + math.sin(t * 3) * 2
    perk = s["ear_perk"]
    head = blob(ellipse_pts(0, 0, 92, 80, 18, lambda a: 1.0 + 0.06 * math.sin(a) ** 6))
    c.drawPath(head, P.fill(M["fur"]))
    shade(c, P, head, M["shade_c"], 12 + tx * 0.3, -12, 0.65)
    # eye patch
    patch = blob([(-33 + tx - 30, -36), (-33 + tx + 4, -44), (-33 + tx + 30, -30), (-33 + tx + 28, 6), (-33 + tx + 4, 24), (-33 + tx - 26, 12)])
    c.save(); c.clipPath(head, doAntiAlias=True); c.drawPath(patch, P.fill(M["brown"])); c.restore()
    # muzzle
    c.drawPath(oval(tx * 1.25, 34, 50, 34), P.fill(M["light"]))
    c.drawPath(head, P.stroke(ol, ow))
    # floppy ears hanging over the sides of the head
    for side in (-1, 1):
        dr = s["droop"]
        c.save(); c.translate(side * 70 + tx * 0.35 - side * dr * 10, -48 + dr * 26)
        c.rotate(-side * (6 + perk * 75) + ear_sw + side * dr * 30)
        ear = blob([(side * -10, -10), (side * 14, -10), (side * 30, 26), (side * 28, 70), (side * 12, 86), (side * -6, 74), (side * -14, 30)])
        c.drawPath(ear, P.fill(M["brown"]))
        shade(c, P, ear, M["brown_d"], -side * 7, -6, 0.75)
        c.drawPath(ear, P.stroke(ol, ow))
        c.restore()
    ck = s["cheeks"]
    if ck > 0.01:
        for side in (-1, 1):
            cp = circle(side * 56 + tx, 34, 26 * ck)
            c.drawPath(cp, P.fill(M["fur"])); c.drawPath(cp, P.stroke(ol, ow))
        c.drawPath(oval(tx * 1.25, 34, 50, 34), P.fill(M["light"]))
    # cheeks blush
    if s["blush"] > 0.01:
        for side in (-1, 1):
            c.drawPath(oval(side * 60 + tx, 26, 15, 9), fill("#ff8a8a", 0.55 * s["blush"] * s["alpha"]))
    # eyes
    esz = s["eye_size"]
    for side in (-1, 1):
        far = (side == 1 and s["turn"] > 0) or (side == -1 and s["turn"] < 0)
        squeeze = 1 - abs(s["turn"]) * 0.12 if far else 1.0
        draw_eye(c, P, side * 33 + tx, -6, 21 * esz * squeeze, 26 * esz, s, side, cat=False, ol=ol,
                 lidcol=M["brown"] if side == -1 else M["fur"], iris=M["iris"])
    draw_sunglasses(c, P, tx, -6, s, ol)
    draw_tear(c, P, 40 + tx, 18, s["tear"], t)
    draw_brows(c, P, tx, -48 - (esz - 1) * 22, s, M["brown_d"], 7, 33, 13)
    # nose + mouth
    nx = tx * 1.45; ny = 14
    nw = 1 + 0.12 * math.sin(t * 30) * sniff
    nose = blob([(nx - 17 * nw, ny - 6), (nx, ny - 10), (nx + 17 * nw, ny - 6), (nx + 8, ny + 9), (nx, ny + 11), (nx - 8, ny + 9)])
    P.draw(c, nose, M["nose"], ol, 3)
    c.drawPath(oval(nx - 5, ny - 4, 6, 3), P.fill("#ffffff", 0.75))
    c.drawLine(nx, ny + 10, nx, ny + 20, P.stroke(ol, 4))
    draw_mouth(c, P, nx, ny + 21, s, ol, cat=False)
    if s["choc"] > 0.01:
        a = s["choc"]
        sm = blob([(nx + 12, ny - 2), (nx + 28, ny - 8), (nx + 40, ny + 2), (nx + 32, ny + 12), (nx + 18, ny + 8)])
        c.drawPath(sm, P.fill("#5b3420", 0.92 * a))
        c.drawCircle(nx - 22, ny + 4, 4.5, P.fill("#5b3420", a)); c.drawCircle(nx + 46, ny + 14, 3, P.fill("#5b3420", a))
    if s["mouth_cookie"] > 0.5:
        import kitchen as _K
        bobc = s["talk"] * 7
        _K.cookie(c, nx + 10, ny + 40 + bobc, 23, seed=12, rot=0.4, outline=3.5)
    draw_sweat(c, P, 70 + tx, -48, s["sweat"], t)
    c.restore()
    if s["arm_over"] >= 0.5 and s["cross"] < 0.5:
        c.save(); c.translate(0, body_dy)
        draw_arm(c, P, 38, -134, s["af_a"], s["af_e"], s["paw_f"], M["fur"], ol, ow)
        c.restore()
    c.restore()
    if s["shock"] > 0.01:
        draw_shock_lines(c, s["x"], s["y"] - 330 * s["scale"] + (s["crouch"] * 42), s["shock"], t)


# ------------------------------------------------------------------ Pip
PIP = dict(fur="#aab6cc", light="#fbf7f2", shade_c="#8794ad", stripe="#6f7c96", ol="#343a52",
           inner="#f6b0c0", nose="#f27d98", iris="#5fbf86", bow="#ff7aa8", bow_d="#d94f84")

def draw_pip(c, s):
    M = PIP; P = Painter(s); ol = M["ol"]; ow = 5
    t = s["_t"]
    ground_shadow(c, s, 66)
    begin_char(c, s)
    crouch = s["crouch"]
    hip_y = -56 + crouch * 30
    body_dy = crouch * 40
    # ---- tail: long S-curve behind
    sw = s["tail"] + math.sin(t * s["tail_speed"] * 0.35) * (0.35 + s["tail_amp"])
    base = (-36, -62 + body_dy)
    pts = [base, (-70, -70 + body_dy), (-88 + sw * 10, -112 + body_dy), (-76 + sw * 26, -158 + body_dy), (-92 + sw * 40, -186 + body_dy)]
    tp = curve(pts)
    c.drawPath(tp, P.stroke(ol, 18 + ow * 2)); c.drawPath(tp, P.stroke(M["fur"], 18))
    c.save(); c.clipPath(tp, doAntiAlias=False)
    c.restore()
    tip = pts[-1]
    c.drawCircle(tip[0], tip[1], 9, P.fill(M["stripe"]))
    # ---- legs
    legs_and_feet(c, P, s, M["fur"], M["light"], ol, ow, hip_y, spread=19, foot_w=25)
    # ---- body
    c.save(); c.translate(0, body_dy)
    body = blob([(0, -158), (30, -150), (44, -116), (50, -80), (42, -48), (16, -38), (-18, -38), (-44, -50), (-50, -82), (-42, -122), (-28, -152)])
    c.drawPath(body, P.fill(M["fur"]))
    shade(c, P, body, M["shade_c"], 14, -8, 0.8)
    c.save(); c.clipPath(body, doAntiAlias=True)
    for k in range(3):
        c.drawPath(curve([(-52, -120 + k * 22), (-36, -114 + k * 22), (-30, -104 + k * 22)]), P.stroke(M["stripe"], 6))
    c.restore()
    c.drawPath(oval(10, -88, 27, 38), P.fill(M["light"]))
    c.drawPath(body, P.stroke(ol, ow))
    if s["cross"] > 0.5:
        draw_crossed_arms(c, P, M["fur"], ol, ow)
    else:
        draw_arm(c, P, -34, -132, s["ab_a"], s["ab_e"], s["paw_b"], mix(M["fur"], "#000000", 0.05), ol, ow, w=16, pawr=11)
        if s["arm_over"] < 0.5:
            draw_arm(c, P, 35, -132, s["af_a"], s["af_e"], s["paw_f"], M["fur"], ol, ow, w=16, pawr=11)
    c.restore()
    # ---- head
    sniff = s["sniff"]
    hy = -222 + body_dy + s["head_dy"] - math.sin(t * 22) * 2.0 * sniff
    c.save(); c.translate(s["head_dx"], hy)
    c.rotate(s["head_tilt"] - s["nose_up"] * 14)
    tx = s["turn"] * 17
    perk = s["ear_perk"]
    # ears behind head
    for side in (-1, 1):
        c.save(); c.translate(side * 46 + tx * 0.5, -48)
        c.rotate(side * (14 - perk * 10 + s["droop"] * 40) + s["ear_swing"] * side + math.sin(t * 2.3 + side) * 1.5)
        L = 58 + perk * 14
        ear = blob([(-side * 4 - 26, 10), (side * 4 - 6 + side * 8, -L), (side * 4 + 30, 10)], tension=0.6)
        ear = poly([(-28, 12), (side * 10, -L), (28, 12)])
        c.drawPath(ear, P.fill(M["fur"]))
        inner = poly([(-15, 4), (side * 8, -L + 18), (15, 4)])
        c.drawPath(inner, P.fill(M["inner"]))
        c.drawPath(ear, P.stroke(ol, ow))
        c.restore()
    # head with cheek tufts
    def j(a):
        ca = math.cos(a); sa = math.sin(a)
        k = 1.0
        if sa > 0.1 and abs(ca) > 0.55: k += 0.07 * math.sin(a * 9) ** 2
        return k
    hp = ellipse_pts(0, 0, 86, 74, 28, j)
    # explicit cheek spikes
    hp2 = []
    for (x, y) in hp:
        hp2.append((x, y))
    head = blob(hp2)
    tuft_l = poly([(-80, 14), (-104, 26), (-84, 32), (-100, 46), (-74, 44)])
    tuft_r = poly([(80, 14), (104, 26), (84, 32), (100, 46), (74, 44)])
    for tf in (tuft_l, tuft_r):
        c.drawPath(tf, P.fill(M["fur"])); c.drawPath(tf, P.stroke(ol, ow * 0.8))
    c.drawPath(head, P.fill(M["fur"]))
    shade(c, P, head, M["shade_c"], 12 + tx * 0.3, -12, 0.6)
    # forehead stripes
    for k, dx in enumerate((-16, 0, 16)):
        x0 = dx + tx * 0.6
        c.drawPath(poly([(x0 - 6, -74), (x0 + 6, -74), (x0 + 1, -48 + abs(dx) * 0.6), (x0 - 1, -48 + abs(dx) * 0.6)]), P.fill(M["stripe"]))
    # muzzle puff
    mx = tx * 1.4
    c.drawPath(blob([(mx - 40, 26), (mx - 22, 10), (mx, 16), (mx + 22, 10), (mx + 40, 26), (mx + 26, 48), (mx, 50), (mx - 26, 48)]), P.fill(M["light"]))
    c.drawPath(head, P.stroke(ol, ow))
    if s["napkin"] > 0.5:
        draw_napkin(c, P, head, tx, t, ol)
    if s["blush"] > 0.01:
        for side in (-1, 1):
            c.drawPath(oval(side * 56 + tx, 24, 14, 8), fill("#ff8aa8", 0.6 * s["blush"] * s["alpha"]))
    esz = s["eye_size"]
    for side in (-1, 1):
        far = (side == 1 and s["turn"] > 0) or (side == -1 and s["turn"] < 0)
        squeeze = 1 - abs(s["turn"]) * 0.12 if far else 1.0
        draw_eye(c, P, side * 32 + tx, -8, 20 * esz * squeeze, 24 * esz, s, side, cat=True, ol=ol, lidcol=M["fur"], iris=M["iris"])
    draw_tear(c, P, 38 + tx, 14, s["tear"], t)
    draw_brows(c, P, tx, -46 - (esz - 1) * 20, s, M["stripe"], 5.5, 31, 11)
    # nose, mouth, whiskers
    ny = 14
    nose = blob([(mx - 9, ny - 4), (mx + 9, ny - 4), (mx, ny + 6)], tension=0.5)
    P.draw(c, nose, M["nose"], ol, 3)
    c.drawLine(mx, ny + 5, mx, ny + 12, P.stroke(ol, 3.5))
    draw_mouth(c, P, mx, ny + 13, s, ol, cat=True)
    wh = math.sin(t * 25) * 2 * sniff
    for side in (-1, 1):
        for k, dy in enumerate((-4, 4, 12)):
            x0 = mx + side * 30
            c.drawPath(curve([(x0, ny + dy), (x0 + side * 30, ny + dy * 1.5 - 3 + wh), (x0 + side * 58, ny + dy * 2.2 + 2 + wh)]), P.stroke(ol, 2.4, 0.8))
    # bow on the left ear
    bx, by = -52 + tx * 0.5, -66
    c.save(); c.translate(bx, by); c.rotate(-20)
    for side in (-1, 1):
        wing = blob([(0, 0), (side * 22, -14), (side * 26, 4), (side * 20, 14)])
        P.draw(c, wing, M["bow"], M["bow_d"], 3.5)
    P.draw(c, circle(0, 0, 7), M["bow"], M["bow_d"], 3.5)
    c.restore()
    draw_sweat(c, P, 66 + tx, -44, s["sweat"], t)
    c.restore()
    if s["arm_over"] >= 0.5 and s["cross"] < 0.5:
        c.save(); c.translate(0, body_dy)
        draw_arm(c, P, 35, -132, s["af_a"], s["af_e"], s["paw_f"], M["fur"], ol, ow, w=16, pawr=11)
        c.restore()
    c.restore()
    if s["shock"] > 0.01:
        draw_shock_lines(c, s["x"], s["y"] - 330 * s["scale"] + s["crouch"] * 40, s["shock"], t)


# ------------------------------------------------------------------ presets
ARMS = {
    "rest":      dict(ab_a=-10, ab_e=0, af_a=10, af_e=0, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "point_up":  dict(ab_a=-12, ab_e=0, af_a=130, af_e=-4, paw_f="point", paw_b="paw", cross=0, arm_over=0),
    "point_fwd": dict(ab_a=-12, ab_e=0, af_a=100, af_e=-5, paw_f="point", paw_b="paw", cross=0, arm_over=0),
    "finger_up": dict(ab_a=-10, ab_e=0, af_a=75, af_e=95, paw_f="point", paw_b="paw", cross=0, arm_over=0),
    "lick":      dict(ab_a=-10, ab_e=0, af_a=196, af_e=12, paw_f="paw", paw_b="paw", cross=0, arm_over=1),
    "sommelier": dict(ab_a=-10, ab_e=0, af_a=55, af_e=85, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "present":   dict(ab_a=-10, ab_e=0, af_a=75, af_e=25, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "clasp":     dict(ab_a=60, ab_e=102, af_a=-60, af_e=-126, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "pinch":     dict(ab_a=-10, ab_e=0, af_a=70, af_e=85, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "shrug":     dict(ab_a=-100, ab_e=-45, af_a=100, af_e=45, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "wave_off":  dict(ab_a=-10, ab_e=0, af_a=95, af_e=70, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "cross":     dict(cross=1, arm_over=0),
    "tiptoe":    dict(ab_a=55, ab_e=95, af_a=70, af_e=90, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "hide":      dict(ab_a=30, ab_e=120, af_a=40, af_e=120, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "hands_up":  dict(ab_a=-150, ab_e=-10, af_a=150, af_e=10, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "push":      dict(ab_a=88, ab_e=-8, af_a=95, af_e=-10, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "run":       dict(ab_a=60, ab_e=50, af_a=-40, af_e=60, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "reach_up":  dict(ab_a=-30, ab_e=0, af_a=150, af_e=-8, paw_f="paw", paw_b="paw", cross=0, arm_over=1),
    "waiter":    dict(ab_a=-12, ab_e=0, af_a=125, af_e=48, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "shush":     dict(ab_a=-10, ab_e=0, af_a=200, af_e=8, paw_f="point", paw_b="paw", cross=0, arm_over=1),
    "glasses":   dict(ab_a=-10, ab_e=0, af_a=170, af_e=40, paw_f="point", paw_b="paw", cross=0, arm_over=1),
    "spy":       dict(ab_a=40, ab_e=110, af_a=90, af_e=-4, paw_f="point", paw_b="point", cross=0, arm_over=0),
    "thumb":     dict(ab_a=-10, ab_e=0, af_a=60, af_e=100, paw_f="point", paw_b="paw", cross=0, arm_over=0),
    "slump":     dict(ab_a=-4, ab_e=8, af_a=4, af_e=8, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
    "chin":      dict(ab_a=-10, ab_e=0, af_a=40, af_e=120, paw_f="paw", paw_b="paw", cross=0, arm_over=0),
}

FACES = {
    "neutral":   dict(lid=0.0, lid_ang=0, pupil=1.0, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=0, brow_ang=0, brow_asym=0, mouth=0, smile=0.4, mouth_o=0, mouth_w=0.5, blush=0, ear_perk=0),
    "happy":     dict(lid=0.0, lid_ang=0, pupil=1.1, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=0.4, brow_ang=-0.2, brow_asym=0, mouth=0.25, smile=1.0, mouth_o=0, mouth_w=0.7, blush=0.3, ear_perk=0),
    "excited":   dict(lid=0.0, lid_ang=0, pupil=1.15, eye_size=1.1, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=1.0, brow_ang=-0.3, brow_asym=0, mouth=0.45, smile=1.0, mouth_o=0, mouth_w=0.8, blush=0.3, ear_perk=0.3),
    "deadpan":   dict(lid=0.45, lid_ang=0, pupil=0.9, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=-0.2, brow_ang=0.0, brow_asym=0, mouth=0, smile=-0.15, mouth_o=0, mouth_w=0.3, blush=0, ear_perk=0),
    "smug":      dict(lid=0.35, lid_ang=-0.5, pupil=1.0, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=0.4, brow_ang=-0.4, brow_asym=0, mouth=0, smile=0.8, mouth_o=0, mouth_w=0.5, blush=0, ear_perk=0),
    "skeptical": dict(lid=0.3, lid_ang=0.0, pupil=0.95, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=-0.1, brow_ang=0.25, brow_asym=1.0, mouth=0, smile=-0.25, mouth_o=0, mouth_w=0.35, blush=0, ear_perk=0),
    "indignant": dict(lid=0.0, lid_ang=0, pupil=1.0, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=1, brow_y=0.6, brow_ang=0.4, brow_asym=0, mouth=0, smile=-0.3, mouth_o=0, mouth_w=0.4, blush=0.8, ear_perk=0),
    "dreamy":    dict(lid=0.0, lid_ang=0, pupil=1.05, eye_size=1.32, sparkle=1.0, happy_eyes=0, closed_eyes=0, brow_y=1.0, brow_ang=-0.6, brow_asym=0, mouth=0.35, smile=0.9, mouth_o=0, mouth_w=0.6, blush=0.6, ear_perk=0.2),
    "shock":     dict(lid=0.0, lid_ang=0, pupil=0.38, eye_size=1.25, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=1.3, brow_ang=-0.5, brow_asym=0, mouth=0, smile=-0.6, mouth_o=0.6, mouth_w=0.5, blush=0, ear_perk=1.0),
    "sniff":     dict(lid=0.0, lid_ang=0, pupil=1.0, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=1, brow_y=0.6, brow_ang=-0.3, brow_asym=0, mouth=0, smile=0.6, mouth_o=0, mouth_w=0.4, blush=0.2, ear_perk=0),
    "laugh":     dict(lid=0.0, lid_ang=0, pupil=1.0, eye_size=1.0, sparkle=0, happy_eyes=1, closed_eyes=0, brow_y=0.8, brow_ang=-0.3, brow_asym=0, mouth=0.6, smile=1.0, mouth_o=0, mouth_w=0.9, blush=0.3, ear_perk=0),
    "scheming":  dict(lid=0.3, lid_ang=0.5, pupil=1.0, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=-0.1, brow_ang=0.6, brow_asym=0, mouth=0, smile=0.9, mouth_o=0, mouth_w=0.7, blush=0, ear_perk=0),
    "sad":       dict(lid=0.25, lid_ang=-0.6, pupil=1.15, eye_size=1.05, sparkle=0.25, happy_eyes=0, closed_eyes=0, brow_y=0.5, brow_ang=-1.0, brow_asym=0, mouth=0, smile=-0.8, mouth_o=0, mouth_w=0.4, blush=0, ear_perk=0),
    "angry":     dict(lid=0.2, lid_ang=0.7, pupil=0.9, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=-0.3, brow_ang=1.0, brow_asym=0, mouth=0, smile=-0.5, mouth_o=0, mouth_w=0.5, blush=0, ear_perk=0),
    "wince":     dict(lid=0.0, lid_ang=0, pupil=1.0, eye_size=1.0, sparkle=0, happy_eyes=0, closed_eyes=1, brow_y=0.4, brow_ang=-0.8, brow_asym=0, mouth=0.15, smile=-0.8, mouth_o=0, mouth_w=0.9, blush=0, ear_perk=0),
    "nervous":   dict(lid=0.0, lid_ang=0, pupil=0.7, eye_size=1.08, sparkle=0, happy_eyes=0, closed_eyes=0, brow_y=0.9, brow_ang=-0.7, brow_asym=0, mouth=0, smile=-0.4, mouth_o=0, mouth_w=0.6, blush=0, ear_perk=0.2),
}
