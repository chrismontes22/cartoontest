"""Voice lines for Part 2 - Operation Cookie."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "engine"))
from voicegen import generate

LINES = [
    ("p01", "phoebe", "Welcome to Operation Cookie. Rule number one: be quiet.", dict(rate="-4%")),
    ("p02", "milo",   "Got it."),
    ("p03", "phoebe", "Why does your collar sound like a rubber duck?!", dict(rate="+8%", pitch="+16Hz")),
    ("p04", "milo",   "Fashion is painful.", dict(rate="-6%")),
    ("p05", "phoebe", "Milo! Brakes!", dict(rate="+14%", pitch="+24Hz")),
    ("p06", "milo",   "I don't know how chairs work!", dict(rate="+16%", pitch="+40Hz")),
    ("p07", "milo",   "Nooooooo!", dict(rate="-10%", pitch="+20Hz")),
    ("p08", "milo",   "My beautiful, round, treasure!", dict(rate="-12%", pitch="+20Hz")),
    ("p09", "phoebe", "You caught the cookie?"),
    ("p10", "milo",   "I have many talents.", dict(rate="-4%")),
    ("p11", "milo",   "That was a terrible decision. I should've savored it.", dict(rate="-8%", pitch="+18Hz")),
]

if __name__ == "__main__":
    generate(LINES, os.path.join(HERE, "build", "voices"), set(sys.argv[1:]) or None)
