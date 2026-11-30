"""Milo the puppy and Phoebe the cat: procedural *quadruped* vector rigs drawn with skia.

Coordinates are local to the character: origin on the floor under the head, +x is the direction the character
faces, y grows downwards (so the head is at negative y). Scale 1 = about 300 px tall.

The rig is a pitched torso (hip joint -> shoulder joint) carrying a big 3/4-view head. Four tapered legs are solved
with 2-bone IK while planted (walk cycles, sitting, crouching) and blend to FK angles when a paw is lifted for a
gesture. Limbs are built as unions of tapered capsules, the near hind leg is fused into the torso silhouette and the
near front leg's outline fades out where it grows from the chest, so joints read as one continuous shape.
"""
import math
import skia
from common import clamp, lerp, smooth
from gfx import C, mix, fill, stroke, draw, oval, circle, rrect, poly, blob, curve, sparkle, star, rad_grad

DEFAULTS = dict(
    x=0.0, y=0.0, scale=1.0, face=1.0, lean=0.0, squash=1.0, bob=0.0, crouch=0.0, alpha=1.0,
    head_tilt=0.0, head_dx=0.0, head_dy=0.0, turn=0.35,
    eye_open=1.0, lid=0.0, lid_ang=0.0, look_x=0.4, look_y=0.0, pupil=1.0, eye_size=1.0, sparkle=0.0,
    happy_eyes=0.0, closed_eyes=0.0,
    brow_y=0.0, brow_ang=0.0, brow_asym=0.0,
    mouth=0.0, smile=0.4, mouth_w=0.5, mouth_o=0.0, talk=0.0, talk_w=0.5,
    # posture: sit = on the haunches, beg = reared up on the hind legs, leap / splay = mid-air poses
    sit=0.0, beg=0.0, leap=0.0, splay=0.0,
    # front legs: af_* = near leg, ab_* = far leg. FK angles in degrees (0 = straight down, 90 = forward, 180 = up),
    # lift_* blends a leg from planted (0) to that FK pose (1); paw_face pulls the near paw onto the face at
    # (paw_fx, paw_fy) in head coordinates (lick, shush, push the shades up...).
    ab_a=10.0, ab_e=0.0, af_a=10.0, af_e=0.0, lift_f=0.0, lift_b=0.0,
    paw_face=0.0, paw_fx=8.0, paw_fy=50.0, paw_f="paw", paw_b="paw", cross=0.0, arm_over=0.0,
    walk=0.0, walk_amt=0.0, tiptoe=0.0,
    tail=0.0, tail_amp=0.0, tail_speed=8.0,
    ear_perk=0.0, ear_swing=0.0,
    blush=0.0, sweat=0.0, freeze=0.0, tremble=0.0, sniff=0.0, nose_up=0.0,
    shock=0.0,
    sunglasses=0.0, glasses_dy=0.0, glasses_rot=0.0, napkin=0.0, mouth_cookie=0.0, cheeks=0.0, choc=0.0, tear=0.0,
    droop=0.0, flail=0.0, scramble=0.0,
)

FREEZE_TINT = "#a9bfdc"


class Painter:
    """Colour helper applying the 'freeze' tint and the character's alpha."""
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
    def faded_stroke(self, h, w, cx, cy, r0, r1):
        """Outline that is invisible within r0 of (cx, cy) and fully drawn beyond r1 (soft joint roots)."""
        p = self.stroke(h, w)
        p.setShader(rad_grad(cx, cy, r1, [C(self.col(h), 0), C(self.col(h), 0), C(self.col(h), 1)], [0, r0 / r1, 1]))
        return p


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


# ------------------------------------------------------------------ geometry
def dirv(theta_deg):
    t = math.radians(theta_deg)
    return math.sin(t), math.cos(t)

def rot(p, deg):
    a = math.radians(deg); ca, sa = math.cos(a), math.sin(a)
    return (p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca)

def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1])

def vlerp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

def ik2(a, b, l1, l2, bend):
    """Middle joint of a 2-bone chain from a towards b. bend=+1 puts the joint clockwise of a->b (an elbow that
    points backwards on a downward leg), -1 the other way (a knee pointing forwards). Out-of-reach targets stretch
    the chain a little (rubber-hose) instead of leaving the paw floating."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    base = math.atan2(dy, dx)
    if d >= l1 + l2 - 0.01:
        k = d / (l1 + l2)
        return (a[0] + math.cos(base) * l1 * k, a[1] + math.sin(base) * l1 * k)
    d = max(d, abs(l1 - l2) + 0.5)
    A = math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1.0, 1.0))
    ang = base + bend * A
    return (a[0] + math.cos(ang) * l1, a[1] + math.sin(ang) * l1)

def capsule(p1, r1, p2, r2):
    """Convex hull of two circles: one tapered limb segment."""
    path = skia.Path()
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    d = math.hypot(dx, dy)
    if d <= abs(r1 - r2) + 0.05:
        (cx, cy), r = (p1, r1) if r1 >= r2 else (p2, r2)
        path.addCircle(cx, cy, r)
        return path
    base = math.atan2(dy, dx)
    a = math.acos(clamp((r1 - r2) / d, -1.0, 1.0))
    def at(p, r, ang): return (p[0] + math.cos(ang) * r, p[1] + math.sin(ang) * r)
    path.moveTo(*at(p1, r1, base + a))
    path.lineTo(*at(p2, r2, base + a))
    path.arcTo(skia.Rect.MakeLTRB(p2[0] - r2, p2[1] - r2, p2[0] + r2, p2[1] + r2), math.degrees(base + a), -math.degrees(2 * a), False)
    path.lineTo(*at(p1, r1, base - a))
    path.arcTo(skia.Rect.MakeLTRB(p1[0] - r1, p1[1] - r1, p1[0] + r1, p1[1] + r1), math.degrees(base - a), -math.degrees(2 * math.pi - 2 * a), False)
    path.close()
    return path

def union(paths):
    """Boolean union. Path ops can fail on near-degenerate input, so fall back to pairwise unions (skipping a piece
    that will not combine) rather than aborting the frame."""
    paths = [p for p in paths if p is not None and not p.isEmpty()]
    if not paths: return skia.Path()
    try:
        b = skia.OpBuilder()
        for p in paths: b.add(p, skia.PathOp.kUnion_PathOp)
        r = b.resolve()
        if r is not None: return r
    except Exception:
        pass
    acc = paths[0]
    for p in paths[1:]:
        try:
            r = skia.Op(acc, p, skia.PathOp.kUnion_PathOp)
            if r is not None: acc = r
        except Exception:
            pass
    return acc

def fill_holes(path):
    """Drop the hole contours of a union (tiny gaps between touching limbs would otherwise get their own outline)."""
    V = skia.Path.Verb
    it = skia.Path.Iter(path, False)
    conts, cur, pts = [], None, []
    while True:
        verb, ps = it.next()
        if verb == V.kDone_Verb: break
        if verb == V.kMove_Verb:
            if cur is not None: conts.append((cur, pts))
            cur = skia.Path(); cur.moveTo(ps[0]); pts = [ps[0]]
        elif verb == V.kLine_Verb: cur.lineTo(ps[1]); pts.append(ps[1])
        elif verb == V.kQuad_Verb: cur.quadTo(ps[1], ps[2]); pts += ps[1:3]
        elif verb == V.kConic_Verb: cur.conicTo(ps[1], ps[2], it.conicWeight()); pts += ps[1:3]
        elif verb == V.kCubic_Verb: cur.cubicTo(ps[1], ps[2], ps[3]); pts += ps[1:4]
        elif verb == V.kClose_Verb: cur.close()
    if cur is not None: conts.append((cur, pts))
    if len(conts) < 2: return path
    def area(q):
        return abs(0.5 * sum(a.x() * b.y() - b.x() * a.y() for a, b in zip(q, q[1:] + q[:1])))
    # path ops emit even-odd paths, so a hole is any contour lying inside a bigger one
    conts.sort(key=lambda cq: -area(cq[1]))
    kept = []
    for cp, q in conts:
        x, y = q[0].x(), q[0].y()
        if not any(k.contains(x, y) for k in kept):
            kept.append(cp)
    out = skia.Path()
    for k in kept: out.addPath(k)
    return out

def rot_oval(cx, cy, rx, ry, deg):
    p = oval(cx, cy, rx, ry)
    if deg:
        m = skia.Matrix(); m.setRotate(deg, cx, cy); p.transform(m)
    return p

def spline(pts, n=4):
    """Densely sampled Catmull-Rom curve through pts (open)."""
    out = []
    m = len(pts)
    for i in range(m - 1):
        p0 = pts[max(0, i - 1)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(m - 1, i + 2)]
        for k in range(n):
            u = k / n; u2 = u * u; u3 = u2 * u
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * u + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * u2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * u3) for j in (0, 1)))
    out.append(pts[-1])
    return out

def tube(pts, r0, r1):
    """Smooth tapered tube (tails) along a polyline."""
    n = len(pts)
    rs = [lerp(r0, r1, i / (n - 1)) for i in range(n)]
    return union([capsule(pts[i], rs[i], pts[i + 1], rs[i + 1]) for i in range(n - 1)])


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


def draw_napkin(c, P, head, outline, tx, t, ol):
    band = curve([(-100, -26), (tx * 0.5, -62), (100, -26)])
    c.save(); c.clipPath(head, doAntiAlias=True)
    c.drawPath(band, P.stroke(ol, 30))
    c.drawPath(band, P.stroke("#e2574c", 22))
    dash = P.stroke("#ffffff", 22, 0.55); dash.setPathEffect(skia.DashPathEffect.Make([11, 11], 0)); dash.setStrokeCap(skia.Paint.kButt_Cap)
    c.drawPath(band, dash)
    c.restore()
    c.drawPath(outline, P.stroke(ol, 5))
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



# ------------------------------------------------------------------ the quadruped rig
def solve(s, R):
    """Joint positions of a quadruped in character-local coordinates for state s."""
    t = s["_t"]
    sit = clamp(s["sit"]); beg = clamp(s["beg"]); cr = clamp(s["crouch"])
    leap = clamp(s["leap"]); spl = clamp(s["splay"])
    up = max(sit, beg)
    # ---- torso
    hip = vlerp(vlerp(R["hip"], R["sit_hip"], sit), R["beg_hip"], beg)
    hip = (hip[0], hip[1] + cr * R["crouch_dy"] * (1 - up))
    pitch = lerp(lerp(0.0, R["sit_pitch"], sit), R["beg_pitch"], beg) - 7 * leap + cr * 3 * (1 - up)
    def B(p):
        r = rot(p, pitch); return (hip[0] + r[0], hip[1] + r[1])
    sh = B(R["spine"]); neck = B(R["neck"]); rump = B(R["rump"])
    body = blob([B(p) for p in R["body"]])
    # ---- head
    head = vadd(vadd(neck, R["head_off"]), (s["head_dx"], s["head_dy"] - math.sin(t * 22) * 2.5 * s["sniff"]))
    head_rot = s["head_tilt"] - s["nose_up"] * 14
    tx = s["turn"] * R["turn_px"]
    # ---- gait (trot: diagonal pairs move together)
    # phase runs forward in the facing direction; stride matched to ground speed (stride_w = world px per half
    # cycle / 2, set by the scene's char_state) so planted paws stay locked to the floor
    ph = s["walk"] * (1.0 if s["face"] >= 0 else -1.0); amt = s["walk_amt"]; tip = s["tiptoe"]
    sw = s.get("stride_w", 0.0)
    stride = min(sw / max(0.05, abs(s["scale"])), R["stride"] * 2.0) if sw > 0 else R["stride"]
    step_h = R["step_h"] + 14 * tip
    def gait(off):
        p = (ph + off) % math.tau
        if math.pi * 0.5 <= p < math.pi * 1.5:            # stance: paw planted
            u = (p - math.pi * 0.5) / math.pi
            return stride * (1 - 2 * u) * amt, 0.0
        u = ((p - math.pi * 1.5) % math.tau) / math.pi     # swing: paw lifts and reaches forward
        return stride * (-1 + 2 * smooth(u)) * amt, math.sin(u * math.pi) * step_h * amt
    # hind paws take a little step (instead of sliding) while settling into / out of a sit
    settle = math.sin(math.pi * clamp(up)) * 10.0 if 0.0 < up < 1.0 else 0.0
    fo = R["far_off"]
    legs = {}
    # ---- front legs
    L1, L2 = R["fl"]; r_sh, r_el, r_wr = R["fr"]
    for name, far in (("front_near", False), ("front_far", True)):
        S0 = vadd(sh, R["far_off_f"]) if far else sh
        gx, gy = gait(math.pi if far else 0.0)
        px = sh[0] + R["fpaw_dx"] - 7 * up + cr * 44 * (1 - up) + gx + (R["far_off_f"][0] if far else 0.0)
        px += (-10.0 if far else 18.0) * s["cross"]
        wr_pl = (px, -R["wrist_h"] - gy)
        a, e = (s["ab_a"], s["ab_e"]) if far else (s["af_a"], s["af_e"])
        lift = clamp(s["lift_b"] if far else s["lift_f"])
        if leap > 0:
            a = lerp(a, 78.0 if far else 88.0, leap); e = lerp(e, 18.0, leap); lift = max(lift, leap)
        if spl > 0:
            a = lerp(a, 42.0 if far else 28.0, spl); e = lerp(e, 18.0, spl); lift = max(lift, spl)
        d1 = dirv(a); d2 = dirv(a + e)
        el_fk = (S0[0] + d1[0] * L1, S0[1] + d1[1] * L1)
        wr_fk = (el_fk[0] + d2[0] * L2, el_fk[1] + d2[1] * L2)
        wr = vlerp(wr_pl, wr_fk, lift)
        el_ik = ik2(S0, wr, L1, L2, 1)
        if el_ik[1] > -r_el:
            el_ik = (el_ik[0], -r_el)
        el = vlerp(el_ik, el_fk, lift)
        pf = 0.0 if far else clamp(s["paw_face"])
        if pf > 0:
            loc = rot((tx * 1.3 + s["paw_fx"], s["paw_fy"]), head_rot)
            tgt = vadd(head, loc)
            # out of reach: the head dips down to meet the paw (like a cat washing its face)
            dx, dy = tgt[0] - S0[0], tgt[1] - S0[1]; dd = math.hypot(dx, dy)
            excess = dd - 0.9 * (L1 + L2)
            if excess > 0:
                k = excess * 0.8 * pf / dd
                head = (head[0] - dx * k, head[1] - dy * k)
                tgt = vadd(head, loc)
            wr = vlerp(wr, tgt, pf)
            el = vlerp(el, ik2(S0, wr, L1, L2, 1), pf)
        la = math.degrees(math.atan2(wr[1] - el[1], wr[0] - el[0]))
        free = max(lift, pf)
        pang_pl = clamp(gy / max(step_h, 1.0), 0.0, 1.0) * 18.0
        pang = lerp(pang_pl, la - 90.0, free)
        pc = vadd(wr, rot((6.0, 2.0), pang))
        legs[name] = dict(chain=[(S0, r_sh), (el, r_el), (wr, r_wr)], paw=(pc[0], pc[1], R["paw"][0], R["paw"][1], pang),
                          root=(S0, r_sh), point=False, dir=la, free=free)
    # ---- hind legs
    T1, T2 = R["hl"]; r_hip, r_st, r_hk = R["hr"]
    hl = max(leap, spl)
    for name, far in (("hind_near", False), ("hind_far", True)):
        H0 = vadd(hip, fo) if far else hip
        gx, gy = gait(0.0 if far else math.pi)
        px = hip[0] + lerp(R["hpaw_dx"], R["sit_hpaw_dx"], up) + cr * 16 * (1 - up) + gx + (fo[0] if far else 0.0)
        gy += settle * (1.0 if far else 0.6)
        pc_pl = (px, -R["paw"][1] - gy)
        hk_pl = (px + lerp(-6.0, -30.0, up) - 8 * cr, -lerp(R["hock_h"], 10.0, max(up, cr * 0.8)) - gy)
        # mid-air poses: legs stretched back (leap) or stiff and splayed (splay)
        s_u = spl / (hl + 1e-6) if hl > 0 else 0.0
        a1 = lerp(-46.0, -14.0, s_u) if hl > 0 else 0.0
        e1 = lerp(-24.0, -30.0, s_u) if hl > 0 else 0.0
        if far: a1 += 12
        hock_ang = lerp(14.0, 28.0, s_u)
        st_fk = vadd(H0, tuple(v * T1 for v in dirv(a1)))
        hk_fk = vadd(st_fk, tuple(v * T2 for v in dirv(a1 + e1)))
        pc_fk = vadd(hk_fk, tuple(v * 16 for v in dirv(a1 + e1 + hock_ang)))
        hk = vlerp(hk_pl, hk_fk, hl); pc = vlerp(pc_pl, pc_fk, hl)
        st = vlerp(ik2(H0, hk, T1, T2, -1), st_fk, hl)
        pang = lerp(0.0, math.degrees(math.atan2(pc[1] - hk[1], pc[0] - hk[0])) - 90.0, hl)
        fold = up * (1 - hl)
        # sitting: the folded thigh becomes one big round haunch resting on the floor
        hrad_sit = r_hip * 1.45
        hc_sit = (H0[0] + 12, min(H0[1] - 2, -hrad_sit))
        hc = vlerp(vlerp(H0, st, 0.45), hc_sit, fold)
        hrad = lerp(r_hip * 1.04 + 0.25 * math.hypot(st[0] - H0[0], st[1] - H0[1]), hrad_sit, fold)
        legs[name] = dict(chain=[(H0, r_hip), (st, r_st), (hk, r_hk), (pc, r_hk * 0.9)], paw=(pc[0], pc[1], R["paw"][0], R["paw"][1], pang),
                          root=(H0, r_hip), point=False, dir=pang + 90, stifle=st, haunch=(hc, hrad, fold))
    return dict(hip=hip, sh=sh, neck=neck, rump=rump, body=body, head=head, head_rot=head_rot, tx=tx, pitch=pitch,
                legs=legs, B=B)


def leg_path(leg):
    ch = leg["chain"]
    parts = [capsule(ch[i][0], ch[i][1], ch[i + 1][0], ch[i + 1][1]) for i in range(len(ch) - 1)]
    if leg.get("haunch") and leg["haunch"][2] > 0.01:
        (hx, hy), hr, k = leg["haunch"]
        if hr * smooth(k) > 1.5: parts.append(circle(hx, hy, hr * smooth(k)))
    cx, cy, rx, ry, ang = leg["paw"]
    parts.append(rot_oval(cx, cy, rx, ry, ang))
    return union(parts)


def toes(c, P, leg, ol):
    cx, cy, rx, ry, ang = leg["paw"]
    c.save(); c.translate(cx, cy); c.rotate(ang)
    for k in (0.22, 0.58):
        c.drawLine(rx * k, ry * 0.15, rx * k + 1.5, ry * 0.92, P.stroke(ol, 2.6, 0.55))
    c.restore()


def sock(c, P, path, leg, col):
    if col is None: return
    cx, cy, rx, ry, ang = leg["paw"]
    c.save(); c.clipPath(path, doAntiAlias=True)
    c.drawPath(rot_oval(cx - 2, cy - 3, rx * 1.15, ry * 1.55, ang), P.fill(col))
    c.restore()


def draw_leg_back(c, P, leg, fur, paw, ol, ow):
    p = leg_path(leg)
    c.drawPath(p, P.fill(fur)); sock(c, P, p, leg, paw)
    c.drawPath(p, P.stroke(ol, ow)); toes(c, P, leg, ol)


def ribbon(pts, ws):
    """Filled variable-width stroke along the polyline pts (ws = full width at each point): a brush line that can
    swell and taper to nothing, used where an ink contour should melt into the body instead of stopping."""
    n = len(pts)
    left, right = [], []
    for i in range(n):
        p0 = pts[max(0, i - 1)]; p1 = pts[min(n - 1, i + 1)]
        tx, ty = p1[0] - p0[0], p1[1] - p0[1]
        d = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / d, tx / d
        h = ws[i] * 0.5
        left.append((pts[i][0] + nx * h, pts[i][1] + ny * h))
        right.append((pts[i][0] - nx * h, pts[i][1] - ny * h))
    return poly(left + right[::-1])


# direction (character-local) the shoulder contour wraps towards: up and back over the shoulder blade
_SHOULDER_UP = (-0.45, -0.89)


def draw_leg_front(c, P, leg, body, fur, paw, shade_c, ol, ow):
    """Near front leg drawn on the camera side of the torso.

    The leg is filled as one rounded shape (no clipped edge, so markings underneath are covered by the curve of the
    shoulder rather than a straight cut). Outside the torso it gets a crisp outline; inside the torso its two side
    contours turn into brush strokes that follow the round of the shoulder and taper away, the upper/back one wrapping
    further around so the shoulder still reads as a shape."""
    p = leg_path(leg)
    ch = leg["chain"]
    (rx, ry), r_sh = ch[0]
    el, r_el = ch[1]
    wr, r_wr = ch[2]
    pcx, pcy, prx, pry, pang = leg["paw"]
    dx, dy = el[0] - rx, el[1] - ry
    d = math.hypot(dx, dy)
    ux, uy = (dx / d, dy / d) if d > 1e-3 else (0.0, 1.0)
    nx, ny = -uy, ux
    base = math.atan2(uy, ux)
    degenerate = d <= abs(r_sh - r_el) + 0.05
    a = math.acos(clamp((r_sh - r_el) / max(d, abs(r_sh - r_el) + 0.05), -1.0, 1.0))

    c.drawPath(p, P.fill(fur))
    # form shading only where the leg hangs free of the torso; it fades in below the body line instead of starting
    # on a hard edge
    c.saveLayer(None, None)
    shade(c, P, p, shade_c, 8, -6, 0.5)
    eraser = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kDstOut)
    eraser.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 4.5))
    c.drawPath(body, eraser)
    c.restore()
    sock(c, P, p, leg, paw)

    pad = ow + 2.0
    strokes = []
    if degenerate:
        cap_mask = circle(rx, ry, r_sh + pad)
    else:
        sides = []
        for sgn in (1, -1):
            ang = base + sgn * a
            enx, eny = math.cos(ang), math.sin(ang)
            sides.append((enx * _SHOULDER_UP[0] + eny * _SHOULDER_UP[1], sgn, ang, enx, eny))
        lead_sgn = max(sides)[1]
        side_pts = {}
        for _, sgn, ang, enx, eny in sides:
            ax, ay = rx + enx * r_sh, ry + eny * r_sh
            bx, by = el[0] + enx * r_el, el[1] + eny * r_el
            seg_len = math.hypot(bx - ax, by - ay)
            usx, usy = ((bx - ax) / seg_len, (by - ay) / seg_len) if seg_len > 1e-4 else (ux, uy)
            t_full = min(seg_len * 0.65, r_sh * 0.9)
            q1 = vlerp((ax, ay), (bx, by), t_full / max(seg_len, 1e-4))
            side_pts[sgn] = (q1[0] + enx * pad - usx * 1.0, q1[1] + eny * pad - usy * 1.0)
            # centre line: a little past the mask edge (overlaps the crisp outline), up the side of the upper leg to
            # the shoulder, then on around the shoulder's curve
            sweep = math.radians(62.0 if sgn == lead_sgn else 22.0)
            pts = [(q1[0] + usx * 2.0, q1[1] + usy * 2.0)]
            for k in range(1, 7):
                pts.append(vlerp(pts[0], (ax, ay), k / 6))
            n_arc = 12
            for k in range(1, n_arc + 1):
                th = ang + sgn * sweep * k / n_arc
                pts.append((rx + math.cos(th) * r_sh, ry + math.sin(th) * r_sh))
            # widths by arc length: full ink at the start, smooth taper to a point at the end
            acc = [0.0]
            for i in range(1, len(pts)):
                acc.append(acc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
            tot = max(acc[-1], 1e-3)
            hold = 0.25 if sgn == lead_sgn else 0.0
            ws = []
            for s_ in acc:
                u = clamp((s_ / tot - hold) / (1 - hold))
                ws.append(ow * math.cos(u * math.pi / 2) ** 0.9)
            strokes.append(ribbon(pts, ws))
        cap_mask = poly([
            (rx - ux * (r_sh + pad) + nx * (r_sh + pad), ry - uy * (r_sh + pad) + ny * (r_sh + pad)),
            side_pts[1],
            side_pts[-1],
            (rx - ux * (r_sh + pad) - nx * (r_sh + pad), ry - uy * (r_sh + pad) - ny * (r_sh + pad)),
        ])

    # Crisp full-opacity outline outside the body, and inside the body away from the shoulder.
    c.save(); c.clipPath(body, skia.ClipOp.kDifference, True)
    c.drawPath(p, P.stroke(ol, ow))
    c.restore()

    c.save(); c.clipPath(body, doAntiAlias=True)
    c.clipPath(cap_mask, skia.ClipOp.kDifference, True)
    c.drawPath(p, P.stroke(ol, ow))
    c.restore()

    if strokes:
        forearm_inner = union([
            capsule(el, r_el * 0.85, wr, r_wr * 0.85),
            rot_oval(pcx, pcy, prx * 0.85, pry * 0.85, pang),
        ])
        c.save(); c.clipPath(body, doAntiAlias=True)
        c.clipPath(forearm_inner, skia.ClipOp.kDifference, True)
        for sp in strokes:
            c.drawPath(sp, P.fill(ol))
        c.restore()

    toes(c, P, leg, ol)


def ground_shadow(c, s, rig, R):
    sc = s["scale"]; lift = max(0.0, s["bob"])
    a = 0.24 * s["alpha"] * (1 - min(0.6, lift / 160))
    mid = (rig["hip"][0] + rig["sh"][0]) / 2 + 8
    x = s["x"] + s["face"] * sc * mid; y = s["y"]
    rx = R["shadow_rx"] * sc * (1 - min(0.3, lift / 260))
    sh = rad_grad(x, y, rx, [C("#4a2a14", a), C("#4a2a14", a * 0.6), C("#4a2a14", 0)], [0, 0.55, 1])
    c.save(); c.translate(x, y); c.scale(1, 0.2); c.translate(-x, -y)
    c.drawCircle(x, y, rx, skia.Paint(AntiAlias=True, Shader=sh))
    c.restore()


def begin_char(c, s):
    c.save()
    tr = s["tremble"]
    jx = math.sin(s["_t"] * 83) * 2.2 * tr; jy = math.cos(s["_t"] * 71) * 1.2 * tr
    c.translate(s["x"] + jx, s["y"] + jy - s["bob"])
    sq = s["squash"]
    c.scale(s["scale"] * s["face"] / math.sqrt(sq), s["scale"] * sq)
    c.rotate(s["lean"])


def thigh_line(c, P, leg, body, pitch, ol):
    """Haunch contour drawn as a crescent, so the line swells in the middle and tapers to nothing at both ends."""
    (cx, cy), r, fold = leg["haunch"]
    dx, dy = -7.0, lerp(-2.5, 1.5, fold)
    try:
        cres = skia.Op(circle(cx, cy, r), circle(cx + dx, cy + dy, r + 0.6), skia.PathOp.kDifference_PathOp)
    except Exception:
        return
    if cres is None: return
    region = body if r * smooth(fold) < 1.5 else union([body, circle(cx, cy, r * smooth(fold))])
    px, py, prx, pry, pang = leg["paw"]
    c.save(); c.clipPath(region, doAntiAlias=True)
    c.clipPath(skia.Path.Rect(skia.Rect.MakeLTRB(cx - 400, cy - r * lerp(0.55, 0.85, fold), cx + 400, cy + 400)), doAntiAlias=True)
    c.clipPath(rot_oval(px, py - 2, prx * 1.25, pry * 1.6, pang), skia.ClipOp.kDifference, True)   # passes behind the paw
    c.drawPath(cres, P.fill(ol))
    c.restore()


def draw_quadruped(c, s, R, M, head_fn, tail_fn, marks_fn, neck_fn=None):
    P = Painter(s); ol = M["ol"]; ow = 5
    rig = solve(s, R)
    ground_shadow(c, s, rig, R)
    begin_char(c, s)
    L = rig["legs"]
    far_fur = mix(M["fur"], M["shade_c"], 0.55)
    far_paw = mix(M["paw"], M["shade_c"], 0.3) if M["paw"] else None
    tail_fn(c, P, s, rig, M)
    draw_leg_back(c, P, L["hind_far"], far_fur, far_paw, ol, ow)
    draw_leg_back(c, P, L["front_far"], far_fur, far_paw, ol, ow)
    body = rig["body"]
    hn = leg_path(L["hind_near"])
    nb = rig["B"](R["neck_base"])
    fn = leg_path(L["front_near"])
    neck_cap = capsule(nb, R["neck_r"], vadd(rig["head"], (0, 10)), R["neck_r"] * 0.9)
    torso = fill_holes(union([body, hn, neck_cap]))
    neck_core = fill_holes(union([body, neck_cap]))
    c.drawPath(torso, P.fill(M["fur"]))
    shade(c, P, torso, M["shade_c"], 11, -9, 0.7)
    marks_fn(c, P, s, rig, M, body, chest=neck_core)
    sock(c, P, hn, L["hind_near"], M["paw"])
    c.save(); c.clipPath(fn, skia.ClipOp.kDifference, True)
    c.drawPath(torso, P.stroke(ol, ow))
    c.restore()
    thigh_line(c, P, L["hind_near"], body, rig["pitch"], ol)
    toes(c, P, L["hind_near"], ol)
    over_head = L["front_near"].get("free", 0.0) > 0.25 or s["paw_face"] > 0.01 or s["arm_over"] > 0.01
    if not over_head:
        draw_leg_front(c, P, L["front_near"], body, M["fur"], M["paw"], M["shade_c"], ol, ow)
    if neck_fn:
        neck_fn(c, P, s, rig, M, neck_core)
    c.save(); c.translate(*rig["head"]); c.rotate(rig["head_rot"])
    head_fn(c, P, s, rig, M)
    c.restore()
    if over_head:
        draw_leg_front(c, P, L["front_near"], body, M["fur"], M["paw"], M["shade_c"], ol, ow)
    c.restore()
    if s["shock"] > 0.01:
        hx, hy = to_world(s, rig["head"])
        draw_shock_lines(c, hx, hy - 105 * s["scale"], s["shock"], s["_t"])
    return rig


# ------------------------------------------------------------------ world-space helpers (props, bubbles, iris...)
def to_world(s, p):
    x, y = rot(p, s["lean"]); sq = s["squash"]
    return s["x"] + x * s["scale"] * s["face"] / math.sqrt(sq), s["y"] - s["bob"] + y * s["scale"] * sq

def _state(s):
    if "_t" in s and len(s) >= len(DEFAULTS): return s
    d = dict(DEFAULTS); d.update(s); d.setdefault("_t", 0.0); return d

def rig_of(s, who):
    return solve(_state(s), MILO_R if who == "milo" else PHOEBE_R)

def head_world(s, who):
    return to_world(s, rig_of(s, who)["head"])

def head_point_world(s, who, local):
    r = rig_of(s, who)
    return to_world(s, vadd(r["head"], rot(local, r["head_rot"])))

def nose_world(s, who):
    r = rig_of(s, who)
    return to_world(s, vadd(r["head"], rot((r["tx"] * 1.45, 12), r["head_rot"])))

def mouth_world(s, who):
    r = rig_of(s, who)
    return to_world(s, vadd(r["head"], rot((r["tx"] * 1.45 + 8, 42), r["head_rot"])))

def paw_world(s, who, front=True):
    r = rig_of(s, who)
    cx, cy = r["legs"]["front_near" if front else "front_far"]["paw"][:2]
    return to_world(s, (cx, cy))


# ------------------------------------------------------------------ Milo
MILO = dict(fur="#f3d3a0", light="#fff2dc", shade_c="#d9a86e", brown="#a86b43", brown_d="#7d4a2c",
            ol="#4a2f22", nose="#2b201e", collar="#e2574c", tag="#f7c948", iris="#6b3e26", paw="#fff2dc")

MILO_R = dict(
    hip=(-98.0, -80.0), sit_hip=(-60.0, -38.0), beg_hip=(-22.0, -34.0),
    sit_pitch=-30.0, beg_pitch=-74.0, crouch_dy=32.0,
    spine=(88.0, -4.0), neck=(100.0, -40.0), rump=(-30.0, -26.0), head_off=(-2.0, -86.0), neck_base=(92.0, -24.0), neck_r=36.0,
    body=[(-40, -8), (-32, -36), (-6, -48), (40, -48), (84, -50), (112, -36), (124, -6), (114, 24), (86, 36),
          (46, 32), (8, 34), (-24, 28), (-38, 14)],
    fl=(36.0, 34.0), fr=(20.0, 15.0, 13.5), wrist_h=13.0, fpaw_dx=3.0,
    hl=(22.0, 38.0), hr=(30.0, 16.0, 13.5), hock_h=24.0, hpaw_dx=5.0, sit_hpaw_dx=47.0,
    paw=(17.5, 11.5), far_off=(17.0, -6.0), far_off_f=(20.0, -6.0),
    stride=28.0, step_h=16.0, turn_px=18.0, shadow_rx=120.0,
)


def milo_tail(c, P, s, rig, M):
    t = s["_t"]; ol = M["ol"]
    wag = s["tail"] + math.sin(t * s["tail_speed"]) * s["tail_amp"]
    c.save(); c.translate(*rig["rump"]); c.rotate(rig["pitch"] * 0.5 + wag * 30 - 8)
    pts = spline([(6, 6), (-16, -10), (-28, -34), (-26, -58)], 5)
    p = tube(pts, 12.5, 7.5)
    c.drawPath(p, P.fill(M["fur"]))
    c.save(); c.clipPath(p, doAntiAlias=True); c.drawCircle(-26, -60, 16, P.fill(M["brown"])); c.restore()
    c.drawPath(p, P.stroke(ol, 5))
    c.restore()


def milo_marks(c, P, s, rig, M, body, chest=None):
    B = rig["B"]; pitch = rig["pitch"]
    # chest blaze: a tall oval set forward on the chest so its inner edge is one smooth curve lying just under the
    # resting near front leg; it runs from the throat (clipped to body + neck) down to the front of the chest
    c.save(); c.clipPath(chest if chest is not None else body, doAntiAlias=True)
    cx, cy = B((124, 0)); c.drawPath(rot_oval(cx, cy, 20, 44, pitch), P.fill(M["light"]))
    c.restore()
    c.save(); c.clipPath(body, doAntiAlias=True)
    cx, cy = B((14, -44)); c.drawPath(rot_oval(cx, cy, 46, 22, pitch - 4), P.fill(M["brown"]))
    shade(c, P, rot_oval(cx, cy, 46, 22, pitch - 4), M["brown_d"], 8, -8, 0.6)
    c.restore()


def milo_collar(c, P, s, rig, M, neck_core):
    """Curved collar band fitted snugly edge-to-edge around Milo's neck + dangling gold tag."""
    nb = rig["B"](MILO_R["neck_base"])
    nt = vadd(rig["head"], (0, 10))
    c0 = vlerp(nb, nt, 0.20)
    neck_deg = math.degrees(math.atan2(nt[1] - nb[1], nt[0] - nb[0])) + 90.0
    up = max(clamp(s["sit"]), clamp(s["beg"]))
    ang = neck_deg + 10.0 * (1.0 - up)
    r_neck = lerp(MILO_R["neck_r"], MILO_R["neck_r"] * 0.9, 0.20)
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    x_front = r_neck
    for d in range(int(r_neck), int(r_neck) + 19):
        if neck_core.contains(c0[0] + ca * d, c0[1] + sa * d) or neck_core.contains(c0[0] + ca * d - sa * 4, c0[1] + sa * d + ca * 4):
            x_front = float(d)
    x_right = x_front + 3.5

    x_back = r_neck
    if not neck_core.contains(c0[0] - ca * (r_neck + 22), c0[1] - sa * (r_neck + 22)):
        for d in range(int(r_neck), int(r_neck) + 13):
            if neck_core.contains(c0[0] - ca * d, c0[1] - sa * d):
                x_back = float(d)
    x_left = -(x_back + 3.5)

    xm = 0.5 * (x_left + x_right)
    half_h, sag, cap = 6.5, 11.0, 4.0
    ribbon = skia.Path()
    ribbon.moveTo(x_left, -half_h)
    ribbon.quadTo(xm, -half_h + sag, x_right, -half_h)
    ribbon.cubicTo(x_right + cap, -half_h * 0.5, x_right + cap, half_h * 0.5, x_right, half_h)
    ribbon.quadTo(xm, half_h + sag, x_left, half_h)
    ribbon.cubicTo(x_left - cap, half_h * 0.5, x_left - cap, -half_h * 0.5, x_left, -half_h)
    ribbon.close()

    c.save(); c.translate(*c0); c.rotate(ang)
    c.drawPath(ribbon, P.fill(M["collar"]))
    shade(c, P, ribbon, "#a82d26", 0, -5, 0.55)
    c.drawPath(ribbon, P.stroke(M["ol"], 4.5))
    c.restore()

    u = clamp(0.55 + s["turn"] * 0.45, 0.25, 0.82)
    bx = (1 - u) ** 2 * x_left + 2 * u * (1 - u) * xm + u * u * x_right
    by = half_h + 2 * u * (1 - u) * sag
    ax, ay = vadd(c0, rot((bx, by), ang))
    c.drawCircle(ax, ay + 1.5, 3.0, P.stroke(M["ol"], 2.5))
    tx, ty = ax, ay + 8.5
    P.draw(c, circle(tx, ty, 8.5), M["tag"], M["ol"], 3.5)
    c.drawCircle(tx - 2.5, ty - 2.5, 2.4, P.fill("#fff6c9"))


def draw_milo_head(c, P, s, rig, M):
    t = s["_t"]; ol = M["ol"]; ow = 5; tx = rig["tx"]; sniff = s["sniff"]
    ear_sw = s["ear_swing"] + math.sin(t * 3) * 2
    perk = s["ear_perk"]
    head = blob(ellipse_pts(0, 0, 92, 80, 20, lambda a: 1.0 + 0.07 * max(0.0, math.sin(a)) ** 3 * abs(math.cos(a)) ** 0.5))
    c.drawPath(head, P.fill(M["fur"]))
    shade(c, P, head, M["shade_c"], 12 + tx * 0.3, -12, 0.65)
    # eye patch
    patch = blob([(-33 + tx - 30, -36), (-33 + tx + 4, -44), (-33 + tx + 30, -30), (-33 + tx + 28, 6), (-33 + tx + 4, 24), (-33 + tx - 26, 12)])
    c.save(); c.clipPath(head, doAntiAlias=True); c.drawPath(patch, P.fill(M["brown"])); c.restore()
    # muzzle
    c.drawPath(oval(tx * 1.25, 34, 50, 34), P.fill(M["light"]))
    c.drawPath(head, P.stroke(ol, ow))
    # floppy ears: outline fades where they grow out of the head
    for side in (-1, 1):
        dr = s["droop"]
        c.save(); c.translate(side * 70 + tx * 0.35 - side * dr * 10, -48 + dr * 26)
        c.rotate(-side * (6 + perk * 75) + ear_sw + side * dr * 30)
        ear = blob([(side * -10, -12), (side * 14, -12), (side * 30, 26), (side * 28, 70), (side * 12, 86), (side * -6, 74), (side * -14, 30)])
        c.drawPath(ear, P.fill(M["brown"]))
        shade(c, P, ear, M["brown_d"], -side * 7, -6, 0.75)
        inv = skia.Matrix(); c.getTotalMatrix().invert(inv)
        c.restore()
        c.save(); c.translate(side * 70 + tx * 0.35 - side * dr * 10, -48 + dr * 26)
        c.rotate(-side * (6 + perk * 75) + ear_sw + side * dr * 30)
        hp = skia.Path(head)
        m = skia.Matrix(); m.setRotate(-(-side * (6 + perk * 75) + ear_sw + side * dr * 30))
        m.preTranslate(-(side * 70 + tx * 0.35 - side * dr * 10), -(-48 + dr * 26))
        hp.transform(m)
        c.save(); c.clipPath(hp, skia.ClipOp.kDifference, True); c.drawPath(ear, P.stroke(ol, ow)); c.restore()
        c.save(); c.clipPath(hp, doAntiAlias=True); c.drawPath(ear, P.faded_stroke(ol, ow, side * 2, -10, 14, 34)); c.restore()
        c.restore()
    ck = s["cheeks"]
    if ck > 0.01:
        for side in (-1, 1):
            cp = circle(side * 56 + tx, 34, 26 * ck)
            c.drawPath(cp, P.fill(M["fur"])); c.drawPath(cp, P.stroke(ol, ow))
        c.drawPath(oval(tx * 1.25, 34, 50, 34), P.fill(M["light"]))
    if s["blush"] > 0.01:
        for side in (-1, 1):
            c.drawPath(oval(side * 60 + tx, 26, 15, 9), fill("#ff8a8a", 0.55 * s["blush"] * s["alpha"]))
    esz = s["eye_size"]
    for side in (-1, 1):
        far = (side == 1 and s["turn"] > 0) or (side == -1 and s["turn"] < 0)
        squeeze = 1 - abs(s["turn"]) * 0.12 if far else 1.0
        draw_eye(c, P, side * 33 + tx, -6, 21 * esz * squeeze, 26 * esz, s, side, cat=False, ol=ol,
                 lidcol=M["brown"] if side == -1 else M["fur"], iris=M["iris"])
    draw_sunglasses(c, P, tx, -6, s, ol)
    draw_tear(c, P, 40 + tx, 18, s["tear"], t)
    draw_brows(c, P, tx, -48 - (esz - 1) * 22, s, M["brown_d"], 7, 33, 13)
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


def draw_milo(c, s):
    return draw_quadruped(c, s, MILO_R, MILO, draw_milo_head, milo_tail, milo_marks, milo_collar)


# ------------------------------------------------------------------ Phoebe
PHOEBE = dict(fur="#aab6cc", light="#fbf7f2", shade_c="#8794ad", stripe="#6f7c96", ol="#343a52",
              inner="#f6b0c0", nose="#f27d98", iris="#5fbf86", bow="#ff7aa8", bow_d="#d94f84", paw="#fbf7f2")

PHOEBE_R = dict(
    hip=(-94.0, -82.0), sit_hip=(-56.0, -36.0), beg_hip=(-20.0, -34.0),
    sit_pitch=-37.0, beg_pitch=-76.0, crouch_dy=34.0,
    spine=(84.0, -4.0), neck=(94.0, -34.0), rump=(-28.0, -20.0), head_off=(0.0, -77.0), neck_base=(88.0, -20.0), neck_r=33.0,
    body=[(-36, -6), (-28, -30), (-4, -40), (40, -40), (80, -42), (104, -30), (112, -4), (102, 20), (78, 28),
          (40, 24), (6, 26), (-22, 22), (-34, 10)],
    fl=(39.0, 37.0), fr=(17.0, 13.0, 12.0), wrist_h=12.0, fpaw_dx=3.0,
    hl=(21.0, 40.0), hr=(26.0, 14.0, 12.0), hock_h=25.0, hpaw_dx=5.0, sit_hpaw_dx=43.0,
    paw=(15.5, 10.5), far_off=(16.0, -6.0), far_off_f=(19.0, -6.0),
    stride=28.0, step_h=17.0, turn_px=17.0, shadow_rx=112.0,
)

# head outline: soft rounded top, full cheeks with a little fluff scallop, rounded chin (right half, mirrored)
_PHOEBE_HALF = [(34, -64), (60, -54), (77, -33), (84, -8), (87, 12), (93, 25), (83, 30), (85, 41), (64, 56), (33, 66)]
PHOEBE_HEAD = [(0, -67)] + _PHOEBE_HALF + [(0, 70)] + [(-x, y) for (x, y) in reversed(_PHOEBE_HALF)]


def cat_ear(w, L, tipx):
    p = skia.Path()
    p.moveTo(-w, 20)
    p.cubicTo(-w * 0.92, -L * 0.3, tipx - 15, -L, tipx, -L)
    p.cubicTo(tipx + 15, -L, w * 0.92, -L * 0.3, w, 20)
    p.close()
    return p


def phoebe_tail(c, P, s, rig, M):
    t = s["_t"]; ol = M["ol"]
    sw = s["tail"] + math.sin(t * s["tail_speed"] * 0.35) * (0.35 + s["tail_amp"])
    c.save(); c.translate(*rig["rump"]); c.rotate(rig["pitch"] * 0.6)
    pts = spline([(6, 4), (-24, -4), (-46, -24), (-54 + sw * 8, -58), (-46 + sw * 20, -92), (-56 + sw * 34, -122)], 5)
    p = tube(pts, 10.5, 8.0)
    c.drawPath(p, P.fill(M["fur"]))
    c.save(); c.clipPath(p, doAntiAlias=True)
    for i in (11, 16, 21):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]
        nx, ny = -(y1 - y0), (x1 - x0); ln = math.hypot(nx, ny) + 1e-6; nx /= ln; ny /= ln
        x, y = pts[i]
        c.drawLine(x - nx * 14, y - ny * 14, x + nx * 14, y + ny * 14, P.stroke(M["stripe"], 6.5))
    c.drawCircle(pts[-1][0], pts[-1][1], 13, P.fill(M["stripe"]))
    c.restore()
    c.drawPath(p, P.stroke(ol, 5))
    c.restore()


def phoebe_marks(c, P, s, rig, M, body, chest=None):
    B = rig["B"]; pitch = rig["pitch"]
    c.save(); c.clipPath(body, doAntiAlias=True)
    for bx in (-4, 20, 44):
        c.drawPath(curve([B((bx, -46)), B((bx + 5, -30)), B((bx - 1, -16))]), P.stroke(M["stripe"], 7))
    c.restore()
    # chest blaze (see milo_marks)
    c.save(); c.clipPath(chest if chest is not None else body, doAntiAlias=True)
    cx, cy = B((116, 0)); c.drawPath(rot_oval(cx, cy, 17, 40, pitch), P.fill(M["light"]))
    c.restore()


def draw_phoebe_head(c, P, s, rig, M):
    t = s["_t"]; ol = M["ol"]; ow = 5; tx = rig["tx"]; perk = s["ear_perk"]; dr = s["droop"]; sniff = s["sniff"]
    head = blob(PHOEBE_HEAD)
    ears, inners, tfs = [], [], []
    for side in (-1, 1):
        m = skia.Matrix(); m.setTranslate(side * 47 + tx * 0.5, -38)
        m.preRotate(side * (17 - perk * 12 + dr * 48) + s["ear_swing"] * side + math.sin(t * 2.3 + side) * 1.5)
        e = cat_ear(30, 64 + perk * 12, side * 6); e.transform(m); ears.append(e)
        i = cat_ear(15, 44 + perk * 9, side * 4); i.offset(0, 3); i.transform(m); inners.append(i)
        tfs.append(m)
    sil = union([head] + ears)
    c.drawPath(sil, P.fill(M["fur"]))
    c.save(); c.clipPath(head, skia.ClipOp.kDifference, True)
    for i in inners: c.drawPath(i, P.fill(M["inner"]))
    c.restore()
    shade(c, P, sil, M["shade_c"], 12 + tx * 0.3, -12, 0.55)
    # tabby forehead stripes + cheek stripes
    c.save(); c.clipPath(head, doAntiAlias=True)
    for dx in (-17, 0, 17):
        x0 = dx + tx * 0.6
        c.drawPath(poly([(x0 - 6, -68), (x0 + 6, -68), (x0 + 1.5, -44 + abs(dx) * 0.5), (x0 - 1.5, -44 + abs(dx) * 0.5)]), P.fill(M["stripe"]))
    for side in (-1, 1):
        c.drawPath(curve([(side * 90, -14), (side * 80, -11), (side * 73, -6)]), P.stroke(M["stripe"], 5))
    c.restore()
    # muzzle puff
    mx = tx * 1.4
    c.drawPath(blob([(mx - 38, 28), (mx - 21, 12), (mx, 17), (mx + 21, 12), (mx + 38, 28), (mx + 25, 48), (mx, 51), (mx - 25, 48)]), P.fill(M["light"]))
    c.drawPath(sil, P.stroke(ol, ow))
    if s["napkin"] > 0.5:
        draw_napkin(c, P, head, sil, tx, t, ol)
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
    bx, by = tfs[0].mapXY(4, -14)
    c.save(); c.translate(bx, by); c.rotate(-20)
    for side in (-1, 1):
        wing = blob([(0, 0), (side * 22, -14), (side * 26, 4), (side * 20, 14)])
        P.draw(c, wing, M["bow"], M["bow_d"], 3.5)
    P.draw(c, circle(0, 0, 7), M["bow"], M["bow_d"], 3.5)
    c.restore()
    draw_sweat(c, P, 66 + tx, -44, s["sweat"], t)


def draw_phoebe(c, s):
    return draw_quadruped(c, s, PHOEBE_R, PHOEBE, draw_phoebe_head, phoebe_tail, phoebe_marks)


# ------------------------------------------------------------------ presets
# Front-leg poses. One-paw gestures lift the near front leg (af_*); two-paw poses rear up (beg) and lift both.
def _legs(**kw):
    d = dict(af_a=10.0, af_e=0.0, ab_a=10.0, ab_e=0.0, lift_f=0.0, lift_b=0.0, paw_face=0.0, beg=0.0,
             paw_f="paw", paw_b="paw", cross=0.0, arm_over=0.0)
    d.update({k: (float(v) if isinstance(v, int) else v) for k, v in kw.items()})
    return d

ARMS = {
    "rest":      _legs(),
    "point_up":  _legs(lift_f=1, af_a=108, af_e=22, paw_f="point"),
    "point_fwd": _legs(lift_f=1, af_a=86, af_e=12, paw_f="point"),
    "finger_up": _legs(lift_f=1, af_a=92, af_e=48, paw_f="point"),
    "lick":      _legs(lift_f=1, af_a=150, af_e=30, paw_face=1, paw_fx=10, paw_fy=58, arm_over=1),
    "sommelier": _legs(lift_f=1, af_a=72, af_e=68),
    "present":   _legs(lift_f=1, af_a=85, af_e=25),
    "clasp":     _legs(beg=1, lift_f=1, lift_b=1, af_a=62, af_e=90, ab_a=68, ab_e=86),
    "pinch":     _legs(lift_f=1, af_a=78, af_e=58, paw_f="point"),
    "shrug":     _legs(beg=0.8, lift_f=1, lift_b=1, af_a=90, af_e=36, ab_a=98, ab_e=32),
    "wave_off":  _legs(lift_f=1, af_a=82, af_e=44),
    "cross":     _legs(cross=1),
    "tiptoe":    _legs(),
    "hide":      _legs(),
    "hands_up":  _legs(beg=1, lift_f=1, lift_b=1, af_a=108, af_e=30, ab_a=116, ab_e=26),
    "push":      _legs(beg=1, lift_f=1, lift_b=1, af_a=80, af_e=18, ab_a=74, ab_e=18),
    "run":       _legs(),
    "reach_up":  _legs(lift_f=1, af_a=112, af_e=22, arm_over=1),
    "waiter":    _legs(beg=1, lift_f=1, lift_b=1, af_a=80, af_e=36, ab_a=35, ab_e=25),
    "shush":     _legs(lift_f=1, af_a=150, af_e=30, paw_face=1, paw_fx=6, paw_fy=52, paw_f="point", arm_over=1),
    "glasses":   _legs(lift_f=1, af_a=160, af_e=30, paw_face=1, paw_fx=0, paw_fy=-4, paw_f="point", arm_over=1),
    "spy":       _legs(lift_f=1, af_a=84, af_e=14, paw_f="point"),
    "thumb":     _legs(lift_f=1, af_a=74, af_e=66, paw_f="point"),
    "slump":     _legs(),
    "chin":      _legs(lift_f=1, af_a=120, af_e=60, paw_face=1, paw_fx=0, paw_fy=70),
    "nose_tap":  _legs(lift_f=1, af_a=150, af_e=20, paw_face=1, paw_fx=6, paw_fy=14, paw_f="point", arm_over=1),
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
