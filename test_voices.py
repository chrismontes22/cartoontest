"""Audition Gemini TTS prebuilt voices against the cartoon script lines before rendering.

Workflow:
  1. Paste your Gemini API key into API_KEY below.
  2. Run `python test_voices.py` in the terminal.
  3. Pick one or more of the 30 voices for Milo, Phoebe, and Grandma in the popup window.
  4. Click "Play Voices" — the script plays each audition directly in memory (no files created).

Reads dialogue lines directly from part1/voices.py and part2/voices.py (via AST parsing,
so edge-tts is not required) without touching part1/build or part2/build.

CLI examples (skip GUI):
  python test_voices.py --list
  python test_voices.py --no-gui
  python test_voices.py --char milo --lines l01 --voices Puck Fenrir
  python test_voices.py --char grandma --all-voices --save
"""
import argparse
import ast
import base64
import io
import os
import re
import sys
import time
import wave
from config import API_KEY
from google import genai
from google.genai import types

# ---------------------------------------------------------------------------
# Quick settings (edit these directly)
# ---------------------------------------------------------------------------

# Options: "gemini-3.8-flash-tts" (studio quality),
#          "gemini-3.8-flash-lite-tts" (faster/cheaper),
#          "gemini-2.5-flash-preview-tts" (older preview)
MODEL = "gemini-3.8-flash-tts"

AVAILABLE_MODELS = [
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-2.5-flash-preview-tts",
]

OUT_DIR = "voice_tests"

CHARACTER_LABELS = {
    "milo": "Milo (Puppy)",
    "phoebe": "Phoebe (Cat)",
    "grandma": "Grandma",
}

# All 30 prebuilt Gemini TTS studio voices
ALL_VOICES = {
    "Achernar": "Female - Soft / Warm",
    "Achird": "Male - Friendly",
    "Algenib": "Male - Gravelly / Textured",
    "Algieba": "Male - Smooth",
    "Alnilam": "Male - Firm / Confident",
    "Aoede": "Female - Breezy / Relaxed",
    "Autonoe": "Female - Bright / Cheerful",
    "Callirrhoe": "Female - Easy-going / Friendly",
    "Charon": "Male - Informative / Calm",
    "Despina": "Female - Smooth / Gentle",
    "Enceladus": "Male - Breathy / Soft",
    "Erinome": "Female - Clear / Articulate",
    "Fenrir": "Male - Excitable / Energetic",
    "Gacrux": "Female - Mature",
    "Iapetus": "Male - Clear",
    "Kore": "Female - Firm / Strong",
    "Laomedeia": "Female - Upbeat / Positive",
    "Leda": "Female - Youthful / Energetic",
    "Orus": "Male - Firm / Calm",
    "Pulcherrima": "Female - Forward",
    "Puck": "Male - Upbeat / Lively",
    "Rasalgethi": "Male - Informative Narrator",
    "Sadachbia": "Male - Lively",
    "Sadaltager": "Male - Knowledgeable",
    "Schedar": "Male - Even / Steady",
    "Sulafat": "Female - Warm",
    "Umbriel": "Male - Easy-going",
    "Vindemiatrix": "Female - Gentle",
    "Zephyr": "Female - Bright / Clear",
    "Zubenelgenubi": "Male - Casual",
}

# Curated candidate voices per character for quick auditioning
CHARACTER_VOICES = {
    "milo": ["Puck", "Fenrir", "Achird", "Zubenelgenubi", "Sadachbia"],
    "phoebe": ["Leda", "Zephyr", "Aoede", "Despina", "Erinome"],
    "grandma": ["Gacrux", "Sulafat", "Kore", "Vindemiatrix", "Achernar"],
}

# Default acting/delivery directions passed to Gemini TTS
CHARACTER_STYLES = {
    "milo": "energetic, goofy cartoon puppy, expressive and playful",
    "phoebe": (
        "Charming, playful cartoon cat with a light, gentle British accent. "
        "Youthful, bright, and warm with just a touch of regal poise and dry wit—"
        "spirited and relatable, not overly posh, slow, or stiff. Brisk, lively, natural comedic timing."
    ),
    "grandma": "warm but stern cartoon grandmother with sharp comedic timing",
}

# Signature lines used when running with no --lines / --part / --all-lines flags
DEFAULT_SAMPLE_LINES = {
    "milo": ["l01"],
    "phoebe": ["l02"],
    "grandma": ["l10"],
}

HERE = os.path.dirname(os.path.abspath(__file__))


def _str_const(node):
    """Return string value if AST node is a string literal, else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def load_script_lines():
    """Parse LINES from part1/voices.py and part2/voices.py without importing edge_tts.

    Returns a list of (part_num, key, who, text) tuples.
    """
    lines = []
    for part_num in (1, 2):
        path = os.path.join(HERE, f"part{part_num}", "voices.py")
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=path)
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            if not any(isinstance(t, ast.Name) and t.id == "LINES" for t in node.targets):
                continue
            if not isinstance(node.value, (ast.List, ast.Tuple)):
                continue
            for item in node.value.elts:
                if not isinstance(item, (ast.Tuple, ast.List)) or len(item.elts) < 3:
                    continue
                key = _str_const(item.elts[0])
                who = _str_const(item.elts[1])
                text = _str_const(item.elts[2])
                if key is not None and who is not None and text is not None:
                    lines.append((part_num, key, who, text))
    return lines


def resolve_api_key():
    """Return the configured API key, falling back to environment variables."""
    placeholder = "PASTE_YOUR_GEMINI_API_KEY_HERE"
    key = (API_KEY or "").strip()
    if key and key != placeholder:
        return key
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


def build_request_parts(model, text, voice_name, style):
    """Build (contents, GenerateContentConfig) for Gemini 3.x or 2.5 TTS models."""
    is_v3 = "3." in model
    if is_v3:
        part_kwargs = {"text": text}
        if style:
            part_kwargs["speech_metadata"] = types.SpeechMetadata(style=style)
        contents = [types.Content(role="user", parts=[types.Part(**part_kwargs)])]
    else:
        contents = f"Say in a {style} tone: {text}" if style else text

    config = types.GenerateContentConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
            )
        ),
    )
    return contents, config


def to_wav_bytes(audio_bytes, mime_type=""):
    """Convert raw PCM or RIFF bytes into an in-memory WAV byte buffer."""
    if audio_bytes[:4] == b"RIFF":
        return audio_bytes

    match = re.search(r"rate=(\d+)", mime_type or "")
    sample_rate = int(match.group(1)) if match else 24000
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_bytes)
    return buf.getvalue()


def save_wav_file(out_path, wav_bytes):
    """Write WAV bytes to disk (used only when --save is enabled)."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(wav_bytes)


def synthesize_line(client, model, text, voice_name, style):
    """Call Gemini TTS and return in-memory WAV bytes without touching disk."""
    contents, config = build_request_parts(model, text, voice_name, style)
    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=config,
    )

    for candidate in response.candidates or []:
        if not candidate.content or not candidate.content.parts:
            continue
        for part in candidate.content.parts:
            if part.inline_data and part.inline_data.data is not None:
                data = part.inline_data.data
                audio_bytes = base64.b64decode(data) if isinstance(data, str) else data
                mime_type = getattr(part.inline_data, "mime_type", "") or ""
                return to_wav_bytes(audio_bytes, mime_type)

    raise RuntimeError(f"No audio data returned for voice={voice_name!r}")


def _repack_wav_bytes(wav_bytes):
    """Re-pack WAV bytes into a clean standard RIFF PCM buffer."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as src:
        params = src.getparams()
        frames = src.readframes(params.nframes)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as dst:
        dst.setnchannels(params.nchannels)
        dst.setsampwidth(params.sampwidth)
        dst.setframerate(params.framerate)
        dst.writeframes(frames)
    return buf.getvalue()


def play_wav_bytes(wav_bytes):
    """Play WAV audio directly from memory on Windows (no file created)."""
    try:
        import winsound
        try:
            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY)
        except RuntimeError:
            winsound.PlaySound(_repack_wav_bytes(wav_bytes), winsound.SND_MEMORY)
    except Exception as exc:
        print(f"  [warn] could not play audio in memory: {exc}")


def print_catalog(script_lines):
    """Display all parsed script lines and available prebuilt voices."""
    print("=== Script Lines ===")
    current_part = None
    for part_num, key, who, text in script_lines:
        if part_num != current_part:
            current_part = part_num
            print(f"\nPart {part_num}:")
        print(f"  {key:4s} [{who:7s}] {text}")

    print("\n=== Prebuilt Gemini Voices (30) ===")
    for name, desc in ALL_VOICES.items():
        print(f"  {name:15s} {desc}")

    print("\n=== Default Character Candidate Voices ===")
    for who, voices in CHARACTER_VOICES.items():
        print(f"  {who:8s}: {', '.join(voices)}")


class VoicePickerDialog:
    """Tkinter dialog for picking Gemini TTS voices and options for each character."""

    LINE_MODES = [
        ("sample", "Sample (1 line per character: l01, l02, l10)"),
        ("part1", "Part 1 (all 10 lines: l01-l10)"),
        ("part2", "Part 2 (all 11 lines: p01-p11)"),
        ("all", "All lines (Part 1 & Part 2 - 21 lines)"),
    ]

    def __init__(self, root, default_model=MODEL, has_api_key=True):
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.root = root
        self.result = None
        self.voice_names = sorted(ALL_VOICES.keys())
        self.listboxes = {}
        self.count_labels = {}
        self.style_vars = {}

        root.title("Gemini TTS Voice Picker")
        root.geometry("920x640")
        root.minsize(780, 520)

        outer = ttk.Frame(root, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            outer,
            text="Click voices to toggle them for each character (leave empty to skip a character), then click Play Voices.",
        ).pack(anchor=tk.W, pady=(0, 4))

        if not has_api_key:
            ttk.Label(
                outer,
                text="Warning: API_KEY is not set yet. Paste your key into API_KEY at the top of test_voices.py before playing.",
                foreground="#b45309",
            ).pack(anchor=tk.W, pady=(0, 8))

        cols = ttk.Frame(outer)
        cols.pack(fill=tk.BOTH, expand=True, pady=(4, 10))
        for idx, who in enumerate(("milo", "phoebe", "grandma")):
            cols.columnconfigure(idx, weight=1, uniform="chars")
        cols.rowconfigure(0, weight=1)

        for idx, who in enumerate(("milo", "phoebe", "grandma")):
            self._build_character_column(cols, idx, who)

        opts = ttk.LabelFrame(outer, text="Run Options", padding=10)
        opts.pack(fill=tk.X, pady=(0, 10))

        self.line_mode_var = tk.StringVar(value="sample")
        lines_frame = ttk.Frame(opts)
        lines_frame.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(lines_frame, text="Lines:").pack(side=tk.LEFT, padx=(0, 8))
        for mode_val, mode_label in self.LINE_MODES:
            ttk.Radiobutton(
                lines_frame,
                text=mode_label,
                value=mode_val,
                variable=self.line_mode_var,
            ).pack(side=tk.LEFT, padx=(0, 12))

        bottom_opts = ttk.Frame(opts)
        bottom_opts.pack(fill=tk.X)
        ttk.Label(bottom_opts, text="Model:").pack(side=tk.LEFT, padx=(0, 6))
        models = list(AVAILABLE_MODELS)
        if default_model and default_model not in models:
            models.insert(0, default_model)
        self.model_var = tk.StringVar(value=default_model or models[0])
        ttk.Combobox(
            bottom_opts,
            textvariable=self.model_var,
            values=models,
            state="readonly",
            width=28,
        ).pack(side=tk.LEFT, padx=(0, 18))

        self.save_var = tk.BooleanVar(value=False)
        self.overwrite_var = tk.BooleanVar(value=False)
        self.overwrite_chk = ttk.Checkbutton(
            bottom_opts,
            text="Overwrite existing WAV files",
            variable=self.overwrite_var,
            state=tk.DISABLED,
        )
        ttk.Checkbutton(
            bottom_opts,
            text="Also save WAV files to disk",
            variable=self.save_var,
            command=lambda: self.overwrite_chk.configure(
                state=tk.NORMAL if self.save_var.get() else tk.DISABLED
            ),
        ).pack(side=tk.LEFT, padx=(0, 14))
        self.overwrite_chk.pack(side=tk.LEFT)

        actions = ttk.Frame(outer)
        actions.pack(fill=tk.X)
        ttk.Button(actions, text="Cancel", command=self.on_cancel).pack(side=tk.RIGHT, padx=(8, 0))
        ttk.Button(actions, text="Play Voices", command=self.on_confirm).pack(side=tk.RIGHT)

        root.protocol("WM_DELETE_WINDOW", self.on_cancel)

    def _build_character_column(self, parent, col_idx, who):
        tk = self.tk
        from tkinter import ttk

        frame = ttk.LabelFrame(parent, text=CHARACTER_LABELS.get(who, who.title()), padding=8)
        frame.grid(row=0, column=col_idx, sticky="nsew", padx=(0 if col_idx == 0 else 6, 0))

        list_wrap = ttk.Frame(frame)
        list_wrap.pack(fill=tk.BOTH, expand=True)

        lb = tk.Listbox(list_wrap, selectmode=tk.MULTIPLE, exportselection=False)
        sb = ttk.Scrollbar(list_wrap, orient=tk.VERTICAL, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        for name in self.voice_names:
            lb.insert(tk.END, f"{name} — {ALL_VOICES[name]}")

        self.listboxes[who] = lb
        lb.bind("<<ListboxSelect>>", lambda _e, w=who: self._update_count(w))

        controls = ttk.Frame(frame)
        controls.pack(fill=tk.X, pady=(6, 4))
        count_lbl = ttk.Label(controls, text="Selected: 0")
        count_lbl.pack(side=tk.LEFT)
        self.count_labels[who] = count_lbl

        ttk.Button(controls, text="Clear", width=6, command=lambda w=who: self.clear_voices(w)).pack(side=tk.RIGHT)
        ttk.Button(
            controls,
            text="Recommended",
            width=13,
            command=lambda w=who: self.select_voices(w, CHARACTER_VOICES.get(w, [])),
        ).pack(side=tk.RIGHT, padx=(0, 4))

        style_row = ttk.Frame(frame)
        style_row.pack(fill=tk.X)
        ttk.Label(style_row, text="Style:").pack(side=tk.LEFT, padx=(0, 4))
        style_var = tk.StringVar(value=CHARACTER_STYLES.get(who, ""))
        self.style_vars[who] = style_var
        ttk.Entry(style_row, textvariable=style_var).pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Pre-select the top recommended voice for this character
        default_pick = CHARACTER_VOICES.get(who, [])[:1]
        self.select_voices(who, default_pick)

    def select_voices(self, who, names):
        """Select the specified voice names in a character's listbox."""
        lb = self.listboxes[who]
        lb.selection_clear(0, self.tk.END)
        first_idx = None
        wanted = set(names)
        for idx, name in enumerate(self.voice_names):
            if name in wanted:
                lb.selection_set(idx)
                if first_idx is None:
                    first_idx = idx
        if first_idx is not None:
            lb.see(first_idx)
        self._update_count(who)

    def clear_voices(self, who):
        """Clear all selected voices for a character."""
        self.listboxes[who].selection_clear(0, self.tk.END)
        self._update_count(who)

    def _update_count(self, who):
        count = len(self.listboxes[who].curselection())
        self.count_labels[who].configure(text=f"Selected: {count}")

    def get_selected_voices(self):
        """Return dict mapping each character to its selected voice names."""
        return {
            who: [self.voice_names[i] for i in lb.curselection()]
            for who, lb in self.listboxes.items()
        }

    def on_confirm(self):
        from tkinter import messagebox

        voices_by_char = self.get_selected_voices()
        if not any(voices_by_char.values()):
            messagebox.showwarning(
                "No Voices Selected",
                "Select at least one voice for Milo, Phoebe, or Grandma.",
                parent=self.root,
            )
            return

        self.result = {
            "voices_by_char": voices_by_char,
            "styles_by_char": {who: var.get().strip() for who, var in self.style_vars.items()},
            "line_mode": self.line_mode_var.get(),
            "model": self.model_var.get(),
            "save": self.save_var.get(),
            "overwrite": self.overwrite_var.get(),
        }
        self.root.destroy()

    def on_cancel(self):
        self.result = None
        self.root.destroy()


def open_voice_picker(default_model=MODEL, has_api_key=True):
    """Open the Tkinter voice picker window and return the chosen config or None."""
    import tkinter as tk

    root = tk.Tk()
    dialog = VoicePickerDialog(root, default_model=default_model, has_api_key=has_api_key)
    root.mainloop()
    return dialog.result


def select_lines(script_lines, chars=None, line_ids=None, part=None, all_lines=False):
    """Filter script lines according to character, line ID, part, or mode flags."""
    filtered = [ln for ln in script_lines if not chars or ln[2] in chars]

    if line_ids:
        wanted = set(line_ids)
        return [ln for ln in filtered if ln[1] in wanted]
    if part is not None:
        return [ln for ln in filtered if ln[0] == part]
    if all_lines:
        return filtered

    # Default: one signature line per selected character
    sample_ids = set()
    for who in (chars or DEFAULT_SAMPLE_LINES.keys()):
        sample_ids.update(DEFAULT_SAMPLE_LINES.get(who, []))
    return [ln for ln in filtered if ln[1] in sample_ids]


def parse_args():
    parser = argparse.ArgumentParser(description="Audition Gemini TTS voices on cartoon script lines.")
    parser.add_argument("--list", action="store_true", help="List parsed script lines and available voices, then exit.")
    parser.add_argument("--no-gui", action="store_true", help="Skip the Tkinter voice picker and use CLI/default settings.")
    parser.add_argument("--char", nargs="+", choices=["milo", "phoebe", "grandma"], help="Filter by character(s).")
    parser.add_argument("--lines", nargs="+", help="Specific line IDs to test (e.g. l01 p06).")
    parser.add_argument("--part", type=int, choices=[1, 2], help="Test all lines from part 1 or part 2.")
    parser.add_argument("--all-lines", action="store_true", help="Test all lines from both parts.")
    parser.add_argument("--voices", nargs="+", help="Specific Gemini voice names to audition.")
    parser.add_argument("--all-voices", action="store_true", help="Audition all 30 prebuilt Gemini voices.")
    parser.add_argument("--style", default=None, help="Override style prompt (pass \"\" to disable).")
    parser.add_argument("--model", default=MODEL, help=f"Gemini TTS model (default: {MODEL}).")
    parser.add_argument("--save", action="store_true", help="Also save WAV files to --out (default: play in memory only).")
    parser.add_argument("--no-play", action="store_true", help="Do not play audio (useful with --save).")
    parser.add_argument("--out", default=OUT_DIR, help=f"Output folder when --save is set (default: {OUT_DIR}).")
    parser.add_argument("--overwrite", action="store_true", help="Regenerate existing WAV files when --save is set.")
    return parser.parse_args()


def run_generation(
    api_key,
    chosen_lines,
    voices_by_char,
    styles_by_char,
    model,
    out_dir,
    save=False,
    overwrite=False,
    play=True,
):
    """Synthesize and play (and optionally save) Gemini TTS auditions."""
    out_root = out_dir if os.path.isabs(out_dir) else os.path.join(HERE, out_dir)
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})

    total = 0
    for part_num, key, who, text in chosen_lines:
        voices = voices_by_char.get(who) or CHARACTER_VOICES.get(who, ["Kore"])
        style = styles_by_char.get(who, "")

        for voice_name in voices:
            out_path = os.path.join(out_root, who, f"{key}_{voice_name}.wav")
            if save and os.path.exists(out_path) and not overwrite:
                print(f"[skip] {key} ({who}) [{voice_name}] -> {out_path}")
                with open(out_path, "rb") as f:
                    wav_bytes = f.read()
            else:
                tag = "[gen ]" if save else "[play]"
                print(f"{tag} Part {part_num} {key} ({who}) [{voice_name}]: {text}")
                wav_bytes = synthesize_line(client, model, text, voice_name, style)
                if save:
                    save_wav_file(out_path, wav_bytes)
                total += 1

            if play:
                play_wav_bytes(wav_bytes)
                time.sleep(0.35)

    if save:
        print(f"\nDone. Generated {total} file(s) in {out_root}")
    else:
        print(f"\nDone. Played {total} clip(s) in memory (no files saved).")


def main():
    args = parse_args()
    script_lines = load_script_lines()

    if args.list:
        print_catalog(script_lines)
        return 0

    has_cli_selection = any((args.char, args.lines, args.part is not None, args.all_lines, args.voices, args.all_voices))
    use_gui = not args.no_gui and not has_cli_selection

    api_key = resolve_api_key()
    if use_gui:
        picked = open_voice_picker(default_model=args.model, has_api_key=bool(api_key))
        if picked is None:
            print("Cancelled.")
            return 0
        voices_by_char = picked["voices_by_char"]
        styles_by_char = picked["styles_by_char"]
        active_chars = {who for who, vs in voices_by_char.items() if vs}
        line_mode = picked["line_mode"]
        chosen_lines = select_lines(
            script_lines,
            chars=active_chars,
            part=1 if line_mode == "part1" else (2 if line_mode == "part2" else None),
            all_lines=(line_mode == "all"),
        )
        model = picked["model"]
        save = picked["save"]
        overwrite = picked["overwrite"]
        play = not args.no_play
    else:
        chosen_lines = select_lines(
            script_lines,
            chars=set(args.char) if args.char else None,
            line_ids=args.lines,
            part=args.part,
            all_lines=args.all_lines,
        )
        if args.all_voices:
            voices_by_char = {who: list(ALL_VOICES.keys()) for who in CHARACTER_LABELS}
        elif args.voices:
            voices_by_char = {who: list(args.voices) for who in CHARACTER_LABELS}
        else:
            voices_by_char = CHARACTER_VOICES
        styles_by_char = {
            who: (CHARACTER_STYLES.get(who, "") if args.style is None else args.style)
            for who in CHARACTER_LABELS
        }
        model = args.model
        save = args.save
        overwrite = args.overwrite
        play = not args.no_play

    if not api_key:
        print(
            "Error: No Gemini API key found.\n"
            "Paste your key into API_KEY at the top of test_voices.py "
            "(or set the GEMINI_API_KEY environment variable).",
            file=sys.stderr,
        )
        return 1

    if not chosen_lines:
        print("No matching lines found. Run `python test_voices.py --list` to see valid IDs.", file=sys.stderr)
        return 1

    run_generation(
        api_key=api_key,
        chosen_lines=chosen_lines,
        voices_by_char=voices_by_char,
        styles_by_char=styles_by_char,
        model=model,
        out_dir=args.out,
        save=save,
        overwrite=overwrite,
        play=play,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
