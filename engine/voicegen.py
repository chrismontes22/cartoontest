"""Shared TTS helper: generate voice lines with edge-tts (neural voices) and decode to 48 kHz mono WAV."""
import asyncio, json, os, subprocess
import edge_tts
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

VOICES = {
    "milo":    dict(voice="en-US-RogerNeural",   rate="+6%",  pitch="+28Hz"),
    "phoebe":  dict(voice="en-GB-MaisieNeural",  rate="+4%",  pitch="+12Hz"),
    "grandma": dict(voice="en-US-AriaNeural",    rate="-6%",  pitch="-16Hz"),
}


async def _gen(out_dir, key, who, text, over):
    v = dict(VOICES[who]); v.update(over or {})
    mp3 = os.path.join(out_dir, key + ".mp3"); wav = os.path.join(out_dir, key + ".wav")
    words = []
    com = edge_tts.Communicate(text, v["voice"], rate=v["rate"], pitch=v["pitch"], boundary="WordBoundary")
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append(dict(t=chunk["offset"] / 1e7, d=chunk["duration"] / 1e7, w=chunk["text"]))
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", mp3, "-ar", "48000", "-ac", "1", wav], check=True)
    return dict(who=who, text=text, words=words)


def generate(lines, out_dir, only=None):
    """lines: [(key, who, text[, overrides])]"""
    os.makedirs(out_dir, exist_ok=True)
    meta_path = os.path.join(out_dir, "meta.json")
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    async def run():
        for ln in lines:
            key, who, text = ln[:3]; over = ln[3] if len(ln) > 3 else None
            if only and key not in only: continue
            meta[key] = await _gen(out_dir, key, who, text, over)
            print(key, who, text, flush=True)
    asyncio.run(run())
    json.dump(meta, open(meta_path, "w"), indent=1)
