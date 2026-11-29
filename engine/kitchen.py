"""Grandma's kitchen: static background pictures + animated props (plate of cookies, lamp, clock, plant...)."""
import math, random
import skia
from common import W, H, noise1, clamp, smooth, lerp
from gfx import *

OL = "#5a3a2a"        # warm outline colour for props
WALL_Y = 655          # wall / floor line
TABLE_X, TABLE_Y = 1090, 548
PLATE_Y = TABLE_Y - 6
DOOR = (1590, 200, 1830, WALL_Y)      # x0, top of arch, x1, bottom
PLANT_X, PLANT_Y = 1340, 975

# ----------------------------------------------------------------- floor
WX0, WX1 = -340, W + 340

def floor_tiles(c):
    yh = 300.0; K = WALL_Y - yh
    def proj(X, z):
        return 960 + X / z, yh + K / z
    zs = [1.0]
    while zs[-1] > 0.3: zs.append(zs[-1] - 0.072)
    c.drawRect(skia.Rect.MakeLTRB(WX0, WALL_Y, WX1, H + 100), fill("#f4e3c6"))
    for r in range(len(zs) - 1):
        z0, z1 = zs[r], zs[r + 1]
        for i in range(-30, 30):
            if (i + r) % 2 == 0: continue
            X0, X1 = i * 128 - 64, (i + 1) * 128 - 64
            pts = [proj(X0, z0), proj(X1, z0), proj(X1, z1), proj(X0, z1)]
            if max(p[0] for p in pts) < WX0 or min(p[0] for p in pts) > WX1: continue
            c.drawPath(poly(pts), fill("#e7b58f"))
    # grout lines
    gp = stroke("#d9b58f", 2, 0.55)
    for z in zs:
        y = yh + K / z
        if y < H + 100: c.drawLine(WX0, y, WX1, y, gp)
    for i in range(-30, 31):
        X = i * 128 - 64
        a = proj(X, 1.0); b = proj(X, zs[-1])
        c.drawLine(a[0], a[1], b[0], b[1], gp)
    # soft darkening near wall and toward the front
    c.drawRect(skia.Rect.MakeLTRB(WX0, WALL_Y, WX1, WALL_Y + 140),
               fill("#000000", 1, shader=lin_grad(0, WALL_Y, 0, WALL_Y + 140, [C("#6b3f22", 0.22), C("#6b3f22", 0.0)])))
    c.drawRect(skia.Rect.MakeLTRB(WX0, H - 260, WX1, H + 100),
               fill("#000000", 1, shader=lin_grad(0, H - 260, 0, H, [C("#5a2f18", 0.0), C("#5a2f18", 0.18)])))

# ----------------------------------------------------------------- wall
def wall(c):
    c.drawRect(skia.Rect.MakeLTRB(WX0, -100, WX1, WALL_Y), fill("#fbe8c4"))
    # wallpaper stripes with little dotted flowers
    for i in range(-320, W + 340, 80):
        c.drawRect(skia.Rect.MakeXYWH(i, -100, 34, 550), fill("#f6dcae", 0.85))
    rnd = random.Random(3)
    for i in range(-320, W + 340, 80):
        for j in range(30, 440, 70):
            x = i + 57; y = j + (35 if (i // 80) % 2 else 0)
            for k in range(5):
                a = k * math.tau / 5
                c.drawCircle(x + math.cos(a) * 5, y + math.sin(a) * 5, 3.2, fill("#f0b9a0", 0.55))
            c.drawCircle(x, y, 2.4, fill("#f7d27a", 0.8))
    # crown molding
    c.drawRect(skia.Rect.MakeLTRB(WX0, -100, WX1, 26), fill("#fff3df"))
    c.drawLine(WX0, 26, WX1, 26, stroke("#d8bb92", 3))
    # wainscoting
    c.drawRect(skia.Rect.MakeLTRB(WX0, 452, WX1, WALL_Y), fill("#a9cba4"))
    for x in range(-340, W + 340, 150):
        draw(c, rrect(x + 18, 482, 114, 140, 8), fc="#9bbf95", oc="#89ad84", ow=3)
        c.drawLine(x + 22, 486, x + 128, 486, stroke("#c3dcbc", 3))
    c.drawRect(skia.Rect.MakeLTRB(WX0, 440, WX1, 462), fill("#fff6e6"))
    c.drawLine(WX0, 440, WX1, 440, stroke("#d8bb92", 3)); c.drawLine(WX0, 462, WX1, 462, stroke("#8fb08a", 3))
    c.drawRect(skia.Rect.MakeLTRB(WX0, WALL_Y - 22, WX1, WALL_Y), fill("#f3e2c4"))
    c.drawLine(WX0, WALL_Y - 22, WX1, WALL_Y - 22, stroke("#d5b994", 3))
    c.drawLine(WX0, WALL_Y, WX1, WALL_Y, stroke("#b98f68", 3))

def window_back(c):
    """Opening of the window (frame+sill); sky is drawn dynamically into WINDOW_PANES."""
    x0, y0, x1, y1 = 135, 120, 415, 390
    draw(c, rrect(x0 - 22, y0 - 22, x1 - x0 + 44, y1 - y0 + 44, 14), fc="#fff7ea", oc=OL, ow=4)

WINDOW_PANES = (135, 120, 415, 390)

def sky(c, t):
    x0, y0, x1, y1 = WINDOW_PANES
    c.save(); c.clipRect(skia.Rect.MakeLTRB(x0, y0, x1, y1))
    c.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), fill("#000", 1, shader=lin_grad(0, y0, 0, y1, ["#8fd3f7", "#d9f2ff"])))
    c.drawCircle(370, 165, 60, fill("#fff6c9", 0.55, blur=18)); c.drawCircle(370, 165, 26, fill("#fff3b0"))
    for i, (cx, cy, s) in enumerate([(150, 175, 1.0), (330, 230, 0.8), (470, 150, 0.9)]):
        x = x0 + ((cx + t * 9 * (1 + i * 0.3)) % 420) - 60
        for dx, dy, r in [(0, 0, 22), (24, -10, 26), (50, 0, 20), (25, 8, 20)]:
            c.drawCircle(x + dx * s, cy + dy * s, r * s, fill("#ffffff", 0.95))
    # hills + tree
    hill = blob([(x0 - 40, y1 + 10), (x0 + 40, 318), (x0 + 150, 300), (x1 - 30, 322), (x1 + 50, y1 + 10)])
    c.drawPath(hill, fill("#8fcf7a"))
    c.drawPath(blob([(x0 + 120, y1 + 10), (x0 + 200, 338), (x1 + 30, 330), (x1 + 60, y1 + 10)]), fill("#79bd68"))
    c.drawRect(skia.Rect.MakeXYWH(x0 + 52, 300, 10, 50), fill("#8a5a3b"))
    sway = math.sin(t * 1.3) * 2
    for dx, dy, r in [(0, -10, 30), (-20, 5, 22), (22, 3, 24), (0, 12, 22)]:
        c.drawCircle(x0 + 57 + dx + sway, 295 + dy, r, fill("#5daf58"))
    c.restore()

def window_front(c):
    x0, y0, x1, y1 = WINDOW_PANES
    fr = "#fff7ea"
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    c.drawRect(skia.Rect.MakeLTRB(mx - 6, y0, mx + 6, y1), fill(fr)); c.drawRect(skia.Rect.MakeLTRB(x0, my - 6, x1, my + 6), fill(fr))
    c.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), stroke(OL, 4))
    c.drawRect(skia.Rect.MakeLTRB(mx - 6, y0, mx + 6, y1), stroke("#e4cfb0", 2))
    c.drawRect(skia.Rect.MakeLTRB(x0, my - 6, x1, my + 6), stroke("#e4cfb0", 2))
    # glass shine
    c.drawPath(poly([(x0 + 20, y0 + 10), (x0 + 50, y0 + 10), (x0 + 12, y0 + 90), (x0 + 6, y0 + 70)]), fill("#ffffff", 0.35))
    # sill + flower pot
    draw(c, rrect(x0 - 40, y1 + 14, x1 - x0 + 80, 20, 6), fc="#fff3df", oc=OL, ow=4)
    draw(c, poly([(330, y1 + 14), (370, y1 + 14), (364, y1 - 18), (336, y1 - 18)]), fc="#d9774a", oc=OL, ow=3)
    for a in (-0.5, 0.0, 0.5):
        c.drawLine(350, y1 - 18, 350 + math.sin(a) * 26, y1 - 48 + abs(a) * 10, stroke("#4f9a4a", 4))
    for a, col in ((-0.5, "#ff8fab"), (0.0, "#ffd166"), (0.5, "#ff8fab")):
        fx, fy = 350 + math.sin(a) * 26, y1 - 50 + abs(a) * 10
        for k in range(5):
            b = k * math.tau / 5
            c.drawCircle(fx + math.cos(b) * 6, fy + math.sin(b) * 6, 5, fill(col))
        c.drawCircle(fx, fy, 4, fill("#fff3b0"))
    # gingham curtains
    def gingham(path, x0g, x1g, y0g, y1g):
        c.save(); c.clipPath(path, doAntiAlias=True)
        c.drawPath(path, fill("#fff9f0"))
        for x in range(int(x0g), int(x1g), 22):
            c.drawRect(skia.Rect.MakeLTRB(x, y0g, x + 11, y1g), fill("#e0525a", 0.45))
        for y in range(int(y0g), int(y1g), 22):
            c.drawRect(skia.Rect.MakeLTRB(x0g, y, x1g, y + 11), fill("#e0525a", 0.45))
        c.restore(); c.drawPath(path, stroke("#9c3a3a", 3.5))
    left = blob([(x0 - 50, y0 - 18), (x0 + 60, y0 - 18), (x0 + 30, y0 + 120), (x0 + 6, y0 + 180), (x0 + 30, y1 + 10), (x0 - 52, y1 + 10), (x0 - 56, y0 + 150)])
    right = blob([(x1 + 50, y0 - 18), (x1 - 60, y0 - 18), (x1 - 30, y0 + 120), (x1 - 6, y0 + 180), (x1 - 30, y1 + 10), (x1 + 52, y1 + 10), (x1 + 56, y0 + 150)])
    gingham(left, x0 - 60, x0 + 70, y0 - 20, y1 + 14)
    gingham(right, x1 - 70, x1 + 60, y0 - 20, y1 + 14)
    for x in (x0 + 4, x1 - 4):
        draw(c, oval(x, y0 + 182, 12, 9), fc="#e0525a", oc="#9c3a3a", ow=3)
    # valance with scallops
    val = skia.Path(); val.moveTo(x0 - 62, y0 - 34); val.lineTo(x1 + 62, y0 - 34); val.lineTo(x1 + 62, y0 + 8)
    n = 8; wv = (x1 - x0 + 124) / n
    for i in range(n):
        xa = x1 + 62 - i * wv
        val.quadTo(xa - wv / 2, y0 + 36, xa - wv, y0 + 8)
    val.close()
    gingham(val, x0 - 70, x1 + 70, y0 - 40, y0 + 40)
    draw(c, rrect(x0 - 72, y0 - 44, x1 - x0 + 144, 12, 6), fc="#c98b5a", oc=OL, ow=3)

# ----------------------------------------------------------------- counter (left)
def counter(c):
    x0, x1 = -330, 430
    top = 468
    # upper cabinet far left
    draw(c, rrect(-340, 40, 425, 300, 10), fc="#8cc7bd", oc=OL, ow=4)
    for dx in (-310, -160, -10):
        draw(c, rrect(dx, 60, 125 if dx < 0 else 75, 260, 8), fc="#9ed3c9", oc="#6fa99f", ow=3)
        draw(c, circle(dx + (62 if dx < 0 else 62), 200, 7), fc="#f2c26b", oc=OL, ow=3)
    # lower cabinets
    draw(c, rect(x0, top + 20, x1 - x0, 230), fc="#8cc7bd", oc=OL, ow=4)
    for dx in (0, 150, 300, 450, 600):
        draw(c, rrect(x0 + 32 + dx, top + 44, 124, 170, 8), fc="#9ed3c9", oc="#6fa99f", ow=3)
        draw(c, circle(x0 + 94 + dx, top + 70, 7), fc="#f2c26b", oc=OL, ow=3)
    draw(c, rect(x0, top + 236, x1 - x0, 18), fc="#5f8d86", oc=OL, ow=3)
    # countertop
    draw(c, rrect(x0 - 10, top - 6, x1 - x0 + 30, 30, 6), fc="#d9a066", oc=OL, ow=4)
    c.drawLine(x0, top + 6, x1 + 10, top + 6, stroke("#e9bb85", 3))
    # cookie jar
    jx, jy = 95, top - 6
    draw(c, blob([(jx - 48, jy), (jx - 54, jy - 60), (jx - 40, jy - 98), (jx + 40, jy - 98), (jx + 54, jy - 60), (jx + 48, jy)]), fc="#f6e9da", oc=OL, ow=4)
    c.drawPath(blob([(jx - 30, jy - 85), (jx - 40, jy - 55), (jx - 34, jy - 22)], close=False), stroke("#ffffff", 6, 0.8))
    draw(c, rrect(jx - 44, jy - 112, 88, 18, 8), fc="#e57373", oc=OL, ow=4)
    draw(c, circle(jx, jy - 120, 10), fc="#e57373", oc=OL, ow=4)
    draw_text(c, "COOKIES", jx, jy - 48, font("title", 20), fc="#c75a5a")
    # flour canister
    fx = 205
    draw(c, rrect(fx - 34, top - 92, 68, 88, 10), fc="#ffd59e", oc=OL, ow=4)
    draw(c, rrect(fx - 38, top - 104, 76, 18, 6), fc="#c98b5a", oc=OL, ow=3)
    draw_text(c, "FLOUR", fx, top - 42, font("title", 17), fc="#a86b3c")
    # mixing bowl with whisk
    bx = 330
    c.drawLine(bx + 20, top - 50, bx + 62, top - 118, stroke(OL, 8)); c.drawLine(bx + 20, top - 50, bx + 62, top - 118, stroke("#c9ced6", 4))
    whisk = oval(bx + 70, top - 132, 12, 22)
    m = skia.Matrix(); m.setRotate(32, bx + 70, top - 132); whisk.transform(m)
    c.drawPath(whisk, stroke("#9aa3ae", 3))
    draw(c, blob([(bx - 62, top - 54), (bx + 62, top - 54), (bx + 44, top - 10), (bx, top - 4), (bx - 44, top - 10)]), fc="#7fb2e5", oc=OL, ow=4)
    draw(c, oval(bx, top - 54, 62, 10), fc="#f7e4c0", oc=OL, ow=3)
    c.drawPath(blob([(bx - 50, top - 40), (bx - 30, top - 18), (bx - 10, top - 14)], close=False), stroke("#ffffff", 4, 0.6))
    # dog bowl on floor
    dx, dy = 520, 742
    c.drawOval(skia.Rect.MakeXYWH(dx - 70, dy - 6, 140, 26), fill("#000", 0.18, blur=6))
    draw(c, blob([(dx - 62, dy - 30), (dx + 62, dy - 30), (dx + 54, dy + 6), (dx, dy + 12), (dx - 54, dy + 6)]), fc="#e2574c", oc=OL, ow=4)
    draw(c, oval(dx, dy - 30, 62, 11), fc="#b8423a", oc=OL, ow=3)
    draw_text(c, "MILO", dx, dy - 2, font("title", 21), fc="#fff3df")
    # bone sticking out
    draw(c, rrect(dx + 2, dy - 48, 52, 12, 6), fc="#fff8ec", oc=OL, ow=3)
    for ex, ey in ((dx + 4, dy - 48), (dx + 4, dy - 36), (dx + 54, dy - 48), (dx + 54, dy - 36)):
        draw(c, circle(ex, ey, 8), fc="#fff8ec", oc=OL, ow=3)
    c.drawRect(skia.Rect.MakeXYWH(dx + 4, dy - 46, 50, 8), fill("#fff8ec"))

# ----------------------------------------------------------------- right side: doorway, shelf, frame
def doorway_interior(c):
    x0, ytop, x1, yb = DOOR
    path = door_path(0)
    c.save(); c.clipPath(path, doAntiAlias=True)
    c.drawRect(skia.Rect.MakeLTRB(x0, ytop - 130, x1, yb), fill("#000", 1, shader=lin_grad(0, ytop - 120, 0, yb, ["#2c2238", "#3b2d46", "#4a3a50"])))
    # hallway floor + a faint far door
    c.drawPath(poly([(x0, yb), (x1, yb), (x1 - 40, yb - 70), (x0 + 40, yb - 70)]), fill("#5b4655"))
    draw(c, rrect((x0 + x1) / 2 - 38, yb - 250, 76, 182, 6), fc="#463548", oc="#2a2030", ow=3)
    c.restore()

def door_path(inset):
    x0, ytop, x1, yb = DOOR
    x0 += inset; x1 -= inset
    p = skia.Path()
    r = (x1 - x0) / 2
    p.moveTo(x0, yb); p.lineTo(x0, ytop + r)
    p.arcTo(skia.Rect.MakeLTRB(x0, ytop + inset, x1, ytop + 2 * r), 180, 180, False)
    p.lineTo(x1, yb); p.close()
    return p

def doorway_frame(c):
    x0, ytop, x1, yb = DOOR
    outer = skia.Path(); r = (x1 - x0) / 2 + 24
    outer.moveTo(x0 - 24, yb); outer.lineTo(x0 - 24, ytop + r - 24)
    outer.arcTo(skia.Rect.MakeLTRB(x0 - 24, ytop - 24, x1 + 24, ytop - 24 + 2 * r), 180, 180, False)
    outer.lineTo(x1 + 24, yb); outer.lineTo(x1, yb); outer.lineTo(x1, ytop + r - 24)
    outer.arcTo(skia.Rect.MakeLTRB(x0, ytop, x1, ytop + 2 * (r - 24)), 0, -180, False)
    outer.lineTo(x0, yb); outer.close()
    draw(c, outer, fc="#fff3df", oc=OL, ow=4)
    c.drawPath(door_path(-10), stroke("#e2cba8", 3))

def frame_picture(c):
    x, y, w, h = 1305, 105, 170, 200
    c.drawRect(skia.Rect.MakeXYWH(x + 6, y + 8, w, h), fill("#000", 0.12, blur=6))
    draw(c, rrect(x, y, w, h, 8), fc="#c98b5a", oc=OL, ow=4)
    draw(c, rect(x + 16, y + 16, w - 32, h - 32), fc="#fdf3e1", oc="#a8744a", ow=3)
    # a very proud portrait of a cookie
    cookie(c, x + w / 2, y + h / 2 + 4, 46, seed=11, outline=3.5)
    c.drawLine(x + w / 2 - 20, y - 2, x + w / 2, y - 26, stroke(OL, 3)); c.drawLine(x + w / 2 + 20, y - 2, x + w / 2, y - 26, stroke(OL, 3))
    draw(c, circle(x + w / 2, y - 26, 5), fc="#f2c26b", oc=OL, ow=3)

def shelf_board(c):
    draw(c, rrect(1290, 372, 220, 16, 5), fc="#c98b5a", oc=OL, ow=4)
    for bx in (1320, 1480):
        draw(c, poly([(bx - 6, 388), (bx + 6, 388), (bx + 6, 410), (bx - 6, 396)]), fc="#b07a4f", oc=OL, ow=3)

def shelf_items(c, t, shake=0.0):
    items = [(1330, "#f4a3b4", 52, "SUGAR"), (1395, "#a8d8ea", 64, "CHIPS"), (1462, "#ffe08a", 46, "")]
    for i, (x, col, h, label) in enumerate(items):
        j = shake * math.sin(t * 61 + i * 2.1) * 3.5
        hop = max(0, shake * math.sin(t * 47 + i * 1.7)) * 6
        c.save(); c.translate(x + j, 372 - hop); c.rotate(shake * math.sin(t * 53 + i) * 5)
        draw(c, rrect(-24, -h, 48, h, 8), fc="#ffffff", oc=OL, ow=3.5, a=1)
        c.drawRect(skia.Rect.MakeXYWH(-20, -h + 16, 40, h - 20), fill(col, 0.85))
        draw(c, rrect(-27, -h - 10, 54, 12, 5), fc="#c98b5a", oc=OL, ow=3)
        if label: draw_text(c, label, 0, -h / 2 + 10, font("title", 12), fc="#6a4a3a")
        c.restore()

# ----------------------------------------------------------------- table
def rug(c):
    c.drawOval(skia.Rect.MakeLTRB(TABLE_X - 380, 752, TABLE_X + 380, 860), fill("#7fa6d9"))
    c.drawOval(skia.Rect.MakeLTRB(TABLE_X - 380, 752, TABLE_X + 380, 860), stroke("#4f6f9c", 4))
    c.drawOval(skia.Rect.MakeLTRB(TABLE_X - 335, 764, TABLE_X + 335, 848), stroke("#f2e6c9", 6))
    c.drawOval(skia.Rect.MakeLTRB(TABLE_X - 290, 775, TABLE_X + 290, 837), stroke("#f2c26b", 4))

def table(c):
    x, y = TABLE_X, TABLE_Y
    rx, ry = 262, 46
    c.drawOval(skia.Rect.MakeLTRB(x - 300, 780, x + 300, 830), fill("#3a2214", 0.25, blur=14))
    # legs
    for lx, top, bot, w in ((x - 205, 640, 760, 22), (x + 205, 640, 760, 22), (x - 235, 640, 806, 28), (x + 235, 640, 806, 28)):
        draw(c, rrect(lx - w / 2, top, w, bot - top, 8), fc="#b77b4b" if bot > 780 else "#9c663c", oc=OL, ow=4)
        draw(c, rrect(lx - w / 2 - 3, bot - 14, w + 6, 14, 5), fc="#8a5530", oc=OL, ow=3)
    # cloth drape
    drape = skia.Path()
    drape.moveTo(x - rx - 6, y); drape.lineTo(x - rx - 16, y + 108)
    n = 9; seg = (2 * rx + 32) / n
    for i in range(n):
        xa = x - rx - 16 + i * seg
        drape.quadTo(xa + seg / 2, y + 128 + (8 if i % 2 else 0), xa + seg, y + 108)
    drape.lineTo(x + rx + 6, y); drape.close()
    c.save(); c.clipPath(drape, doAntiAlias=True)
    c.drawPath(drape, fill("#fffaf3"))
    for gx in range(x - rx - 30, x + rx + 30, 30):
        c.drawRect(skia.Rect.MakeLTRB(gx, y - 10, gx + 15, y + 140), fill("#e0525a", 0.42))
    for gy in range(y + 12, y + 140, 30):
        c.drawRect(skia.Rect.MakeLTRB(x - rx - 30, gy, x + rx + 30, gy + 15), fill("#e0525a", 0.42))
    # fold shading
    for i in range(n):
        xa = x - rx - 16 + i * seg
        c.drawRect(skia.Rect.MakeXYWH(xa + seg * 0.62, y, seg * 0.3, 140), fill("#7a2020", 0.08))
    c.restore()
    c.drawPath(drape, stroke("#9c3a3a", 4))
    # top surface
    top = oval(x, y, rx, ry)
    c.save(); c.clipPath(top, doAntiAlias=True)
    c.drawPath(top, fill("#fffaf3"))
    for gx in range(x - rx, x + rx, 30):
        c.drawRect(skia.Rect.MakeLTRB(gx, y - ry, gx + 15, y + ry), fill("#e0525a", 0.38))
    for gy in range(int(y - ry), int(y + ry), 12):
        c.drawRect(skia.Rect.MakeLTRB(x - rx, gy, x + rx, gy + 6), fill("#e0525a", 0.38))
    c.restore()
    c.drawPath(top, stroke("#9c3a3a", 4))

# ----------------------------------------------------------------- cookies
COOKIE_LAYOUT = []
for row, (n, yy) in enumerate([(5, 0), (4, -40), (2, -80), (1, -118)]):
    for i in range(n):
        ox = (i - (n - 1) / 2) * 44 + (6 if row == 2 else 0) * (1 if i else -1) * 0
        COOKIE_LAYOUT.append((ox, yy - 22))

def cookie(c, x, y, r, seed=0, rot=0.0, outline=4.0, glow=0.0, bitten=False):
    rnd = random.Random(seed)
    c.save(); c.translate(x, y); c.rotate(math.degrees(rot))
    pts = []
    for i in range(14):
        a = i / 14 * math.tau
        rr = r * (1 + rnd.uniform(-0.05, 0.05))
        pts.append((math.cos(a) * rr, math.sin(a) * rr * 0.96))
    body = blob(pts)
    if glow > 0:
        c.drawCircle(0, 0, r * 1.6, skia.Paint(AntiAlias=True, Shader=rad_grad(0, 0, r * 1.6, [C("#ffe9a8", 0.6 * glow), C("#ffe9a8", 0)])))
    c.drawPath(body, fill("#000", 1, shader=rad_grad(-r * 0.25, -r * 0.3, r * 1.4, ["#f0bf73", "#dc9a4e", "#b8732f"], [0, 0.6, 1])))
    for k in range(7):
        a = rnd.uniform(0, math.tau); d = rnd.uniform(0, r * 0.68)
        cx, cy = math.cos(a) * d, math.sin(a) * d
        cr = r * rnd.uniform(0.11, 0.17)
        chip = blob([(cx + math.cos(b) * cr * rnd.uniform(0.8, 1.2), cy + math.sin(b) * cr * rnd.uniform(0.8, 1.2)) for b in [j * math.tau / 5 for j in range(5)]])
        c.drawPath(chip, fill("#4a2716"))
        c.drawCircle(cx - cr * 0.3, cy - cr * 0.35, cr * 0.28, fill("#8a5a3c", 0.8))
    for k in range(6):
        a = rnd.uniform(0, math.tau); d = rnd.uniform(0, r * 0.8)
        c.drawCircle(math.cos(a) * d, math.sin(a) * d, r * 0.04, fill("#a3632a", 0.7))
    c.drawPath(body, stroke("#7a4520", outline))
    c.drawPath(curve([(-r * 0.55, -r * 0.5), (-r * 0.2, -r * 0.75), (r * 0.15, -r * 0.78)]), stroke("#fbe0a8", r * 0.08, 0.8))
    c.restore()

_sprites = {}
SPR_SS = 4.0
LIN = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kNone)

def cookie_sprite(seed, r, rot):
    key = (seed, r, rot)
    if key not in _sprites:
        size = int((r * 2 + 12) * SPR_SS)
        surf = skia.Surface(size, size); sc = surf.getCanvas(); sc.clear(skia.ColorTRANSPARENT)
        sc.scale(SPR_SS, SPR_SS); sc.translate(r + 6, r + 6)
        cookie(sc, 0, 0, r, seed=seed, rot=rot)
        _sprites[key] = surf.makeImageSnapshot()
    return _sprites[key]

def plate_and_cookies(c, t, count=12, jiggle=0.0, glow=0.0, sparkle_amt=0.0):
    x, y = TABLE_X, PLATE_Y
    jx = jiggle * math.sin(t * 57) * 4; jy = -abs(jiggle * math.sin(t * 43)) * 5
    c.save(); c.translate(jx, jy)
    if glow > 0:
        c.drawCircle(x, y - 70, 240, skia.Paint(AntiAlias=True, Shader=rad_grad(x, y - 70, 240, [C("#fff1b8", 0.65 * glow), C("#fff1b8", 0)])))
    draw(c, oval(x, y, 132, 30), fc="#ffffff", oc="#5c6b80", ow=4)
    c.drawPath(oval(x, y, 112, 22), stroke("#7fb2e5", 4))
    r = 27
    for i, (ox, oy) in enumerate(COOKIE_LAYOUT[:count]):
        wob = jiggle * math.sin(t * 50 + i * 1.9) * 3
        cx, cy = x + ox + wob, y + oy - abs(wob)
        img = cookie_sprite(i + 1, r, round((i * 0.7) % 1 - 0.5, 3))
        hs = r + 6
        c.drawImageRect(img, skia.Rect(cx - hs, cy - hs, cx + hs, cy + hs), LIN)
    c.restore()
    # sparkles
    if sparkle_amt > 0:
        for i in range(7):
            ph = t * 1.6 + i * 0.37
            k = ph % 1.0
            sx = x + math.sin(i * 12.9898) * 120; sy = y - 40 - (i * 37 % 120)
            sparkle(c, sx, sy, 16 * math.sin(k * math.pi) * sparkle_amt, a=sparkle_amt * math.sin(k * math.pi), rot=t * 0.5 + i)

def steam(c, t, amt=1.0, x=TABLE_X, y=PLATE_Y - 150):
    if amt <= 0: return
    for i in range(3):
        ph = (t * 0.42 + i / 3) % 1.0
        a = math.sin(ph * math.pi) * 0.55 * amt
        bx = x + (i - 1) * 38
        pts = []
        for k in range(7):
            yy = y - ph * 40 - k * 20
            pts.append((bx + math.sin(k * 0.9 + t * 2.4 + i) * 12, yy))
        c.drawPath(curve(pts), stroke("#ffffff", 14, a * 0.35))
        c.drawPath(curve(pts), stroke("#ffffff", 7, a * 0.6))

# ----------------------------------------------------------------- lamp & clock
def lamp(c, t, swing=0.0):
    x0 = TABLE_X
    ang = swing
    c.save(); c.translate(x0, 0); c.rotate(math.degrees(ang))
    c.drawLine(0, 0, 0, 120, stroke(OL, 4))
    shade = poly([(-26, 118), (26, 118), (78, 184), (-78, 184)])
    draw(c, shade, fc="#e2574c", oc=OL, ow=4)
    c.drawPath(oval(0, 184, 78, 10), fill("#fff3c4"))
    c.drawPath(oval(0, 184, 78, 10), stroke(OL, 3))
    draw(c, rrect(-12, 108, 24, 14, 4), fc="#f2c26b", oc=OL, ow=3)
    c.restore()

def lamp_glow(c, swing=0.0):
    x = TABLE_X + math.sin(swing) * 184
    p = poly([(x - 76, 186), (x + 76, 186), (x + 300, PLATE_Y + 40), (x - 300, PLATE_Y + 40)])
    c.drawPath(p, fill("#fff3c4", 1, shader=lin_grad(0, 186, 0, PLATE_Y + 40, [C("#fff3c4", 0.32), C("#fff3c4", 0.0)])))

CLOCK = (770, 230, 62)

def clock_face(c):
    x, y, r = CLOCK
    c.drawCircle(x + 5, y + 7, r + 10, fill("#000", 0.15, blur=6))
    draw(c, circle(x, y, r + 10), fc="#5fa8a0", oc=OL, ow=4)
    draw(c, circle(x, y, r), fc="#fffaf0", oc="#3f7a73", ow=3)
    for i in range(12):
        a = i / 12 * math.tau
        rr = 5 if i % 3 == 0 else 3
        c.drawCircle(x + math.sin(a) * (r - 13), y - math.cos(a) * (r - 13), rr, fill(OL))
    draw(c, circle(x, y - r - 16, 9), fc="#f2c26b", oc=OL, ow=3)

def clock_hands(c, t):
    x, y, r = CLOCK
    sec = math.floor(t / 0.62)
    hm = 2.0 * math.tau / 12 + t * 0.002
    mm = 0.62 * math.tau + t * 0.01
    c.drawLine(x, y, x + math.sin(hm) * 28, y - math.cos(hm) * 28, stroke(OL, 7))
    c.drawLine(x, y, x + math.sin(mm) * 44, y - math.cos(mm) * 44, stroke(OL, 5))
    sa = sec / 60 * math.tau
    c.drawLine(x, y, x + math.sin(sa) * 50, y - math.cos(sa) * 50, stroke("#e2574c", 2.5))
    c.drawCircle(x, y, 6, fill("#e2574c"))

def clock(c, t, frozen_at=None):
    x, y, r = 770, 230, 62
    c.drawCircle(x + 5, y + 7, r + 10, fill("#000", 0.15, blur=6))
    draw(c, circle(x, y, r + 10), fc="#5fa8a0", oc=OL, ow=4)
    draw(c, circle(x, y, r), fc="#fffaf0", oc="#3f7a73", ow=3)
    for i in range(12):
        a = i / 12 * math.tau
        rr = 5 if i % 3 == 0 else 3
        c.drawCircle(x + math.sin(a) * (r - 13), y - math.cos(a) * (r - 13), rr, fill(OL))
    tt = t if frozen_at is None else frozen_at
    sec = math.floor(tt)  # ticking second hand
    hm = 2.0 * math.tau / 12 + tt * 0.002
    mm = 0.62 * math.tau + tt * 0.01
    c.drawLine(x, y, x + math.sin(hm) * 28, y - math.cos(hm) * 28, stroke(OL, 7))
    c.drawLine(x, y, x + math.sin(mm) * 44, y - math.cos(mm) * 44, stroke(OL, 5))
    sa = sec / 60 * math.tau * 5
    c.drawLine(x, y, x + math.sin(sa) * 50, y - math.cos(sa) * 50, stroke("#e2574c", 2.5))
    c.drawCircle(x, y, 6, fill("#e2574c"))
    # little bell on top
    draw(c, circle(x, y - r - 16, 9), fc="#f2c26b", oc=OL, ow=3)

# ----------------------------------------------------------------- the tiny plant
def plant(c, t, rustle=0.0, x=PLANT_X, y=PLANT_Y, scale=1.0):
    c.save(); c.translate(x, y); c.scale(scale, scale)
    c.drawOval(skia.Rect.MakeLTRB(-46, -8, 46, 12), fill("#3a2214", 0.25, blur=5))
    leaves = [(-0.55, 62, "#5daf58"), (0.5, 66, "#5daf58"), (-0.15, 84, "#6cc067"), (0.2, 76, "#4f9a4a")]
    for i, (a, ln, col) in enumerate(leaves):
        aa = a + rustle * math.sin(t * 31 + i * 2) * 0.25 + math.sin(t * 1.5 + i) * 0.03
        c.save(); c.translate(0, -50); c.rotate(math.degrees(aa))
        lf = blob([(0, 0), (-ln * 0.28, -ln * 0.5), (0, -ln), (ln * 0.28, -ln * 0.5)])
        draw(c, lf, fc=col, oc="#2f6b33", ow=3.5)
        c.drawLine(0, -4, 0, -ln * 0.85, stroke("#2f6b33", 2.5, 0.7))
        c.restore()
    pot = poly([(-34, -54), (34, -54), (26, 0), (-26, 0)])
    draw(c, pot, fc="#d9774a", oc=OL, ow=4)
    draw(c, rrect(-40, -64, 80, 16, 5), fc="#e8895a", oc=OL, ow=4)
    c.drawPath(curve([(-18, -40), (-16, -20), (-12, -8)]), stroke("#f3b08a", 4, 0.8))
    c.restore()

def apron_hook(c):
    x = 1985
    draw(c, rrect(x - 60, 150, 120, 16, 6), fc="#c98b5a", oc=OL, ow=4)
    for dx in (-30, 30):
        c.drawPath(curve([(x + dx, 166), (x + dx, 186), (x + dx + 10, 192)]), stroke(OL, 5))
    ap = blob([(x - 40, 180), (x + 40, 180), (x + 46, 250), (x + 70, 260), (x + 66, 420), (x - 66, 420), (x - 70, 260), (x - 46, 250)], tension=0.5)
    draw(c, ap, fc="#ff9fb0", oc="#9c3a5a", ow=4)
    draw(c, rrect(x - 40, 300, 80, 56, 10), fc="#ffd1da", oc="#9c3a5a", ow=3)
    for k in range(5):
        c.drawCircle(x - 50 + k * 25, 405, 5, fill("#ffffff", 0.9))
    cookie(c, x, 328, 18, seed=7, outline=2.5)

def sunbeam(c):
    p = poly([(150, 125), (420, 125), (1050, 980), (560, 1000)])
    c.drawPath(p, skia.Paint(AntiAlias=True, Shader=lin_grad(300, 150, 800, 950, [C("#fff6d0", 0.30), C("#fff6d0", 0.12), C("#fff6d0", 0.0)], [0, 0.6, 1])))

def build_static_picture(plate_shadow=True):
    rec = skia.PictureRecorder()
    c = rec.beginRecording(skia.Rect(-400, -200, W + 400, H + 200))
    wall(c)
    floor_tiles(c)
    window_back(c)
    sky(c, 0.0)
    window_front(c)
    frame_picture(c)
    shelf_board(c)
    clock_face(c)
    doorway_interior(c)
    doorway_frame(c)
    apron_hook(c)
    counter(c)
    rug(c)
    table(c)
    if plate_shadow:
        c.drawOval(skia.Rect.MakeLTRB(TABLE_X - 135, PLATE_Y - 26, TABLE_X + 135, PLATE_Y + 34), fill("#7a2020", 0.18, blur=8))
    lamp_glow(c)
    sunbeam(c)
    return rec.finishRecordingAsPicture()

# ----------------------------------------------------------------- part 2 props
CHAIR_SEAT = 172          # cushion-top height above the floor (local units)

def persp(y):
    """Depth scale of something standing on the floor at screen-y (1.0 at the front row of characters)."""
    return (y - 300.0) / (935.0 - 300.0)

def wheel_obj(c, x, y, sc, rot):
    c.save(); c.translate(x, y); c.scale(sc, sc); c.rotate(math.degrees(rot))
    draw(c, circle(0, 0, 11), fc="#3b3b48", oc="#1c1c24", ow=3)
    c.drawCircle(0, 0, 4, fill("#c9ced6"))
    c.drawLine(0, 0, 9, 0, stroke("#c9ced6", 2.5))
    c.restore()

def chair(c, x, y, sc, tilt=0.0, wheel=0.0, collapse=0.0, lost_wheel=False):
    """Grandma's little wooden chair on caster wheels. Origin = floor contact, seat front faces +x."""
    u = collapse
    a = smooth(u / 0.45)
    b = smooth((u - 0.2) / 0.55)
    bounce = math.sin(clamp((u - 0.3) / 0.25) * math.pi) * 18 * (1 - a * 0.5) if 0.3 < u < 0.55 else 0
    c.save(); c.translate(x, y); c.scale(sc, sc); c.rotate(tilt)
    c.drawOval(skia.Rect.MakeLTRB(-110, -14, 110, 14), skia.Paint(AntiAlias=True, Shader=rad_grad(0, 0, 110, [C("#3a2214", 0.28), C("#3a2214", 0)])))
    seat_y = lerp(-158, -46, a) - bounce
    wood, wood_d, ol = "#c98b5a", "#9c663c", OL
    def leg(xt, xb, yb, side, far, idx):
        ang = side * 62 * a
        c.save(); c.translate(xt, seat_y + 8); c.rotate(ang)
        L = (yb - (seat_y + 8)) if a < 0.01 else (yb + 158 - 8) * (1 - 0.15 * a)
        L = yb - (-150)
        draw(c, rrect(-8, 0, 16, L, 6), fc=wood_d if far else wood, oc=ol, ow=3.5)
        if not (lost_wheel and idx == 3):
            wheel_obj(c, (xb - xt) * 0, L + 6, 1.0, wheel + idx)
        c.restore()
    # far legs
    leg(-28, -28, -14, -1, True, 0); leg(66, 66, -14, 1, True, 1)
    # backrest (falls back when the chair collapses)
    c.save(); c.translate(-64, seat_y); c.rotate(-82 * b)
    for (px, py0, far) in ((14, -4, True), (0, 0, False)):
        draw(c, rrect(px - 8, -178 + py0, 16, 180, 6), fc=wood_d if far else wood, oc=ol, ow=3.5)
    back = rrect(-14, -186, 40, 82, 14)
    draw(c, back, fc=wood, oc=ol, ow=4)
    heart = blob([(6, -132), (-4, -150), (2, -160), (6, -154), (10, -160), (16, -150)], tension=0.8)
    c.drawPath(heart, fill("#e2574c")); c.drawPath(heart, stroke(ol, 2.5))
    draw(c, rrect(-12, -118, 36, 10, 5), fc=wood_d, oc=ol, ow=3)
    c.restore()
    # near legs
    leg(-50, -50, 0, -1, False, 2); leg(50, 50, 0, 1, False, 3)
    # seat + gingham cushion
    seat = rrect(-80, seat_y - 6, 160, 18, 8)
    draw(c, seat, fc=wood, oc=ol, ow=4)
    cush = oval(0, seat_y - 9, 70, 12)
    c.save(); c.clipPath(cush, doAntiAlias=True)
    c.drawPaint(fill("#fff9f0"))
    for gx in range(-80, 80, 16): c.drawRect(skia.Rect.MakeXYWH(gx, seat_y - 30, 8, 40), fill("#e0525a", 0.45))
    for gy in range(int(seat_y - 30), int(seat_y + 10), 8): c.drawRect(skia.Rect.MakeXYWH(-80, gy, 160, 4), fill("#e0525a", 0.45))
    c.restore()
    c.drawPath(cush, stroke("#9c3a3a", 3))
    c.restore()

def plate_free(c, x, y, rot=0.0, sc=1.0):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(sc, sc)
    draw(c, oval(0, 0, 132, 30), fc="#ffffff", oc="#5c6b80", ow=4)
    c.drawPath(oval(0, 0, 112, 22), stroke("#7fb2e5", 4))
    c.restore()

def cookie_at(c, x, y, rot, seed, r=27, sc=1.0):
    img = cookie_sprite(seed, r, 0.0)
    hs = (r + 6) * sc
    c.save(); c.translate(x, y); c.rotate(math.degrees(rot))
    c.drawImageRect(img, skia.Rect(-hs, -hs, hs, hs), LIN)
    c.restore()

def glasses_obj(c, x, y, sc, rot):
    c.save(); c.translate(x, y); c.scale(sc, sc); c.rotate(math.degrees(rot))
    for side in (-1, 1):
        lens = rrect(side * 34 - 30, -20, 60, 40, 15)
        c.drawPath(lens, fill("#1c2130"))
        c.drawPath(poly([(side * 34 - 30, 6), (side * 34 - 4, -24), (side * 34 + 8, -24), (side * 34 - 18, 10)]), fill("#8fa6d6", 0.45))
        c.drawPath(lens, stroke("#0d0f16", 5))
    c.drawLine(-6, -10, 6, -10, stroke("#0d0f16", 5))
    c.restore()

# ----------------------------------------------------------------- picture caching
def build_static():
    rec = skia.PictureRecorder()
    c = rec.beginRecording(skia.Rect(-200, -200, W + 200, H + 200))
    c.drawRect(skia.Rect.MakeLTRB(-400, -400, W + 400, H + 400), fill("#fbe8c4"))
    wall(c)
    floor_tiles(c)
    window_back(c)
    frame_picture(c)
    shelf_board(c)
    doorway_interior(c)
    doorway_frame(c)
    counter(c)
    rug(c)
    table(c)
    back = rec.finishRecordingAsPicture()
    rec2 = skia.PictureRecorder()
    c2 = rec2.beginRecording(skia.Rect(-200, -200, W + 200, H + 200))
    window_front(c2)
    front = rec2.finishRecordingAsPicture()
    return back, front

_static = None

def static_pics():
    global _static
    if _static is None: _static = build_static()
    return _static
