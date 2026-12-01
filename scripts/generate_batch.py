#!/usr/bin/env python3
"""Resumable batch producer for Lo-Fi Jazz tracks using Time Circle MCP, LivePilot MCP, and ffmpeg."""

import argparse
import asyncio
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from midi_gen import generate_arrangement

KEYS_MAJOR = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
KEYS_MINOR = ["Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "Abm", "Am", "Bbm", "Bm"]

STYLES = [
    {"name": "Rainy Rhodes Chill", "presets": ["jazz_ii_v_i", "lofi_chill"], "bpm_range": (65, 75), "swing_range": (58, 64), "minor": False},
    {"name": "Midnight Study Beats", "presets": ["lofi_chill", "neo_soul"], "bpm_range": (72, 84), "swing_range": (56, 62), "minor": False},
    {"name": "Noir Minor Lo-Fi", "presets": ["minor_blues", "lofi_chill"], "bpm_range": (68, 80), "swing_range": (60, 66), "minor": True},
    {"name": "Neo-Soul & Jazz Hop", "presets": ["neo_soul", "jazz_ii_v_i"], "bpm_range": (78, 90), "swing_range": (62, 68), "minor": False},
    {"name": "Reharmonized Tape Loops", "presets": ["jazz_ii_v_i", "bebop_blues"], "bpm_range": (82, 95), "swing_range": (58, 65), "minor": False},
]


def build_catalog(bars: int = 36, seed: int = 42) -> list[dict]:
    """Build the 120-track Lo-Fi Jazz catalog across 5 styles and all 12 keys."""
    rng = random.Random(seed)
    catalog = []
    idx = 1
    for style in STYLES:
        keys = KEYS_MINOR if style["minor"] else KEYS_MAJOR
        for rep in range(2):
            for key in keys:
                bpm = rng.randint(*style["bpm_range"])
                swing_pct = rng.randint(*style["swing_range"])
                preset = style["presets"][rep % len(style["presets"])]
                safe_style = style["name"].lower().replace(" ", "_").replace("&", "and").replace("-", "_")
                safe_key = key.replace("#", "s")
                filename = f"track_{idx:03d}_{safe_style}_{safe_key}_{bpm}bpm.mp3"
                catalog.append({
                    "index": idx,
                    "style": style["name"],
                    "key": key,
                    "preset": preset,
                    "bpm": bpm,
                    "swing_pct": swing_pct,
                    "bars": bars,
                    "filename": filename,
                    "title": f"Lo-Fi Jazz #{idx:03d} - {style['name']} in {key}",
                })
                idx += 1
    return catalog


def validate_runtime(livepilot_dir: Path, livepilot_python: Path, timecircle_mcp: Path) -> None:
    """Verify required external MCP servers and ffmpeg are available before starting."""
    errors = []
    if not livepilot_dir.exists():
        errors.append(f"LivePilot directory not found: {livepilot_dir} (set --livepilot-dir or LIVEPILOT_DIR)")
    if not livepilot_python.exists():
        errors.append(f"LivePilot Python interpreter not found: {livepilot_python} (set --livepilot-python or LIVEPILOT_PYTHON)")
    if not timecircle_mcp.exists():
        errors.append(f"Time Circle MCP entrypoint not found: {timecircle_mcp} (set --timecircle-mcp or TIMECIRCLE_MCP_PATH)")
    if shutil.which("node") is None:
        errors.append("Node.js ('node') not found in PATH")
    if shutil.which("ffmpeg") is None:
        errors.append("ffmpeg not found in PATH")
    if errors:
        raise SystemExit("Configuration error:\n  - " + "\n  - ".join(errors))


async def run_batch(args: argparse.Namespace) -> None:
    """Run the MCP batch generation loop."""
    catalog = build_catalog(bars=args.bars, seed=args.seed)
    selected = [s for s in catalog if s["index"] >= args.start_index]
    if args.limit is not None:
        selected = selected[:args.limit]

    if args.dry_run:
        print(json.dumps(selected, indent=2))
        print(f"Dry run complete: {len(selected)} track(s) selected out of {len(catalog)}.")
        return

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    livepilot_dir = Path(args.livepilot_dir).expanduser().resolve()
    livepilot_python = Path(args.livepilot_python).expanduser().resolve() if args.livepilot_python else (livepilot_dir / ".venv" / "bin" / "python")
    timecircle_mcp = Path(args.timecircle_mcp).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()

    validate_runtime(livepilot_dir, livepilot_python, timecircle_mcp)
    output_dir.mkdir(parents=True, exist_ok=True)

    lp_params = StdioServerParameters(
        command=str(livepilot_python),
        args=["-m", "mcp_server"],
        cwd=str(livepilot_dir),
    )
    tc_params = StdioServerParameters(
        command="node",
        args=[str(timecircle_mcp)],
        cwd=str(timecircle_mcp.parent.parent),
    )

    total = len(catalog)
    async with stdio_client(lp_params) as (lp_read, lp_write), \
               stdio_client(tc_params) as (tc_read, tc_write):
        async with ClientSession(lp_read, lp_write) as lp, \
                   ClientSession(tc_read, tc_write) as tc:
            await lp.initialize()
            await tc.initialize()

            for spec in selected:
                mp3_path = output_dir / spec["filename"]
                if mp3_path.exists() and mp3_path.stat().st_size > 100_000:
                    print(f"[SKIP] {spec['filename']} already exists", flush=True)
                    continue

                print(
                    f"[START] {spec['index']:03d}/{total}: {spec['filename']} "
                    f"({spec['style']} in {spec['key']}, {spec['bpm']} BPM, {spec['bars']} bars)",
                    flush=True,
                )

                # 1. Time Circle progression & groove
                tc_res = await tc.call_tool("timecircle_set_progression", {
                    "key": spec["key"],
                    "preset": spec["preset"],
                })
                await tc.call_tool("timecircle_set_tempo_swing", {
                    "bpm": spec["bpm"],
                    "swing_pct": spec["swing_pct"],
                })
                tc_data = json.loads(tc_res.content[0].text)
                bars_chords = [b["slots"] for b in tc_data["state"]["bars"]]

                # 2. Generate MIDI arrangement notes
                arr = generate_arrangement(bars_chords, total_bars=spec["bars"], seed=spec["index"])
                clip_len = float(spec["bars"] * 4)

                # 3. Set Ableton tempo & populate clips on Tracks 0 (Rhodes), 1 (Bass), 2 (Drums)
                await lp.call_tool("set_tempo", {"tempo": float(spec["bpm"])})
                track_map = [(0, "chords"), (1, "bass"), (2, "drums")]
                for track_idx, stem in track_map:
                    try:
                        await lp.call_tool("call_tool", {
                            "name": "delete_clip",
                            "arguments": {"track_index": track_idx, "clip_index": 0},
                        })
                    except Exception:
                        pass
                    await lp.call_tool("call_tool", {
                        "name": "create_clip",
                        "arguments": {"track_index": track_idx, "clip_index": 0, "length": clip_len},
                    })
                    await lp.call_tool("add_notes", {
                        "track_index": track_idx,
                        "clip_index": 0,
                        "notes": arr[stem],
                    })

                # 4. Fire clips & capture master audio in real time
                duration_sec = int(spec["bars"] * 4 * 60 / spec["bpm"]) + 2
                wav_name = f"lofi_track_{spec['index']:03d}.wav"

                for track_idx, _ in track_map:
                    await lp.call_tool("call_tool", {
                        "name": "fire_clip",
                        "arguments": {"track_index": track_idx, "clip_index": 0},
                    })

                await lp.call_tool("start_playback", {})
                cap_res = await lp.call_tool("call_tool", {
                    "name": "capture_audio",
                    "arguments": {"duration_seconds": duration_sec, "filename": wav_name},
                })
                await lp.call_tool("stop_playback", {})
                cap_data = json.loads(cap_res.content[0].text)
                wav_path = Path(cap_data["file_path"])

                # 5. Encode to 320 kbps MP3 with subtle Lo-Fi warmth (~11kHz lowpass + warm compression)
                cmd = [
                    "ffmpeg", "-y",
                    "-i", str(wav_path),
                    "-af", "lowpass=f=11000,acompressor=threshold=-18dB:ratio=2.5:attack=20:release=200",
                    "-c:a", "libmp3lame",
                    "-b:a", "320k",
                    "-ar", "48000",
                    "-metadata", f"title={spec['title']}",
                    "-metadata", "artist=Lo-Fi Jazz Trio",
                    "-metadata", "album=120 Lo-Fi Jazz Sessions",
                    "-metadata", f"track={spec['index']}/{total}",
                    "-metadata", f"genre={spec['style']}",
                    "-metadata", "date=2026",
                    "-metadata", f"comment=Key: {spec['key']}, BPM: {spec['bpm']}, Swing: {spec['swing_pct']}%",
                    str(mp3_path),
                ]
                res = subprocess.run(cmd, capture_output=True, text=True)
                if res.returncode != 0:
                    raise RuntimeError(f"ffmpeg failed for {spec['filename']}: {res.stderr}")

                try:
                    wav_path.unlink()
                except Exception:
                    pass

                print(f"[DONE]  {spec['index']:03d}/{total}: {mp3_path.name} ({mp3_path.stat().st_size // 1024} KB)", flush=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Lo-Fi Jazz tracks using Time Circle MCP, LivePilot MCP, and ffmpeg."
    )
    parser.add_argument(
        "--livepilot-dir",
        default=os.environ.get("LIVEPILOT_DIR", "./LivePilot"),
        help="Path to LivePilot checkout (env: LIVEPILOT_DIR, default: ./LivePilot)",
    )
    parser.add_argument(
        "--livepilot-python",
        default=os.environ.get("LIVEPILOT_PYTHON", ""),
        help="Path to LivePilot Python binary (env: LIVEPILOT_PYTHON, default: <livepilot-dir>/.venv/bin/python)",
    )
    parser.add_argument(
        "--timecircle-mcp",
        default=os.environ.get("TIMECIRCLE_MCP_PATH", "./time-circle-mcp/dist/index.js"),
        help="Path to time-circle-mcp dist/index.js (env: TIMECIRCLE_MCP_PATH)",
    )
    parser.add_argument(
        "--output-dir",
        default=os.environ.get("OUTPUT_DIR", "./output"),
        help="Directory for rendered MP3 files (env: OUTPUT_DIR, default: ./output)",
    )
    parser.add_argument("--start-index", type=int, default=1, help="1-based track index to resume from (default: 1)")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of tracks to process")
    parser.add_argument("--bars", type=int, default=36, help="Bars per track (default: 36 = 3 choruses of 12-bar form)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for catalog generation (default: 42)")
    parser.add_argument("--dry-run", action="store_true", help="Print track catalog JSON and exit without connecting to MCPs")
    return parser.parse_args()


if __name__ == "__main__":
    asyncio.run(run_batch(parse_args()))
