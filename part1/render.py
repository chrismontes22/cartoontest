"""Render Part 1 to 1920x1080 @ 60 fps: parallel skia workers -> x264 segments -> concat + mux soundtrack."""
import math, os, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
import imageio_ffmpeg
from common import W, H, FPS, BUILD, HERE

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SEG_DIR = os.path.join(BUILD, "segments")
OUT = os.path.join(os.path.dirname(HERE), "The_Great_Cookie_Caper_Part1.mp4")
CHUNK = 48

_S = None

def worker(job):
    global _S
    import skia
    if _S is None:
        import scene
        _S = scene
    start, end, path = job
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
        _S.render(c, f / FPS)
        surf.readPixels(info, buf, W * 4, 0, 0)
        p.stdin.write(memoryview(buf))
    p.stdin.close(); p.wait()
    return start, end, time.time() - t0


def main():
    import timeline
    T = timeline.build()
    total = int(math.ceil(T["end"] * FPS))
    mux_only = len(sys.argv) > 1 and sys.argv[1] == "mux"
    if mux_only: sys.argv.pop(1)
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    b = int(sys.argv[2]) if len(sys.argv) > 2 else total
    procs = int(os.environ.get("WORKERS", "7"))
    os.makedirs(SEG_DIR, exist_ok=True)
    jobs = [(s, min(s + CHUNK, b), os.path.join(SEG_DIR, "seg_%05d.mp4" % s)) for s in range(a, b, CHUNK)]
    # slowest chunks (title, shout) first for better load balancing
    jobs.sort(key=lambda j: 0 if j[0] < 300 else 1)
    t0 = time.time(); done = 0
    if mux_only: jobs_to_run = []
    else: jobs_to_run = jobs
    with Pool(procs if jobs_to_run else 1) as pool:
        for (s, e, dt) in pool.imap_unordered(worker, jobs_to_run):
            done += e - s
            print("frames %5d-%5d  %.1fs  (%d/%d, %.0fs elapsed)" % (s, e, dt, done, b - a, time.time() - t0), flush=True)
    jobs.sort(key=lambda j: j[0])
    lst = os.path.join(SEG_DIR, "list.txt")
    with open(lst, "w") as f:
        for j in jobs: f.write("file '%s'\n" % j[2].replace("\\", "/"))
    audio = os.path.join(BUILD, "audio", "mix.wav")
    out = OUT if (a == 0 and b == total) else os.path.join(BUILD, "preview_%d_%d.mp4" % (a, b))
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst]
    if a == 0:
        cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-shortest"]
    else:
        cmd += ["-itsoffset", "0", "-ss", str(a / FPS), "-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-shortest"]
    cmd += ["-c:v", "copy", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print("wrote", out, "in %.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
