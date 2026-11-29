"""Render Part 2 (python render.py [mux])."""
import partcfg
import math, os, sys
from renderer import render_video
import timeline

if __name__ == "__main__":
    T = timeline.build()
    total = int(math.ceil(T["end"] * 60))
    render_video("scene", total, os.path.join(partcfg.BUILD, "segments"), os.path.join(partcfg.BUILD, "audio", "mix.wav"),
                 partcfg.OUT, workers=int(os.environ.get("WORKERS", "7")), mux_only="mux" in sys.argv)
