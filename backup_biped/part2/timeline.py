"""Master timeline for Part 2 - Operation Cookie (seconds, derived from voice lengths)."""
import partcfg
from common import LINE_TIMES, voice, line_end, word_time

T = {}

def build():
    if T: return T
    L = LINE_TIMES
    T["kitchen"] = 4.4; T["title_end"] = 5.2
    T["slide_in"] = 5.05
    T["stamp"] = 6.3
    T["face"] = 7.55
    L["p01"] = 8.25
    L["p02"] = line_end("p01") + 0.3
    T["step"] = line_end("p02") + 0.35
    T["squeak"] = T["step"] + 0.42
    T["glare"] = T["squeak"] + 0.55
    L["p03"] = T["squeak"] + 1.75
    T["squeak2"] = line_end("p03") + 0.25
    L["p04"] = T["squeak2"] + 0.2
    T["sigh"] = line_end("p04") + 0.3
    T["walk"] = T["sigh"] + 0.7
    T["climb"] = T["walk"] + 1.35
    T["on_chair"] = T["climb"] + 0.75
    T["milo_go"] = T["climb"] + 0.9
    T["push"] = T["milo_go"] + 1.45
    T["roll"] = T["push"] + 0.3
    L["p05"] = T["roll"] + 0.25
    L["p06"] = line_end("p05") + 0.12
    T["bump"] = max(line_end("p06") + 0.1, T["roll"] + 3.6)
    T["slide"] = T["bump"] + 0.3
    T["teeter"] = T["slide"] + 0.8
    T["tip"] = T["teeter"] + 1.05
    T["slow0"] = T["tip"] + 0.1
    T["leapP"] = T["tip"] + 0.15
    T["leapM"] = T["tip"] + 0.3
    L["p07"] = T["tip"] + 0.35
    L["p08"] = line_end("p07") + 0.05
    T["catchP"] = T["tip"] + 1.45
    T["catchM"] = word_time("p08", 3) + 0.3
    T["slow1"] = line_end("p08") + 0.15
    T["landP"] = T["catchP"] + 1.7
    T["landM"] = T["slow1"] + 0.3
    T["glass_off"] = T["leapM"] + 0.45
    T["glass_land"] = T["slow1"] + 0.55
    T["turn"] = T["landM"] + 0.45
    T["stare"] = T["landM"] + 0.7
    L["p09"] = T["stare"] + 1.5
    L["p10"] = line_end("p09") + 0.35
    T["swallow"] = line_end("p10") + 0.35
    T["realize"] = T["swallow"] + 0.75
    L["p11"] = T["swallow"] + 1.35
    T["creak"] = line_end("p11") + 0.45
    T["collapse"] = T["creak"] + 0.75
    T["look_door"] = T["collapse"] + 1.4
    T["iris_out"] = T["collapse"] + 2.7
    T["end_card"] = T["iris_out"] + 1.6
    T["end"] = T["end_card"] + 4.4
    return T


def events():
    t = build(); L = LINE_TIMES
    ev = []
    add = lambda name, time, **kw: ev.append(dict(name=name, t=time, **kw))
    for i in range(len("COOKIE CAPER")): add("plink", 0.55 + i * 0.075, n=i)
    add("whoosh", 0.25, dur=0.5, pan=0); add("pop", 2.25, pitch=1.0); add("peek", 2.9); add("iris", 4.35)
    add("whoosh", t["slide_in"], dur=0.7, pan=-0.6); add("whoosh", t["slide_in"] + 0.15, dur=0.7, pan=0.6)
    add("skid", t["slide_in"] + 0.65, pan=-0.3); add("skid", t["slide_in"] + 0.8, pan=0.3)
    add("stamp", t["stamp"])
    add("turn", t["face"], pan=0)
    add("dink", word_time("p01", 4), pan=-0.1)
    add("shh", word_time("p01", 7) + 0.55, pan=0.1)
    add("glint", L["p02"] + 0.1, pan=-0.2)
    add("step", t["squeak"] - 0.02, pan=-0.2)
    add("squeak", t["squeak"], pan=-0.2, big=1)
    add("eyes", t["glare"] + 0.3, pan=0.2)
    add("squeak", t["squeak2"], pan=-0.2, big=0)
    add("glint", L["p04"] + 0.3, pan=-0.2)
    add("sigh", t["sigh"], pan=0.2)
    add("hop", t["climb"] + 0.2, pan=-0.4)
    add("cushion", t["on_chair"], pan=-0.4)
    add("idea", t["milo_go"] - 0.1, pan=-0.2)
    add("whoosh", t["push"] + 0.1, dur=0.4, pan=-0.4)
    add("roll", t["roll"], dur=t["bump"] - t["roll"])
    add("bonk", t["bump"]); add("rattle", t["bump"] + 0.04, dur=0.5, pan=0.3)
    add("scrape", t["slide"], dur=0.8)
    k = 0; tt = t["teeter"] + 0.15
    while tt < t["tip"] - 0.05: add("tink", tt, pan=0.1 + 0.1 * (k % 2)); tt += 0.32; k += 1
    add("slide_whistle", t["tip"])
    add("slow_whoosh", t["slow0"])
    add("glass_whoosh", t["glass_off"])
    add("clink", t["catchP"], pan=0.1)
    add("chomp", t["catchM"], pan=0.3)
    add("thud", t["landP"], pan=0.0)
    add("clatter", t["landP"] + 0.05, pan=0.0)
    add("thud", t["landM"], pan=0.35)
    add("glasses_clatter", t["glass_land"], pan=-0.3)
    add("blink", t["stare"] + 0.55, pan=-0.1); add("blink", t["stare"] + 0.6, pan=0.3)
    add("blink", t["stare"] + 1.05, pan=-0.1); add("blink", t["stare"] + 1.1, pan=0.3)
    add("gulp", t["swallow"], pan=0.3)
    add("creak", t["creak"], dur=0.75)
    add("crash", t["collapse"])
    add("wheel_roll", t["collapse"] + 0.35, dur=2.3)
    add("iris", t["iris_out"])
    add("boop", t["iris_out"] + 1.25, pan=0.0)
    return ev
