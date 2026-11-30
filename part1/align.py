"""Word timings for voice clips that come without them (e.g. Gemini TTS takes).

A reference reading of the same text is made with edge-tts, which reports word boundaries; both clips are turned
into normalised MFCC frames and aligned with dynamic time warping, and each reference word start/end is carried
across the warping path onto the take. Accurate to a few frames, which is plenty for cueing animation and sfx.
"""
import numpy as np
from scipy.fft import dct

HOP = 0.01   # 10 ms frames


def _mel_fb(sr, n_fft, n_mels=40, fmin=60.0, fmax=7600.0):
    mel = lambda f: 2595 * np.log10(1 + f / 700.0)
    imel = lambda m: 700 * (10 ** (m / 2595.0) - 1)
    pts = imel(np.linspace(mel(fmin), mel(fmax), n_mels + 2))
    bins = np.floor((n_fft + 1) * pts / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1))
    for i in range(n_mels):
        a, b, c = bins[i], bins[i + 1], bins[i + 2]
        if b > a: fb[i, a:b] = (np.arange(a, b) - a) / (b - a)
        if c > b: fb[i, b:c] = (c - np.arange(b, c)) / (c - b)
    return fb


def features(x, sr):
    """Per-utterance normalised MFCC (c0..c12) + deltas, one row per 10 ms."""
    hop = int(HOP * sr); win = int(0.025 * sr); n_fft = 1 << (win - 1).bit_length()
    x = np.append(x[0], x[1:] - 0.97 * x[:-1])
    n = 1 + max(0, (len(x) - win) // hop)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    fr = x[idx] * np.hamming(win)
    spec = np.abs(np.fft.rfft(fr, n_fft)) ** 2
    logmel = np.log(spec @ _mel_fb(sr, n_fft).T + 1e-10)
    c = dct(logmel, type=2, norm="ortho", axis=1)[:, :13]
    d = np.gradient(c, axis=0)
    f = np.hstack([c, d])
    return (f - f.mean(0)) / (f.std(0) + 1e-8)


def dtw_path(A, B):
    """Classic DTW (steps: diagonal, insert, delete); returns list of (i, j) frame pairs."""
    D = np.sqrt(((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))
    n, m = D.shape
    C = np.full((n + 1, m + 1), np.inf); C[0, 0] = 0
    for i in range(1, n + 1):
        row, prev = C[i], C[i - 1]
        di = D[i - 1]
        best = np.minimum(prev[:-1], prev[1:])          # diagonal vs vertical, for every j
        for j in range(1, m + 1):
            v = best[j - 1] if best[j - 1] < row[j - 1] else row[j - 1]
            row[j] = di[j - 1] + v
    i, j, path = n, m, []
    while i > 0 and j > 0:
        path.append((i - 1, j - 1))
        k = np.argmin((C[i - 1, j - 1], C[i - 1, j], C[i, j - 1]))
        if k == 0: i, j = i - 1, j - 1
        elif k == 1: i -= 1
        else: j -= 1
    return path[::-1]


def _speech_span(x, sr, th=0.015):
    idx = np.where(np.abs(x) > th)[0]
    if not len(idx): return 0, len(x)
    return max(0, idx[0] - int(0.02 * sr)), min(len(x), idx[-1] + int(0.05 * sr))


def _onsets(x, sr, min_gap=0.1, th_db=-35.0):
    """Times where speech resumes after at least min_gap of near-silence (relative to the clip's loudest frames)."""
    hop = int(HOP * sr)
    n = len(x) // hop
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) + 1e-9 for i in range(n)])
    db = 20 * np.log10(e / np.percentile(e, 95))
    loud = db > th_db
    out, quiet = [], 0
    for i, v in enumerate(loud):
        if v:
            if quiet * HOP >= min_gap or (not out and i * HOP < 0.6): out.append(i * HOP)
            quiet = 0
        else:
            quiet += 1
    return np.array(out)


def transfer_words(ref, ref_sr, words, take, take_sr):
    """Map reference word timings [{t, d, w}] (seconds in ref) onto the take; returns the same shape in take seconds."""
    r0, r1 = _speech_span(ref, ref_sr); t0, t1 = _speech_span(take, take_sr)
    A = features(ref[r0:r1], ref_sr); B = features(take[t0:t1], take_sr)
    path = dtw_path(A, B)
    first = {}; last = {}
    for i, j in path:
        first.setdefault(i, j); last[i] = j
    def to_take(t_ref, edge):
        f = int(round((t_ref - r0 / ref_sr) / HOP))
        f = min(max(f, 0), len(A) - 1)
        j = first[f] if edge == "start" else last[f]
        return t0 / take_sr + j * HOP
    on_ref = _onsets(ref, ref_sr); on_take = _onsets(take, take_sr)
    out = []
    prev_s = -1.0
    for k, w in enumerate(words):
        s = to_take(w["t"], "start"); e = to_take(w["t"] + w["d"], "end")
        # DTW is vaguest inside pauses. A word that follows a pause in the reference starts where speech resumes:
        # find that onset in the reference, carry it across the path, snap to the matching onset in the take and
        # keep the reference's own lead/lag between the word boundary and the audible onset.
        gap = w["t"] - (words[k - 1]["t"] + words[k - 1]["d"]) if k else 1.0
        if gap > 0.12 and len(on_ref) and len(on_take):
            ro = on_ref[np.argmin(np.abs(on_ref - w["t"]))]
            if abs(ro - w["t"]) < 0.2:
                est = to_take(ro, "start")
                cand = on_take[(np.abs(on_take - est) < 0.25) & (on_take > prev_s + 0.1)]
                if len(cand):
                    o = cand[np.argmin(np.abs(cand - est))]
                    ns = o + (w["t"] - ro)
                    e += ns - s; s = ns
        prev_s = s
        s = max(0.0, s)
        out.append(dict(t=round(s, 4), d=round(max(0.03, e - s), 4), w=w["w"]))
    return out
