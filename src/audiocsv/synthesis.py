"""Deterministic audio synthesis with NumPy.

The scan is rendered as a sequence of tones, one per point, each lasting
``base_duration_ms / speed`` milliseconds with a short linear fade at both ends.
Rendering is vectorised and proceeds in blocks of points, so memory use stays
bounded whatever the length of the dataset; the exporters consume the blocks
as they are produced.

With :meth:`SonificationConfig.legacy`, a single column and no reference tone,
the output matches AudioCSV 0.1 to within one least-significant bit (rounding
differences between ``math.sin`` and ``numpy.sin``).
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np

from .config import SonificationConfig
from .data import SonificationData
from .mapping import pan_gains

MAX_HARMONICS = 15
DEFAULT_BLOCK_SAMPLES = 1 << 20
# Gains that keep the band-limited square and sawtooth below 1 despite the Gibbs overshoot.
SQUARE_GAIN = 0.82
SAWTOOTH_GAIN = 0.85


def step_duration_ms(speed: int, config: SonificationConfig) -> int:
    """Duration of one point in milliseconds; speed is clamped to 1-6."""
    return int(config.base_duration_ms / max(1, min(6, int(speed))))


def samples_per_step(speed: int, config: SonificationConfig) -> int:
    """Number of audio samples for one point."""
    return max(1, int(config.sample_rate * step_duration_ms(speed, config) / 1000.0))


def total_samples(data: SonificationData, config: SonificationConfig, speed: int) -> int:
    """Total number of audio frames of a full scan."""
    return data.n_points * samples_per_step(speed, config)


def fade_envelope(length: int, fade_samples: int) -> np.ndarray:
    """Linear fade-in and fade-out envelope, identical to AudioCSV 0.1."""
    envelope = np.ones(length)
    if fade_samples > 0:
        n = np.arange(length, dtype=float)
        envelope = np.where(n < fade_samples, n / fade_samples, envelope)
        tail = n >= length - fade_samples
        envelope = np.where(tail, (length - n - 1) / fade_samples, envelope)
    return envelope


def _edge_fade(index: np.ndarray, length: int, fade_samples: int) -> np.ndarray:
    """Fade envelope of a signal of ``length`` samples, evaluated at ``index``."""
    envelope = np.ones_like(index)
    if fade_samples > 0:
        envelope = np.where(index < fade_samples, index / fade_samples, envelope)
        envelope = np.where(index >= length - fade_samples, (length - index - 1) / fade_samples, envelope)
    return envelope


def _harmonic_series(kind: str) -> list[tuple[int, float]]:
    """Fourier coefficients (harmonic, amplitude) of the band-limited waveforms."""
    if kind == "sine":
        return [(1, 1.0)]
    if kind == "triangle":
        return [(k, (8 / np.pi**2) * (-1) ** ((k - 1) // 2) / k**2) for k in range(1, MAX_HARMONICS + 1, 2)]
    if kind == "square":
        return [(k, SQUARE_GAIN * (4 / np.pi) / k) for k in range(1, MAX_HARMONICS + 1, 2)]
    if kind == "sawtooth":
        return [(k, SAWTOOTH_GAIN * (2 / np.pi) * (-1) ** (k + 1) / k) for k in range(1, MAX_HARMONICS + 1)]
    raise ValueError(f"Unknown timbre: {kind!r}")


def oscillator(frequencies: np.ndarray, sample_index: np.ndarray, sample_rate: int, kind: str = "sine") -> np.ndarray:
    """Render band-limited waveforms.

    Parameters
    ----------
    frequencies
        Array of shape ``(steps, 1)`` (or broadcastable), in hertz.
    sample_index
        Array of shape ``(1, samples)`` with the sample numbers.
    sample_rate
        Sample rate in hertz.
    kind
        ``"sine"``, ``"triangle"``, ``"square"`` or ``"sawtooth"``. Harmonics at
        or above the Nyquist frequency are omitted to avoid aliasing.

    Returns
    -------
    numpy.ndarray
        Waveform with peak amplitude at most about 1.
    """
    phase_unit = 2.0 * np.pi * frequencies * sample_index / sample_rate
    if kind == "sine":
        return np.sin(phase_unit)
    nyquist = sample_rate / 2.0
    output = np.zeros(np.broadcast(frequencies, sample_index).shape)
    for harmonic, amplitude in _harmonic_series(kind):
        audible = (frequencies * harmonic) < nyquist
        output += np.where(audible, amplitude * np.sin(harmonic * phase_unit), 0.0)
    return output


def iter_blocks(
    data: SonificationData,
    config: SonificationConfig,
    speed: int,
    max_block_samples: int = DEFAULT_BLOCK_SAMPLES,
) -> Iterator[np.ndarray]:
    """Yield the scan as float blocks of shape ``(frames, 2)`` in ``[-1, 1]``.

    The volume is not applied here; see :func:`to_pcm16`.
    """
    config.validate()
    length = samples_per_step(speed, config)
    fade = min(int(config.sample_rate * config.fade_ms / 1000.0), length // 2)
    envelope = fade_envelope(length, fade)[None, :]
    sample_index = np.arange(length, dtype=float)[None, :]
    steps_per_block = max(1, max_block_samples // length)
    n_series = len(data.series)
    has_reference = data.reference_frequency is not None and config.reference_level > 0
    data_share = 1.0 - config.reference_level if has_reference else 1.0
    total = total_samples(data, config, speed)
    ref_left, ref_right = pan_gains(0.5, config.pan_law)

    for start in range(0, data.n_points, steps_per_block):
        stop = min(start + steps_per_block, data.n_points)
        left_gain, right_gain = pan_gains(data.pan[start:stop], config.pan_law)
        mono_left = np.zeros((stop - start, length))
        mono_right = np.zeros((stop - start, length))
        for index, series in enumerate(data.series):
            kind = config.timbres[index % len(config.timbres)]
            freqs = series.frequencies[start:stop, None]
            silent = np.isnan(freqs)
            wave = oscillator(np.where(silent, 0.0, freqs), sample_index, config.sample_rate, kind)
            wave = np.where(silent, 0.0, wave) * envelope
            if n_series == 1 and not has_reference:
                mono_left += left_gain[:, None] * wave
                mono_right += right_gain[:, None] * wave
            else:
                mono_left += (data_share / n_series) * left_gain[:, None] * wave
                mono_right += (data_share / n_series) * right_gain[:, None] * wave
        left = mono_left.reshape(-1)
        right = mono_right.reshape(-1)
        if has_reference:
            global_index = np.arange(start * length, stop * length, dtype=float)
            drone = np.sin(2.0 * np.pi * float(data.reference_frequency) * global_index / config.sample_rate)
            drone *= _edge_fade(global_index, total, fade)
            left = left + config.reference_level * float(ref_left) * drone
            right = right + config.reference_level * float(ref_right) * drone
        yield np.stack([left, right], axis=1)


def render(data: SonificationData, config: SonificationConfig, speed: int) -> np.ndarray:
    """Render the whole scan in memory as a float array of shape ``(frames, 2)``."""
    return np.concatenate(list(iter_blocks(data, config, speed)), axis=0)


def to_pcm16(block: np.ndarray, config: SonificationConfig) -> np.ndarray:
    """Scale a float block by the volume and convert it to 16-bit integers.

    Values are limited to ``[-1, 1]`` first, a safeguard for extreme settings
    (for example a square wave above 14.7 kHz, where only its fundamental is
    left). Truncation towards zero matches AudioCSV 0.1.
    """
    amplitude = int(32767 * min(config.volume, 1.0))
    return np.trunc(amplitude * np.clip(block, -1.0, 1.0)).astype("<i2")
