"""Small skia drawing toolkit used by the background and character code."""
import math, os
import skia
from common import ASSETS

def C(h, a=1.0):
    h = h.lstrip("#")
    if len(h) == 3: h = "".join(ch * 2 for ch in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return skia.Color(r, g, b, int(255 * max(0, min(1, a))))

def mix(h1, h2, t, a=1.0):
    h1 = h1.lstrip("#"); h2 = h2.lstrip("#")
    if len(h1) == 3: h1 = "".join(ch * 2 for ch in h1)
    if len(h2) == 3: h2 = "".join(ch * 2 for ch in h2)
    c = [int(int(h1[i:i + 2], 16) * (1 - t) + int(h2[i:i + 2], 16) * t) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(c)

def fill(color, a=1.0, shader=None, blur=0):
    p = skia.Paint(AntiAlias=True, Color=C(color, a) if isinstance(color, str) else color)
    if shader is not None: p.setShader(shader)
    if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p

def stroke(color, w, a=1.0, cap="round", blur=0):
    p = skia.Paint(AntiAlias=True, Color=C(color, a) if isinstance(color, str) else color,
                   Style=skia.Paint.kStroke_Style, StrokeWidth=w)
    p.setStrokeCap(skia.Paint.kRound_Cap if cap == "round" else skia.Paint.kButt_Cap)
    p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p

def draw(c, path, fc=None, oc=None, ow=5, a=1.0):
    if fc is not None:
        c.drawPath(path, fill(fc, a) if isinstance(fc, str) else fc)
    if oc is not None and ow > 0:
        c.drawPath(path, stroke(oc, ow, a))

def oval(cx, cy, rx, ry):
    p = skia.Path(); p.addOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry)); return p

def circle(cx, cy, r):
    p = skia.Path(); p.addCircle(cx, cy, r); return p

def rrect(x, y, w, h, r):
    p = skia.Path(); p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r)); return p

def rect(x, y, w, h):
    p = skia.Path(); p.addRect(skia.Rect.MakeXYWH(x, y, w, h)); return p

def poly(pts, close=True):
    p = skia.Path(); p.moveTo(*pts[0])
    for q in pts[1:]: p.lineTo(*q)
    if close: p.close()
    return p

def blob(pts, close=True, tension=1.0):
    """Smooth path through points (Catmull-Rom -> cubic Bezier)."""
    n = len(pts); p = skia.Path(); p.moveTo(*pts[0])
    rng = range(n) if close else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if (close or i > 0) else pts[i]
        p1 = pts[i]; p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (close or i + 2 < n) else pts[(i + 1) % n]
        k = tension / 6.0
        c1 = (p1[0] + (p2[0] - p0[0]) * k, p1[1] + (p2[1] - p0[1]) * k)
        c2 = (p2[0] - (p3[0] - p1[0]) * k, p2[1] - (p3[1] - p1[1]) * k)
        p.cubicTo(c1[0], c1[1], c2[0], c2[1], p2[0], p2[1])
    if close: p.close()
    return p

def curve(pts):
    return blob(pts, close=False)

def lin_grad(x0, y0, x1, y1, cols, pos=None):
    return skia.GradientShader.MakeLinear([skia.Point(x0, y0), skia.Point(x1, y1)],
                                          [C(c) if isinstance(c, str) else c for c in cols], pos)

def rad_grad(cx, cy, r, cols, pos=None):
    return skia.GradientShader.MakeRadial(skia.Point(cx, cy), r,
                                          [C(c) if isinstance(c, str) else c for c in cols], pos)

def limb(c, pts, w, fc, oc, ow=5):
    """Noodle limb: thick round-capped stroke with an outline."""
    path = curve(pts) if len(pts) > 2 else poly(pts, close=False)
    c.drawPath(path, stroke(oc, w + ow * 2))
    c.drawPath(path, stroke(fc, w))

# ----------------------------------------------------------------- fonts
_tf = {}
FONT_FILES = {
    "title": os.path.join(ASSETS, "fonts", "LuckiestGuy-Regular.ttf"),
    "round": os.path.join(ASSETS, "fonts", "Fredoka.ttf"),
    "black": "C:/Windows/Fonts/seguibl.ttf",
}

def font(name, size):
    if name not in _tf:
        path = FONT_FILES[name]
        tf = skia.Typeface.MakeFromFile(path) if os.path.exists(path) else None
        if tf is None: tf = skia.Typeface("Arial", skia.FontStyle.Bold())
        _tf[name] = tf
    f = skia.Font(_tf[name], size)
    f.setEdging(skia.Font.Edging.kAntiAlias)
    f.setSubpixel(True)
    return f

def text_width(s, f):
    return f.measureText(s)

def draw_text(c, s, x, y, f, fc="#ffffff", oc=None, ow=0, align="center", a=1.0, shadow=None):
    w = f.measureText(s)
    if align == "center": x -= w / 2
    elif align == "right": x -= w
    if shadow:
        dx, dy, col, sa = shadow
        c.drawString(s, x + dx, y + dy, f, fill(col, sa * a))
        if oc and ow: c.drawString(s, x + dx, y + dy, f, stroke(col, ow, sa * a))
    if oc and ow:
        c.drawString(s, x, y, f, stroke(oc, ow, a))
    c.drawString(s, x, y, f, fill(fc, a))
    return w

def star(cx, cy, r_out, r_in, n=4, rot=0.0):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / n - math.pi / 2
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return poly(pts)

def sparkle(c, cx, cy, r, a=1.0, rot=0.0, col="#ffffff"):
    """Four-point twinkle with a soft glow."""
    if a <= 0.01 or r <= 0.3: return
    c.drawCircle(cx, cy, r * 1.1, skia.Paint(AntiAlias=True, Shader=rad_grad(cx, cy, r * 1.1, [C(col, 0.45 * a), C(col, 0)])))
    p = skia.Path()
    k = 0.18
    p.moveTo(cx, cy - r)
    p.quadTo(cx + r * k, cy - r * k, cx + r, cy)
    p.quadTo(cx + r * k, cy + r * k, cx, cy + r)
    p.quadTo(cx - r * k, cy + r * k, cx - r, cy)
    p.quadTo(cx - r * k, cy - r * k, cx, cy - r)
    p.close()
    m = skia.Matrix(); m.setRotate(math.degrees(rot), cx, cy); p.transform(m)
    c.drawPath(p, fill(col, a))
