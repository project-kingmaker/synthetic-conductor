# Agent Guidelines: synthetic-conductor

Welcome to **synthetic-conductor**, an agent-first starter template for generative music production using **[Time Circle](https://github.com/delta-orchid/time-circle)** and **[LivePilot](https://github.com/dreamrec/LivePilot)** over the Model Context Protocol (MCP).

---

## 1. Configured MCP Servers

Local MCP configuration is defined in `.mcp.json` (copied from [`.mcp.json.example`](.mcp.json.example)) or `.agents/mcp_config.json`.

### `timecircle` ([Time Circle](https://github.com/delta-orchid/time-circle))
- **Runtime**: `node <path-to-time-circle-mcp>/dist/index.js`
- **Transport**: Stdio (JSON-RPC 2.0) with optional local WebSocket sync bridge (`ws://127.0.0.1:3847`)
- **Key Tools**:
  - `timecircle_list_presets`, `timecircle_get_state`
  - `timecircle_set_progression`, `timecircle_transpose`, `timecircle_set_bar_chords`, `timecircle_mutate`, `timecircle_turnaround`
  - `timecircle_set_tempo_swing`, `timecircle_set_chords_track`, `timecircle_set_bass_track`, `timecircle_set_drums_track`

### `LivePilot` ([LivePilot](https://github.com/dreamrec/LivePilot))
- **Runtime**: `<path-to-LivePilot>/.venv/bin/python -m mcp_server`
- **Role**: Ableton Live 12 DAW automation — session inspection, browser search & preset loading, MIDI clip creation/population, scene/clip launching, and real-time audio capture (`capture_audio`).

---

## 2. Ableton Live Session Setup

Before generating or recording tracks, inspect the live Ableton session and ensure the **Warm Lo-Fi Trio** (or user-specified instruments) is loaded:

1. Call `get_session_info` on `LivePilot` to inspect existing tracks and tempo.
2. Ensure **3 MIDI tracks** exist (`create_midi_track` if needed) and load presets via `search_browser` + `load_browser_item`:
   - **Track 0 (Chords)**: Electric Piano / Rhodes (e.g., `Electric Piano Daze.adg` under `Sounds` → `Piano & Keys`)
   - **Track 1 (Bass)**: Muted / Warm Bass (e.g., `Saw Pure Muted Bass.adv` under `Sounds` → `Bass`)
   - **Track 2 (Drums)**: Dusty / Lo-Fi Drum Kit (e.g., `Lo-Fi Tech Kit.adg` under `Drums`)
3. Verify `LivePilot_Analyzer` is present on the **Master** track (required by `capture_audio`). If missing, search for it with `search_browser` or ask the user to confirm it is on Master.

---

## 3. Interactive Single-Track Workflow

When asked to compose or audition a single track interactively:

1. **Design Harmony**: Call `timecircle_set_progression` (e.g., `key="Dm"`, `preset="lofi_chill"`) and `timecircle_set_tempo_swing` (`bpm`, `swing_pct`). Optionally refine bars with `timecircle_mutate` or `timecircle_turnaround`.
2. **Generate Arrangement**: Pass `state["bars"]` into `generate_arrangement()` from [`scripts/midi_gen.py`](scripts/midi_gen.py) to produce `chords`, `bass`, and `drums` note lists.
3. **Populate Ableton Clips**:
   - `set_tempo` to the target BPM
   - On tracks `0`, `1`, `2`, `create_clip` (at `clip_index=0`, `length=bars * 4.0`) and `add_notes` for `chords`, `bass`, and `drums`.
4. **Audition & Capture**: `fire_clip` on tracks `0`, `1`, `2`, `start_playback`, and optionally `capture_audio` (`duration_seconds = int(bars * 4 * 60 / bpm) + 2`) followed by `stop_playback`.

---

## 4. Batch Production Workflow

For multi-track batch production, use [`scripts/generate_batch.py`](scripts/generate_batch.py):

1. Preview the catalog first with `--dry-run`:
   ```bash
   python scripts/generate_batch.py --dry-run --limit 5
   ```
2. Run a single-track smoke test before launching a multi-hour capture:
   ```bash
   python scripts/generate_batch.py --limit 1 --output-dir ./output
   ```
3. Launch the full resumable batch (skips existing MP3s > 100 KB):
   ```bash
   python scripts/generate_batch.py --output-dir ./output
   ```
   > **Note**: `capture_audio` records in real time. A 120-track batch at ~90–120s per track takes ~3.5–4 hours. Use `--start-index N` to resume if interrupted.

---

## 5. Output Verification (`ffprobe`)

After batch generation finishes, verify every MP3 in `output/` has valid format, stereo 48 kHz sample rate, non-trivial duration, and ID3 tags:

```bash
python3 -c '
import glob, json, subprocess
files = sorted(glob.glob("output/*.mp3"))
print(f"Total MP3 files: {len(files)}")
durations, bad = [], []
for f in files:
    out = subprocess.check_output(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", f])
    d = json.loads(out)
    dur = float(d["format"]["duration"])
    durations.append(dur)
    sr = int(d["streams"][0]["sample_rate"])
    ch = int(d["streams"][0]["channels"])
    if sr != 48000 or ch != 2 or dur < 60:
        bad.append((f, dur, sr, ch))
if durations:
    print(f"Duration min: {min(durations):.1f}s, max: {max(durations):.1f}s, avg: {sum(durations)/len(durations):.1f}s")
print(f"Bad files: {len(bad)}")
if files:
    out = subprocess.check_output(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", files[0]])
    print("Sample tags:", json.dumps(json.loads(out)["format"].get("tags", {}), indent=2))
'
```
