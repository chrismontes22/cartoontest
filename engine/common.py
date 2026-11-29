"""Shared constants, easing, animation tracks, voice timing and lip-sync for Part 1."""
import json, math, os, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = None          # set by each part (partcfg.py) before voices are loaded
ASSETS = os.path.join(HERE, "assets")
VOICE_FX = {}         # per-line post processing, e.g. {"p07": dict(stretch=2.4, speed=0.7)}
W, H, FPS = 1920, 1080, 60
SR = 48000

# ----------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x

def lerp(a, b, t):
    return a + (b - a) * t

def smooth(t):
    t = clamp(t); return t * t * (3 - 2 * t)

def ease_in_out(t):
    t = clamp(t); return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2

def ease_out(t):
    t = clamp(t); return 1 - (1 - t) ** 3

def ease_in(t):
    t = clamp(t); return t * t * t

def ease_out_back(t, s=1.70158):
    t = clamp(t); c3 = s + 1; return 1 + c3 * (t - 1) ** 3 + s * (t - 1) ** 2

def ease_out_elastic(t):
    t = clamp(t)
    if t in (0, 1): return t
    return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1

def linear(t):
    return clamp(t)

def step(t):
    return 1.0 if t >= 1 else 0.0

EASES = dict(io=ease_in_out, o=ease_out, i=ease_in, back=ease_out_back, el=ease_out_elastic,
             lin=linear, s=smooth, step=step)

def window(t, a, b, fade=0.15, fade_out=None):
    """1 inside [a,b] with smooth ramps (fade in after a, fade out before b)."""
    if t <= a or t >= b:
        return 0.0
    fo = fade if fade_out is None else fade_out
    return smooth((t - a) / fade) * smooth((b - t) / fo)


class Anim:
    """GSAP-like property timeline: to(prop, t0, dur, value, ease). Segments of a prop must not overlap."""
    def __init__(self, **defaults):
        self.defaults = dict(defaults)
        self.segs = {}

    def to(self, t0, dur, ease="io", **props):
        for k, v in props.items():
            self.segs.setdefault(k, []).append((t0, t0 + max(dur, 1e-6), v, EASES[ease] if isinstance(ease, str) else ease))
        return self

    def set(self, t0, **props):
        return self.to(t0, 1e-6, "lin", **props)

    def get(self, prop, t):
        v = self.defaults.get(prop, 0.0)
        for (a, b, target, e) in sorted(self.segs.get(prop, []), key=lambda s: s[0]):
            if t >= b:
                v = target
            elif t > a:
                if isinstance(target, (int, float)) and isinstance(v, (int, float)):
                    v = v + (target - v) * e((t - a) / (b - a))
                else:
                    v = target if e((t - a) / (b - a)) >= 0.5 else v
                break
            else:
                break
        return v

    def state(self, t):
        keys = set(self.defaults) | set(self.segs)
        return {k: self.get(k, t) for k in keys}


# ----------------------------------------------------------------- voices
LINE_TIMES = {}   # filled by timeline.py: key -> start time (s)

def load_wav(path):
    w = wave.open(path)
    n = w.getnframes(); sr = w.getframerate(); ch = w.getnchannels()
    a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1: a = a.reshape(-1, ch).mean(axis=1)
    assert sr == SR, sr
    return a

_voice_cache = {}

def voice(key):
    """Trimmed voice clip (float32 mono) plus its word timings shifted to the trim."""
    if key in _voice_cache: return _voice_cache[key]
    vdir = os.path.join(BUILD, "voices")
    meta = json.load(open(os.path.join(vdir, "meta.json")))[key]
    a = load_wav(os.path.join(vdir, key + ".wav"))
    fx = VOICE_FX.get(key, {})
    tscale = 1.0
    if fx: a, tscale = process_voice(a, fx)
    env = np.abs(a)
    idx = np.where(env > 0.015)[0]
    s = max(0, idx[0] - int(0.03 * SR)); e = min(len(a), idx[-1] + int(0.12 * SR))
    clip = a[s:e].copy()
    fade = int(0.01 * SR)
    clip[:fade] *= np.linspace(0, 1, fade); clip[-fade * 4:] *= np.linspace(1, 0, fade * 4)
    off = s / SR
    words = [dict(w=x["w"], t=(x["t"] + 0.09) * tscale - off, d=x["d"] * tscale) for x in meta["words"]]
    out = dict(audio=clip, dur=len(clip) / SR, words=words, who=meta["who"], text=meta["text"])
    _voice_cache[key] = out
    return out


def phase_vocoder(a, rate, n_fft=2048, hop=512):
    """Time-stretch by 1/rate without changing pitch (rate < 1 = longer)."""
    win = np.hanning(n_fft)
    frames = [np.fft.rfft(win * a[i:i + n_fft]) for i in range(0, len(a) - n_fft, hop)]
    S = np.array(frames).T
    steps = np.arange(0, S.shape[1] - 1, rate)
    phase = np.angle(S[:, 0]); omega = 2 * np.pi * hop * np.arange(S.shape[0]) / n_fft
    out = np.zeros(int(len(steps) * hop + n_fft))
    for k, st in enumerate(steps):
        i = int(st); f = st - i
        mag = (1 - f) * np.abs(S[:, i]) + f * np.abs(S[:, i + 1])
        frame = np.fft.irfft(mag * np.exp(1j * phase))
        out[k * hop: k * hop + n_fft] += win * frame
        dphi = np.angle(S[:, i + 1]) - np.angle(S[:, i]) - omega
        dphi = dphi - 2 * np.pi * np.round(dphi / (2 * np.pi))
        phase = phase + omega + dphi
    return (out / (np.max(np.abs(out)) + 1e-9) * np.max(np.abs(a))).astype(np.float32)


def process_voice(a, fx):
    """Returns processed audio and the factor by which timings got stretched."""
    from scipy.signal import resample_poly, butter, sosfilt
    tscale = 1.0
    if fx.get("stretch"):
        a = phase_vocoder(a.astype(np.float64), 1.0 / fx["stretch"]); tscale *= fx["stretch"]
    if fx.get("speed"):
        sp = fx["speed"]; up = 100; down = int(round(100 * sp))
        a = resample_poly(a, up, down).astype(np.float32); tscale /= sp
    if fx.get("lp"):
        a = sosfilt(butter(4, fx["lp"] / (SR / 2), "low", output="sos"), a).astype(np.float32) * fx.get("lp_gain", 1.6)
    if fx.get("drive"):
        d = fx["drive"]; a = (np.tanh(a * d) / np.tanh(d) * np.max(np.abs(a))).astype(np.float32)
    if fx.get("gain"):
        a = (a * fx["gain"]).astype(np.float32)
    return a, tscale


def mouth_track(key):
    """Per-frame mouth openness 0..1 and 'width' 0..1 for a voice clip (FPS resolution)."""
    v = voice(key); a = v["audio"]
    hop = SR // FPS
    n = len(a) // hop + 2
    op = np.zeros(n); wd = np.zeros(n)
    for i in range(n):
        seg = a[max(0, i * hop - hop // 2): i * hop + hop]
        if len(seg) < 8: continue
        rms = math.sqrt(float(np.mean(seg * seg)))
        op[i] = rms
        zc = np.mean(np.abs(np.diff(np.sign(seg)))) / 2
        wd[i] = zc
    ref = np.percentile(op[op > 0.01], 90) if np.any(op > 0.01) else 1
    op = np.clip((op - 0.012) / (ref - 0.012 + 1e-6), 0, 1.15)
    # light smoothing + attack/release so it reads as speech, not flicker
    sm = np.zeros(n); cur = 0
    for i in range(n):
        tgt = op[i]
        cur = cur + (tgt - cur) * (0.75 if tgt > cur else 0.45)
        sm[i] = cur
    wd = np.clip(wd * 6, 0, 1)
    return sm, wd


_mouth_cache = {}

def mouth_at(keys, t):
    """Combined mouth openness for whichever of the given voice lines is playing at time t."""
    best = (0.0, 0.5)
    for k in keys:
        t0 = LINE_TIMES.get(k)
        if t0 is None: continue
        v = voice(k)
        if t0 <= t < t0 + v["dur"]:
            if k not in _mouth_cache: _mouth_cache[k] = mouth_track(k)
            op, wd = _mouth_cache[k]
            i = int((t - t0) * FPS)
            if 0 <= i < len(op):
                best = (float(op[i]), float(wd[i]))
    return best


def talking(keys, t):
    for k in keys:
        t0 = LINE_TIMES.get(k)
        if t0 is not None and t0 <= t < t0 + voice(k)["dur"]:
            return True
    return False


def word_time(key, word_index):
    return LINE_TIMES[key] + voice(key)["words"][word_index]["t"]


def line_end(key):
    return LINE_TIMES[key] + voice(key)["dur"]


def noise1(x, seed=0):
    """Cheap smooth 1D value noise in [-1,1]."""
    i = math.floor(x); f = x - i
    def h(n):
        n = (n * 374761393 + seed * 668265263) & 0xffffffff
        n = (n ^ (n >> 13)) * 1274126177 & 0xffffffff
        return ((n ^ (n >> 16)) & 0xffff) / 32767.5 - 1
    u = f * f * (3 - 2 * f)
    return h(i) * (1 - u) + h(i + 1) * u
