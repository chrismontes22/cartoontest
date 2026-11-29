"""Paths + per-line voice processing for Part 2 (import this first)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENGINE = os.path.join(ROOT, "engine")
for p in (ENGINE, HERE):
    if p not in sys.path: sys.path.insert(0, p)
import common
common.BUILD = os.path.join(HERE, "build")
common.VOICE_FX.update({
    "p03": dict(drive=1.4),
    "p05": dict(drive=2.0, gain=1.05),
    "p06": dict(drive=1.8),
    "p07": dict(stretch=2.8, speed=0.72),      # slow-motion "Nooooo!"
    "p08": dict(speed=0.86),                   # slowed, dramatic
    "p10": dict(lp=1100, lp_gain=1.9),         # talking with a cookie in his mouth
})
BUILD = common.BUILD
OUT = os.path.join(ROOT, "The_Great_Cookie_Caper_Part2.mp4")
