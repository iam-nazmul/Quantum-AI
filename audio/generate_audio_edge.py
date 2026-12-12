#!/usr/bin/env python3
"""Generate Bangla narration MP3s from narration.txt with Microsoft Edge TTS (free, no key).

Setup:  python3 -m venv audio/.venv && audio/.venv/bin/pip install edge-tts
Usage:  audio/.venv/bin/python audio/generate_audio_edge.py [part-prefix]

Reuses parse_parts/concat from generate_audio.py. Needs ffmpeg on PATH.
"""
import asyncio
import os
import sys

import edge_tts

from generate_audio import CHUNK_DIR, HERE, NARRATION, OUT_DIR, concat, parse_parts

VOICE = os.environ.get("EDGE_VOICE", "bn-BD-PradeepNeural")
RATE = os.environ.get("EDGE_RATE", "-5%")


async def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    parts = parse_parts(NARRATION.read_text(encoding="utf-8"))
    chunk_dir = CHUNK_DIR / "edge"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    part_files = []
    for name, chunks in parts:
        out = OUT_DIR / f"{name}.mp3"
        part_files.append(out)
        if only and not name.startswith(only):
            continue
        chunk_files = []
        for i, chunk in enumerate(chunks):
            f = chunk_dir / f"{name}-{i:02d}.mp3"
            chunk_files.append(f)
            if f.exists() and f.stat().st_size > 0:
                print(f"skip  {f.name}")
                continue
            print(f"tts   {f.name} ({len(chunk)} chars)")
            for attempt in range(1, 6):
                try:
                    await edge_tts.Communicate(chunk, VOICE, rate=RATE).save(str(f))
                    break
                except edge_tts.exceptions.EdgeTTSException as e:
                    f.unlink(missing_ok=True)
                    if attempt == 5:
                        raise
                    print(f"      retry {attempt} after error: {type(e).__name__}")
                    await asyncio.sleep(5 * attempt)
            await asyncio.sleep(1)
        concat(chunk_files, out)
        print(f"done  {out.relative_to(HERE.parent)}")

    if all(p.exists() for p in part_files):
        full = OUT_DIR / "quantum-ai-course-series-full.mp3"
        concat(part_files, full)
        print(f"done  {full.relative_to(HERE.parent)}")


if __name__ == "__main__":
    asyncio.run(main())
