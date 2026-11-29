"""Part 1 draws the shared quadruped rigs from ../engine/characters.py (one source of truth for both parts).

The engine module is executed in this module's namespace so it binds to Part 1's own common/gfx/kitchen modules.
"""
import os as _os
_SRC = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "engine", "characters.py")
with open(_SRC, encoding="utf-8") as _f:
    exec(compile(_f.read(), _SRC, "exec"))
