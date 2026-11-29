"""Parallel renderer: skia workers -> x264 segments (1080p60) -> concat + mux soundtrack."""
import importlib, math, os, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
import imageio_ffmpeg
from common import W, H, FPS

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
_S = {}

def worker(job):
    import skia
    mod, start, end, path = job
    if mod not in _S: _S[mod] = importlib.import_module(mod)
    S = _S[mod]
    surf = skia.Surface(W, H); c = surf.getCanvas()
    buf = np.zeros((H, W, 4), np.uint8)
    info = skia.ImageInfo.Make(W, H, skia.kBGRA_8888_ColorType, skia.kPremul_AlphaType)
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-threads", "2",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(start, end):
        S.render(c, f / FPS)
        surf.readPixels(info, buf, W * 4, 0, 0)
        p.stdin.write(memoryview(buf))
    p.stdin.close(); p.wait()
    return start, end, time.time() - t0


def render_video(scene_module, total, seg_dir, audio, out, workers=7, mux_only=False, chunk=48, slow_first=300):
    os.makedirs(seg_dir, exist_ok=True)
    jobs = [(scene_module, s, min(s + chunk, total), os.path.join(seg_dir, "seg_%05d.mp4" % s)) for s in range(0, total, chunk)]
    order = sorted(jobs, key=lambda j: 0 if j[1] < slow_first else 1)
    t0 = time.time(); done = 0
    if not mux_only:
        with Pool(workers) as pool:
            for (s, e, dt) in pool.imap_unordered(worker, order):
                done += e - s
                print("frames %5d-%5d  %.1fs  (%d/%d, %.0fs elapsed)" % (s, e, dt, done, total, time.time() - t0), flush=True)
    lst = os.path.join(seg_dir, "list.txt")
    with open(lst, "w") as f:
        for j in jobs: f.write("file '%s'\n" % j[3].replace("\\", "/"))
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio,
           "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-shortest", "-c:v", "copy", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print("wrote", out, "in %.0fs" % (time.time() - t0))
