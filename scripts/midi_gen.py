#!/usr/bin/env python3
"""Generate Lo-Fi Jazz MIDI note lists (chords, bass, drums) from Time Circle chord bars."""

import json
import random

NOTE_MAP = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8,
    "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
}


def parse_chord(symbol: str, octave: int = 4) -> tuple[int, list[int]]:
    """Return (root_midi, chord_voicing_midis) for a chord symbol."""
    if not symbol:
        return 60, [60, 64, 67, 71]
    root_str = symbol[0].upper()
    rest = symbol[1:]
    if rest and rest[0] in ("#", "b"):
        root_str += rest[0]
        rest = rest[1:]
    pc = NOTE_MAP.get(root_str, 0)
    root = 12 * octave + pc

    if "dim" in rest:
        intervals = [0, 3, 6, 9]
    elif "m7b5" in rest or "ø" in rest:
        intervals = [0, 3, 6, 10]
    elif "m" in rest and "maj" not in rest:
        intervals = [0, 3, 7, 10, 14]  # m9 lofi voicing
    elif "maj7" in rest or "M7" in rest:
        intervals = [0, 4, 7, 11, 14]  # maj9
    elif "7" in rest or "9" in rest or "13" in rest:
        intervals = [0, 4, 7, 10, 14]  # dom9
    else:
        intervals = [0, 4, 7, 11]  # maj7

    return root, [root + iv for iv in intervals]


def generate_arrangement(
    bars_chords: list[list[str]],
    total_bars: int = 36,
    seed: int = 1,
) -> dict[str, list[dict]]:
    """Generate chords, bass, and drum MIDI note dicts from Time Circle chord bars."""
    rng = random.Random(seed)
    chords_notes: list[dict] = []
    bass_notes: list[dict] = []
    drum_notes: list[dict] = []

    n_prog = len(bars_chords)
    for bar_idx in range(total_bars):
        slots = bars_chords[bar_idx % n_prog]
        chord_sym = slots[0] if slots else "Dm7"
        root, voicing = parse_chord(chord_sym, octave=4)
        bar_start = bar_idx * 4.0

        # Intro (first 8 bars), main body, Outro (last 8 bars)
        is_intro = bar_idx < 8
        is_outro = bar_idx >= total_bars - 8

        # Chords: lush lofi voicings
        vel = rng.randint(58, 78)
        for p in voicing:
            chords_notes.append({
                "pitch": p,
                "start_time": bar_start + rng.uniform(0.0, 0.03),
                "duration": 3.75 if is_intro or is_outro else 1.8,
                "velocity": vel + rng.randint(-6, 6),
            })
        if not is_intro and not is_outro:
            # Syncopated comping hit on beat 2.0 or 2.5
            hit_beat = rng.choice([2.0, 2.5])
            for p in voicing[:4]:
                chords_notes.append({
                    "pitch": p,
                    "start_time": bar_start + hit_beat,
                    "duration": 1.2,
                    "velocity": vel - 10 + rng.randint(-5, 5),
                })

        # Bass: skip intro/outro, otherwise pocket walking bass
        if not is_intro and not is_outro:
            bass_root = root - 24  # octave 2
            bass_notes.append({
                "pitch": bass_root,
                "start_time": bar_start,
                "duration": 1.5,
                "velocity": rng.randint(78, 92),
            })
            bass_notes.append({
                "pitch": bass_root + 7,
                "start_time": bar_start + 2.0,
                "duration": 0.9,
                "velocity": rng.randint(68, 82),
            })
            bass_notes.append({
                "pitch": bass_root + rng.choice([5, 10, 12]),
                "start_time": bar_start + 3.0,
                "duration": 0.8,
                "velocity": rng.randint(65, 80),
            })

        # Drums: GM drum map (36=Kick, 38=Snare, 42=ClosedHH)
        if not is_outro:
            drum_notes.append({
                "pitch": 36,
                "start_time": bar_start + 0.0,
                "duration": 0.25,
                "velocity": rng.randint(82, 96),
            })
            if not is_intro:
                drum_notes.append({
                    "pitch": 36,
                    "start_time": bar_start + 2.5,
                    "duration": 0.25,
                    "velocity": rng.randint(72, 86),
                })
                drum_notes.append({
                    "pitch": 38,
                    "start_time": bar_start + 1.0,
                    "duration": 0.25,
                    "velocity": rng.randint(75, 90),
                })
                drum_notes.append({
                    "pitch": 38,
                    "start_time": bar_start + 3.0,
                    "duration": 0.25,
                    "velocity": rng.randint(78, 92),
                })
            for step in range(8):
                drum_notes.append({
                    "pitch": 42,
                    "start_time": bar_start + step * 0.5,
                    "duration": 0.2,
                    "velocity": rng.randint(45, 68) if step % 2 == 0 else rng.randint(32, 52),
                })

    return {"chords": chords_notes, "bass": bass_notes, "drums": drum_notes}


if __name__ == "__main__":
    test_bars = [
        ["A7"], ["A7"], ["A7"], ["A7"],
        ["D7"], ["D7"], ["A7"], ["A7"],
        ["E7"], ["D7"], ["A7"], ["E7"],
    ]
    res = generate_arrangement(test_bars, total_bars=36, seed=1)
    print(json.dumps({k: len(v) for k, v in res.items()}))
