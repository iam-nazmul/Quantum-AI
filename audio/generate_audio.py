#!/usr/bin/env python3
"""Generate Bangla narration MP3s from narration.txt with ElevenLabs.

Usage:
    export ELEVENLABS_API_KEY=...        # never commit this
    python3 audio/generate_audio.py               # all parts
    python3 audio/generate_audio.py 01-course1    # only parts whose name starts with this

narration.txt format: "=== <part-name>" starts a part; a line "---" splits a part
into chunks (one API request each). Chunks already generated are skipped, so a
failed run can be resumed. Needs ffmpeg on PATH to join chunks.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

VOICE_ID = os.environ.get("ELEVENLABS_VOICE_ID", "DILxRymqpFvk807E7A8C")
MODEL_ID = os.environ.get("ELEVENLABS_MODEL_ID", "eleven_v4")
LANGUAGE = "bn"
OUTPUT_FORMAT = "mp3_44100_128"

HERE = Path(__file__).resolve().parent
NARRATION = HERE / "narration.txt"
CHUNK_DIR = HERE / "chunks"
OUT_DIR = HERE / "output"


def parse_parts(text):
    parts, name, buf = [], None, []
    for line in text.splitlines():
        if line.startswith("=== "):
            if name:
                parts.append((name, "\n".join(buf)))
            name, buf = line[4:].strip(), []
        else:
            buf.append(line)
    if name:
        parts.append((name, "\n".join(buf)))
    return [(n, [c.strip() for c in body.split("\n---\n") if c.strip()]) for n, body in parts]


def tts(text, api_key, prev_text, next_text):
    body = {
        "text": text,
        "model_id": MODEL_ID,
        "language_code": LANGUAGE,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
    }
    if prev_text:
        body["previous_text"] = prev_text[-500:]
    if next_text:
        body["next_text"] = next_text[:500]
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}?output_format={OUTPUT_FORMAT}",
        data=json.dumps(body).encode("utf-8"),
        headers={"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs error {e.code}: {e.read().decode('utf-8', 'replace')}")


def concat(files, out):
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{f.resolve()}'\n" for f in files), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)],
        check=True,
    )
    lst.unlink()


def main():
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        sys.exit("Set ELEVENLABS_API_KEY first.")
    only = sys.argv[1] if len(sys.argv) > 1 else None
    parts = parse_parts(NARRATION.read_text(encoding="utf-8"))
    CHUNK_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    part_files = []
    for name, chunks in parts:
        out = OUT_DIR / f"{name}.mp3"
        part_files.append(out)
        if only and not name.startswith(only):
            continue
        chunk_files = []
        for i, chunk in enumerate(chunks):
            f = CHUNK_DIR / f"{name}-{i:02d}.mp3"
            chunk_files.append(f)
            if f.exists() and f.stat().st_size > 0:
                print(f"skip  {f.name}")
                continue
            print(f"tts   {f.name} ({len(chunk)} chars)")
            prev = chunks[i - 1] if i > 0 else None
            nxt = chunks[i + 1] if i + 1 < len(chunks) else None
            f.write_bytes(tts(chunk, api_key, prev, nxt))
        concat(chunk_files, out)
        print(f"done  {out.relative_to(HERE.parent)}")

    if all(p.exists() for p in part_files):
        full = OUT_DIR / "quantum-ai-course-series-full.mp3"
        concat(part_files, full)
        print(f"done  {full.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
