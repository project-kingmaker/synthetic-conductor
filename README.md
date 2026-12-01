# Synthetic Conductor

**Agent-first multi-MCP orchestration for deterministic harmony, procedural MIDI arrangement, and automated Ableton Live 12 production.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-Multi--Server-6E56CF)](https://modelcontextprotocol.io/)
[![Ableton Live 12](https://img.shields.io/badge/Ableton-Live%2012-000000?logo=abletonlive&logoColor=white)](https://www.ableton.com/)
[![Dataset](https://img.shields.io/badge/Hugging%20Face-itslenoid%2Fjazz--lowfi-FFD21E?logo=huggingface&logoColor=black)](https://huggingface.co/datasets/itslenoid/jazz-lowfi)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Synthetic Conductor bridges AI agents and Digital Audio Workstations over the **Model Context Protocol (MCP)**. It coordinates two independent MCP servers—**[Time Circle](https://github.com/delta-orchid/time-circle)** for deterministic music theory and **[LivePilot](https://github.com/dreamrec/LivePilot)** for Ableton Live 12 DAW automation—to compose, arrange, perform, and master full tracks end-to-end.

---

## Why It Matters

- **Multi-MCP Orchestration**: Coordinates a Node.js MCP server (`time-circle-mcp`) and a Python MCP server (`LivePilot`) over stdio in a single agentic or batch pipeline.
- **Deterministic + Generative Hybrid**: Pairs deterministic harmonic state (progressions, key transposition, swing, turnarounds) with procedural MIDI voicing (`scripts/midi_gen.py`) and real-time DAW rendering.
- **Production-Scale Automation**: Resumable, fault-tolerant batch runner (`scripts/generate_batch.py`) used to produce the 120-track **[`itslenoid/jazz-lowfi`](https://huggingface.co/datasets/itslenoid/jazz-lowfi)** dataset across all 12 major & minor keys, 5 sub-styles, and 36-bar arrangements.
- **Agent-First Design**: Ships with [`AGENTS.md`](AGENTS.md) runbooks so AI coding agents can inspect Ableton sessions, load instrument presets, and audition tracks autonomously.

---

## Architecture

Each track flows from harmonic state in Time Circle, through procedural MIDI generation, into Ableton Live 12 for real-time audio capture and `ffmpeg` mastering:

```mermaid
flowchart LR
    Agent["AI Agent / CLI User"] --> TC["Time Circle MCP\n(Harmony, Keys, Swing)"]
    TC --> MidiGen["scripts/midi_gen.py\n(Chords, Bass, Drums MIDI)"]
    MidiGen --> LP["LivePilot MCP\n(Ableton Live 12 DAW)"]
    LP --> Capture["LivePilot_Analyzer\n(Real-Time WAV Capture)"]
    Capture --> FFmpeg["ffmpeg\n(Lo-Fi Mastering + 320k MP3 + ID3)"]
    FFmpeg --> Output["output/*.mp3"]
```

---

## Prerequisites

1. **Ableton Live 12** with the **[LivePilot](https://github.com/dreamrec/LivePilot)** Remote Script installed and `LivePilot_Analyzer` placed on the **Master** track for audio capture.
2. **[Time Circle](https://github.com/delta-orchid/time-circle)** (`time-circle-mcp`) built and available via Node.js (`dist/index.js`).
3. **Python 3.10+**
4. **Node.js** (for `time-circle-mcp`)
5. **`ffmpeg` & `ffprobe`** in `PATH` (for MP3 encoding, mastering filters, ID3 tagging, and verification).

---

## Quickstart

### 1. Clone and install Python dependencies

```bash
git clone https://github.com/project-kingmaker/synthetic-conductor.git
cd synthetic-conductor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure local MCP servers

Copy `.mcp.json.example` to `.mcp.json` (and/or `.agents/mcp_config.json` depending on your IDE/agent client) and replace the placeholder paths with your local checkouts of **LivePilot** and **Time Circle**:

```bash
cp .mcp.json.example .mcp.json
```

```json
{
  "mcpServers": {
    "LivePilot": {
      "command": "/path/to/LivePilot/.venv/bin/python",
      "args": ["-m", "mcp_server"],
      "env": {
        "PYTHONPATH": "/path/to/LivePilot"
      }
    },
    "timecircle": {
      "command": "node",
      "args": ["/path/to/time-circle-mcp/dist/index.js"]
    }
  }
}
```

### 3. Set up Ableton Live 12 (via Agent or Manually)

Open Ableton Live 12 and either:
- Ask your AI agent to follow [`AGENTS.md`](AGENTS.md) to inspect your session and load the **Warm Lo-Fi Trio** presets (`Track 0`: Electric Piano / Rhodes, `Track 1`: Muted / Warm Bass, `Track 2`: Dusty / Lo-Fi Drum Kit, `Master`: `LivePilot_Analyzer`), **or**
- Load your own 3 MIDI instruments on Tracks `0`, `1`, and `2` and add `LivePilot_Analyzer` to the Master track.

### 4. Generate Tracks

Preview the catalog without connecting to Ableton or MCP servers:

```bash
python scripts/generate_batch.py --dry-run --limit 5
```

Render a single test track:

```bash
export LIVEPILOT_DIR=/path/to/LivePilot
export TIMECIRCLE_MCP_PATH=/path/to/time-circle-mcp/dist/index.js

python scripts/generate_batch.py --limit 1 --output-dir ./output
```

Run the full resumable 120-track batch (skips existing MP3s > 100 KB; use `--start-index N` to resume from a specific track):

```bash
python scripts/generate_batch.py --output-dir ./output
```

---

## CLI Options (`scripts/generate_batch.py`)

| Flag | Env Var | Default | Description |
|---|---|---|---|
| `--livepilot-dir` | `LIVEPILOT_DIR` | `./LivePilot` | Path to your LivePilot checkout |
| `--livepilot-python` | `LIVEPILOT_PYTHON` | `<livepilot-dir>/.venv/bin/python` | Python interpreter inside LivePilot's venv |
| `--timecircle-mcp` | `TIMECIRCLE_MCP_PATH` | `./time-circle-mcp/dist/index.js` | Path to `time-circle-mcp` entrypoint |
| `--output-dir` | `OUTPUT_DIR` | `./output` | Directory where rendered MP3s are saved |
| `--start-index` | — | `1` | 1-based track index to start/resume from |
| `--limit` | — | `None` | Maximum number of tracks to generate |
| `--bars` | — | `36` | Bars per track (`36` = 3 choruses of 12-bar form) |
| `--seed` | — | `42` | Random seed for catalog generation |
| `--dry-run` | — | `False` | Print selected catalog JSON and exit |

---

## Customizing Styles & Arrangements

- **Harmonic styles & tempos**: Edit `STYLES` in [`scripts/generate_batch.py`](scripts/generate_batch.py) to define new genre matrices, Time Circle presets (`jazz_ii_v_i`, `lofi_chill`, `minor_blues`, `neo_soul`, `bebop_blues`), BPM ranges, and swing ratios.
- **Voicings, basslines & drums**: Edit `parse_chord()` and `generate_arrangement()` in [`scripts/midi_gen.py`](scripts/midi_gen.py) to customize chord extensions, comping rhythms, bass patterns, or GM drum grooves.
- **Mastering chain**: Edit the `-af` filter string in [`scripts/generate_batch.py`](scripts/generate_batch.py) (currently `lowpass=f=11000,acompressor=threshold=-18dB:ratio=2.5:attack=20:release=200`).

---

## Repository Layout

```text
synthetic-conductor/
├── README.md
├── AGENTS.md
├── LICENSE
├── .gitignore
├── .mcp.json.example
├── requirements.txt
└── scripts/
    ├── midi_gen.py
    └── generate_batch.py
```

---

## License

[MIT](LICENSE)
