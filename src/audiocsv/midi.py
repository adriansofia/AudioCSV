"""Standard MIDI File export without third-party dependencies.

A MIDI file lets users open a sonification in a notation program or a digital
audio workstation, change instruments and tempo, or print it as a score, for
example in Braille music notation. Each sonified column becomes one track on
its own channel, with a General MIDI instrument chosen to match its timbre.
One point is one quarter note; the tempo is set so that a quarter note lasts
exactly one step of the scan. Stereo position is written as a pan controller
(CC 10) before every note.

MIDI notes are equal-tempered semitones, so frequencies are rounded to the
nearest semitone; use the WAV or FLAC export for exact pitches. The 15 melodic
channels are shared by the data series and the optional reference track.
"""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

from .config import SonificationConfig
from .data import SonificationData
from .i18n import AudioCSVError
from .mapping import frequency_to_midi
from .synthesis import step_duration_ms

TICKS_PER_QUARTER = 480
MELODIC_CHANNELS = 15
GENERAL_MIDI_PROGRAM = {"sine": 79, "triangle": 73, "square": 80, "sawtooth": 81}
NOTE_VELOCITY = 100
REFERENCE_VELOCITY = 50
REFERENCE_PROGRAM = 52  # Choir "aahs": a soft sustained pad


def _vlq(value: int) -> bytes:
    """Encode an integer as a MIDI variable-length quantity."""
    buffer = [value & 0x7F]
    value >>= 7
    while value:
        buffer.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(buffer))


def _track(events: list[tuple[int, bytes]]) -> bytes:
    body = b"".join(_vlq(delta) + payload for delta, payload in events)
    body += _vlq(0) + b"\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + body


def _name_event(name: str) -> bytes:
    # Cut at 127 bytes without splitting a multi-byte character (for example an accented letter).
    encoded = name.encode("utf-8")[:127].decode("utf-8", errors="ignore").encode("utf-8")
    return b"\xff\x03" + _vlq(len(encoded)) + encoded


def _channel(index: int) -> int:
    return index + 1 if index >= 9 else index  # skip channel 10 (percussion)


def build_midi(data: SonificationData, config: SonificationConfig, speed: int) -> bytes:
    """Return the bytes of a type-1 Standard MIDI File for the scan."""
    has_reference = data.reference_frequency is not None and config.reference_level > 0
    channels_needed = len(data.series) + int(has_reference)
    if channels_needed > MELODIC_CHANNELS:
        raise AudioCSVError("midi_channel_limit", needed=channels_needed, limit=MELODIC_CHANNELS)
    tempo = max(1, min(0xFFFFFF, step_duration_ms(speed, config) * 1000))
    conductor = [
        (0, _name_event(f"AudioCSV: {data.source.name}")),
        (0, b"\xff\x51\x03" + tempo.to_bytes(3, "big")),
        (0, b"\xff\x58\x04\x04\x02\x18\x08"),
    ]
    tracks = [_track(conductor)]
    pan_values = np.clip(np.round(data.pan * 127), 0, 127).astype(int)

    for index, series in enumerate(data.series):
        channel = _channel(index)
        timbre = config.timbres[index % len(config.timbres)]
        events: list[tuple[int, bytes]] = [
            (0, _name_event(series.name)),
            (0, bytes([0xC0 | channel, GENERAL_MIDI_PROGRAM[timbre]])),
        ]
        finite = np.isfinite(series.frequencies)
        notes = np.zeros(data.n_points, dtype=int)
        notes[finite] = frequency_to_midi(series.frequencies[finite])
        pending = 0
        for position in range(data.n_points):
            if not finite[position]:
                pending += TICKS_PER_QUARTER
                continue
            events.append((pending, bytes([0xB0 | channel, 10, int(pan_values[position])])))
            events.append((0, bytes([0x90 | channel, int(notes[position]), NOTE_VELOCITY])))
            events.append((TICKS_PER_QUARTER, bytes([0x80 | channel, int(notes[position]), 0])))
            pending = 0
        tracks.append(_track(events))

    if has_reference:
        channel = _channel(len(data.series))
        note = int(frequency_to_midi([data.reference_frequency])[0])
        events = [
            (0, _name_event("reference")),
            (0, bytes([0xC0 | channel, REFERENCE_PROGRAM])),
            (0, bytes([0xB0 | channel, 10, 64])),
            (0, bytes([0x90 | channel, note, REFERENCE_VELOCITY])),
            (TICKS_PER_QUARTER * data.n_points, bytes([0x80 | channel, note, 0])),
        ]
        tracks.append(_track(events))

    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), TICKS_PER_QUARTER)
    return header + b"".join(tracks)


def write_midi(data: SonificationData, config: SonificationConfig, speed: int, path: Path) -> Path:
    """Write the scan as a Standard MIDI File and return its path."""
    path.write_bytes(build_midi(data, config, speed))
    return path
