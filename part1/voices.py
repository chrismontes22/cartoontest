"""Generate the voice lines for Part 1 and decode them to 48 kHz WAV.

Most characters use edge-tts (neural TTS, which also reports word timings). Phoebe uses Gemini TTS, which takes acting
directions and sounds far more natural; its takes are kept in voice_takes/ because every generation is different and
the free API quota is small. Gemini gives no word timings, so they come from aligning each take against an edge-tts
reference read of the same line (align.py).

    python voices.py                 # all lines (existing Gemini takes are reused)
    python voices.py l02 l04         # just these lines
    python voices.py --retake l02    # ask Gemini for a fresh take of l02
"""
import asyncio, base64, io, json, os, re, subprocess, sys, time, wave
import numpy as np
import edge_tts
import imageio_ffmpeg
from align import transfer_words

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build", "voices")
TAKES = os.path.join(HERE, "voice_takes")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
GEMINI_MODEL = "gemini-3.8-flash-tts"
GEMINI_LEVEL_DB = -18.0   # active-speech RMS the Gemini takes are normalised to (the level the mix was balanced for)

PHOEBE_STYLE = (
    "Charming, playful cartoon cat with a light, gentle British accent. "
    "Youthful, bright, and warm with just a touch of regal poise and dry wit—"
    "spirited and relatable, not overly posh, slow, or stiff. Brisk, lively, natural comedic timing."
)

VOICES = {
    "milo":    dict(voice="en-US-RogerNeural",   rate="+6%",  pitch="+28Hz"),
    # Phoebe: a bright, youthful cartoon cat with a light British lilt and a touch of regal poise. Voiced by
    # Gemini TTS ("Leda") with acting directions; speed adjusts pacing via ffmpeg atempo before alignment.
    "phoebe":  dict(engine="gemini", voice="Leda", style=PHOEBE_STYLE, speed=1.16, ref="en-GB-SoniaNeural"),
    "grandma": dict(voice="en-US-AriaNeural",    rate="-6%",  pitch="-16Hz"),
}

LINES = [
    ("l01", "milo",    "Phoebe! Do you smell that?"),
    ("l02", "phoebe",  "Yes. Cookies. Chocolate chip. Freshly baked. My nose never lies."),
    ("l03", "milo",    "Your nose once told you a sock was a sandwich."),
    ("l04", "phoebe",  "It was a very convincing sock!"),
    ("l05", "milo",    "Just one little cookie... Grandma won't even notice."),
    ("l06", "phoebe",  "Milo, there are twelve cookies."),
    ("l07", "milo",    "Exactly! She won't notice one missing."),
    ("l08", "phoebe",  "What if she counts them?"),
    ("l09", "milo",    "Who counts cookies?!"),
    ("l10", "grandma", "I count everything!"),
]


async def edge_say(text, voice, rate, pitch, mp3):
    """edge-tts to an mp3; returns the word boundaries [{t, d, w}] in seconds."""
    words = []
    com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append(dict(t=chunk["offset"] / 1e7, d=chunk["duration"] / 1e7, w=chunk["text"]))
    return words


def read_wav(path):
    w = wave.open(path)
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
    if w.getnchannels() > 1: x = x.reshape(-1, w.getnchannels()).mean(1)
    return x, w.getframerate()


def decode(src, dst, extra=()):
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src, "-ar", "48000", "-ac", "1", *extra, dst], check=True)


def gemini_take(text, v, path):
    """Ask Gemini TTS for one take and save it as a WAV. Retries through per-minute rate limits."""
    from google import genai
    from google.genai import types
    sys.path.insert(0, os.path.dirname(HERE))
    try:
        from config import API_KEY
    except ImportError:
        API_KEY = ""
    key = (API_KEY or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if not key:
        sys.exit("No Gemini API key: put API_KEY in ../config.py or set GEMINI_API_KEY")
    client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
    contents = [types.Content(role="user", parts=[types.Part(text=text, speech_metadata=types.SpeechMetadata(style=v["style"]))])]
    cfg = types.GenerateContentConfig(response_modalities=["AUDIO"], speech_config=types.SpeechConfig(
        voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=v["voice"]))))
    for attempt in range(5):
        try:
            r = client.models.generate_content(model=GEMINI_MODEL, contents=contents, config=cfg)
            break
        except Exception as e:
            s = str(e)
            if "PerDay" in s:
                sys.exit("Gemini TTS daily quota used up - try again tomorrow (existing takes in voice_takes/ still work)")
            if "429" not in s and "503" not in s or attempt == 4:
                raise
            m = re.search(r"retryDelay'?: '?(\d+)", s)
            wait = int(m.group(1)) + 2 if m else 20
            print("  rate limited, waiting %ds" % wait, flush=True)
            time.sleep(wait)
    part = next(p for c in r.candidates for p in c.content.parts if p.inline_data and p.inline_data.data)
    data = part.inline_data.data
    data = base64.b64decode(data) if isinstance(data, str) else data
    if data[:4] != b"RIFF":   # raw 16-bit PCM
        sr = int((re.search(r"rate=(\d+)", part.inline_data.mime_type or "") or [0, 24000])[1])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(data)
        data = buf.getvalue()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(data)


async def gen_gemini(key, who, text, retake=False):
    v = VOICES[who]
    take = os.path.join(TAKES, "%s_%s.wav" % (key, v["voice"]))
    if retake or not os.path.exists(take):
        gemini_take(text, v, take)
    # level-match the take, then decode to the 48 kHz clip the renderer reads (+ an mp3 like the edge lines)
    x, sr = read_wav(take)
    hop = int(0.02 * sr)
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(len(x) // hop)])
    act = e[e > np.percentile(e, 95) * 10 ** (-30 / 20)]
    gain = GEMINI_LEVEL_DB - 20 * np.log10(np.sqrt(np.mean(act ** 2)))
    gain = min(gain, -1.0 - 20 * np.log10(np.max(np.abs(x)) + 1e-9))   # keep peaks under -1 dBFS
    wav = os.path.join(OUT, key + ".wav")
    af = ["volume=%.2fdB" % gain]
    speed = v.get("speed", 1.0)
    if speed != 1.0:
        af.append("atempo=%.4f" % speed)
    decode(take, wav, ["-af", ",".join(af)])
    decode(wav, os.path.join(OUT, key + ".mp3"))
    # word timings: edge-tts reference read of the same text, aligned onto the take
    ref_mp3 = os.path.join(OUT, key + "_ref.mp3"); ref_wav = ref_mp3[:-4] + ".wav"
    ref_words = await edge_say(text, v["ref"], "+0%", "+0Hz", ref_mp3)
    decode(ref_mp3, ref_wav)
    ref, ref_sr = read_wav(ref_wav)
    clip, clip_sr = read_wav(wav)
    words = transfer_words(ref, ref_sr, ref_words, clip, clip_sr)
    os.remove(ref_mp3); os.remove(ref_wav)
    return key, dict(who=who, text=text, words=words)


async def gen(key, who, text, retake=False):
    v = VOICES[who]
    if v.get("engine") == "gemini":
        return await gen_gemini(key, who, text, retake)
    mp3 = os.path.join(OUT, key + ".mp3")
    wav = os.path.join(OUT, key + ".wav")
    words = await edge_say(text, v["voice"], v["rate"], v["pitch"], mp3)
    tape = v.get("tape", 1.0)
    af = ["-af", "aresample=48000,asetrate=%d,aresample=48000" % int(round(48000 * tape))] if tape != 1.0 else []
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", mp3, "-ar", "48000", "-ac", "1", *af, wav], check=True)
    words = [dict(t=w["t"] / tape, d=w["d"] / tape, w=w["w"]) for w in words]
    return key, dict(who=who, text=text, words=words)


async def main():
    os.makedirs(OUT, exist_ok=True)
    args = sys.argv[1:]
    retake = "--retake" in args
    only = set(a for a in args if not a.startswith("--"))
    meta_path = os.path.join(OUT, "meta.json")
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    todo = [l for l in LINES if not only or l[0] in only]
    for key, who, text in todo:
        k, m = await gen(key, who, text, retake)
        meta[k] = m
        print(k, who, text)
    json.dump(meta, open(meta_path, "w"), indent=1)


if __name__ == "__main__":
    asyncio.run(main())
