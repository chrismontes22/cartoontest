"""Generate the voice lines for Part 1 with edge-tts (neural TTS) and decode to 48 kHz WAV."""
import asyncio, json, os, subprocess, sys
import edge_tts
import imageio_ffmpeg

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build", "voices")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

VOICES = {
    "milo":    dict(voice="en-US-RogerNeural",   rate="+6%",  pitch="+28Hz"),
    # Pip: same British voice, aged up a little - lower pitch plus a gentle "tape" drop (tape < 1 slows the clip,
    # lowering pitch and formants together, so she sounds like an older girl rather than just a deeper child)
    "pip":     dict(voice="en-GB-MaisieNeural",  rate="+8%",  pitch="+4Hz", tape=0.94),
    "grandma": dict(voice="en-US-AriaNeural",    rate="-6%",  pitch="-16Hz"),
}

LINES = [
    ("l01", "milo",    "Pip! Do you smell that?"),
    ("l02", "pip",     "Yes. Cookies. Chocolate chip. Freshly baked. My nose never lies."),
    ("l03", "milo",    "Your nose once told you a sock was a sandwich."),
    ("l04", "pip",     "It was a very convincing sock!"),
    ("l05", "milo",    "Just one little cookie... Grandma won't even notice."),
    ("l06", "pip",     "Milo, there are twelve cookies."),
    ("l07", "milo",    "Exactly! She won't notice one missing."),
    ("l08", "pip",     "What if she counts them?"),
    ("l09", "milo",    "Who counts cookies?!"),
    ("l10", "grandma", "I count everything!"),
]


async def gen(key, who, text):
    v = VOICES[who]
    mp3 = os.path.join(OUT, key + ".mp3")
    wav = os.path.join(OUT, key + ".wav")
    words = []
    com = edge_tts.Communicate(text, v["voice"], rate=v["rate"], pitch=v["pitch"], boundary="WordBoundary")
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append(dict(t=chunk["offset"] / 1e7, d=chunk["duration"] / 1e7, w=chunk["text"]))
    tape = v.get("tape", 1.0)
    af = ["-af", "aresample=48000,asetrate=%d,aresample=48000" % int(round(48000 * tape))] if tape != 1.0 else []
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", mp3, "-ar", "48000", "-ac", "1", *af, wav], check=True)
    words = [dict(t=w["t"] / tape, d=w["d"] / tape, w=w["w"]) for w in words]
    return key, dict(who=who, text=text, words=words)


async def main():
    os.makedirs(OUT, exist_ok=True)
    only = set(sys.argv[1:])
    meta_path = os.path.join(OUT, "meta.json")
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    todo = [l for l in LINES if not only or l[0] in only]
    for key, who, text in todo:
        k, m = await gen(key, who, text)
        meta[k] = m
        print(k, who, text)
    json.dump(meta, open(meta_path, "w"), indent=1)


if __name__ == "__main__":
    asyncio.run(main())
