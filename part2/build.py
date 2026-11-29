"""One-shot build for Part 2: voices (if missing) -> soundtrack -> 1080p60 render + mux.

    python build.py                      # full build
    python scene.py out_#.png 33.2 36.9  # render still frames for checking
"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))

def run(*args):
    subprocess.run([sys.executable, "-u", *args], cwd=HERE, check=True)

if not os.path.exists(os.path.join(HERE, "build", "voices", "meta.json")):
    run("voices.py")
run("audio.py")
run("render.py")
