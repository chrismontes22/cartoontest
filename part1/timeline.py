"""Master timeline for Part 1. All times in seconds; derived from the real voice-clip lengths."""
from common import LINE_TIMES, voice, line_end, word_time

T = {}

def build():
    if T: return T
    L = LINE_TIMES
    T["title_end"] = 5.2          # iris fully open
    T["kitchen"] = 4.4            # kitchen starts rendering under the iris
    T["milo_in"] = 5.2
    T["milo_stop"] = 7.85
    L["l01"] = 8.35
    L["l02"] = line_end("l01") + 0.45
    L["l03"] = line_end("l02") + 0.45
    L["l04"] = line_end("l03") + 0.25
    T["bubble_in"] = word_time("l03", 2) - 0.05          # "once"
    T["bubble_out"] = line_end("l04") + 0.05
    T["stare"] = line_end("l04") + 0.35
    T["stare_cookies"] = T["stare"] + 1.45
    T["stare_back"] = T["stare"] + 3.05
    L["l05"] = T["stare"] + 4.3
    L["l06"] = line_end("l05") + 0.3
    L["l07"] = line_end("l06") + 0.3
    L["l08"] = line_end("l07") + 0.3
    L["l09"] = line_end("l08") + 0.2
    T["scratch"] = line_end("l09") + 0.1
    T["whip"] = T["scratch"] + 0.02
    L["l10"] = T["whip"] + 0.3
    T["freeze"] = line_end("l10") + 0.25
    T["eyes_dart"] = T["freeze"] + 2.0
    T["sneak"] = T["freeze"] + 2.75
    T["sneak_walk"] = T["sneak"] + 0.45
    T["hide"] = T["sneak_walk"] + 4.0
    T["reveal"] = T["hide"] + 1.6
    T["iris_out"] = T["hide"] + 3.6
    T["end_card"] = T["iris_out"] + 1.6
    T["end"] = T["end_card"] + 4.4
    return T


def events():
    """Sound-effect cue sheet shared by the renderer (for visual sync) and the audio mixer."""
    t = build()
    ev = []
    add = lambda name, time, **kw: ev.append(dict(name=name, t=time, **kw))
    # title
    for i in range(len("COOKIE CAPER")):
        add("plink", 0.55 + i * 0.075, n=i)
    add("whoosh", 0.25, dur=0.5, pan=0)
    add("pop", 2.25, pitch=1.0)
    add("peek", 2.9)
    add("iris", 4.35)
    # Milo enters, trotting and sniffing
    step_t = t["milo_in"]
    while step_t < t["milo_stop"]:
        add("step", step_t, pan=-0.5, soft=1); step_t += 0.215
    for s in (6.0, 6.75, 7.45):
        add("sniff", s, who="milo", n=2, pan=-0.3)
    add("skid", t["milo_stop"] - 0.05, pan=0)
    add("turn", t["milo_stop"] + 0.22, pan=0)
    add("hop", LINE_TIMES["l01"] + 0.02, pan=0.2)
    add("sniff", word_time("l01", 3) + 0.05, who="milo", n=2, pan=0.2)
    add("perk", LINE_TIMES["l01"] + 0.12, pan=-0.2)
    # Phoebe's connoisseur sniffs
    for wi in (1, 2, 4):
        add("sniff", word_time("l02", wi) - 0.62, who="phoebe", n=2, pan=-0.2)
    add("boop", word_time("l02", 7) - 0.02, pan=-0.2)     # taps her nose on "nose"
    # thought bubble
    add("bubble", t["bubble_in"], pan=0)
    add("harp", t["bubble_in"] + 0.05)
    add("pop", t["bubble_out"], pitch=1.25)
    add("huff", LINE_TIMES["l04"] - 0.15, pan=-0.2)
    add("stomp", word_time("l04", 5) + 0.05, pan=-0.2)
    # the sparkly stare
    add("turn", t["stare"] + 0.02, pan=0.2)
    add("sparkle_big", t["stare"] + 0.35)
    add("choir", t["stare_cookies"] - 0.15, dur=2.0)
    add("twinkles", t["stare"] + 0.3, dur=4.0)
    add("sigh_swoon", t["stare_back"] + 0.25)
    add("turn", word_time("l05", 4) - 0.35, pan=0.2)
    add("ding", word_time("l06", 3) + 0.08)
    add("hop", LINE_TIMES["l07"] - 0.02, pan=0.2)
    add("swish", word_time("l07", 2) - 0.1, pan=0.2)
    add("swish", LINE_TIMES["l09"] + 0.05, pan=0.2)
    # Grandma
    add("scratch", t["scratch"])
    add("whoosh", t["whip"], dur=0.35, pan=0.6)
    add("glint", LINE_TIMES["l10"] - 0.12, pan=0.7)
    add("hit", LINE_TIMES["l10"], pan=0.5)
    add("rattle", LINE_TIMES["l10"] + 0.05, dur=1.3, pan=0.5)
    # freeze
    add("freeze_hit", t["freeze"])
    k = 0
    tt = t["freeze"] + 0.55
    while tt < t["iris_out"] + 1.2:
        add("tick", tt, tock=k % 2, vol=1.0 if tt < t["sneak"] else 0.55); tt += 0.62; k += 1
    add("gulp", t["freeze"] + 1.35, pan=0.2)
    add("eyes", t["eyes_dart"], pan=0.2)
    add("eyes", t["eyes_dart"] + 0.25, pan=0.2)
    # sneaking
    add("tiptoe_music", t["sneak_walk"], dur=t["hide"] - t["sneak_walk"])
    add("rustle", t["hide"] + 0.05, pan=0.45)
    add("crickets", t["reveal"] + 0.4, dur=2.2)
    add("blink", t["reveal"] + 1.35, pan=-0.3)
    add("iris", t["iris_out"])
    add("boop", t["iris_out"] + 1.25, pan=0.0)
    add("end_sting", t["end_card"] + 0.1)
    return ev
