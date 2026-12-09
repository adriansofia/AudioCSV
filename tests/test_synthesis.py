import math

import numpy as np
import pytest

from audiocsv.config import SonificationConfig
from audiocsv.data import load_csv
from audiocsv.synthesis import (
    fade_envelope,
    iter_blocks,
    oscillator,
    render,
    samples_per_step,
    step_duration_ms,
    to_pcm16,
)


def reference_0_1(frequencies, config, speed):
    """Literal re-implementation of the AudioCSV 0.1 WAV loop (pure Python)."""
    sample_rate = config.sample_rate
    duration = int(config.base_duration_ms / max(1, min(6, speed))) / 1000.0
    length = max(1, int(sample_rate * duration))
    amplitude = int(32767 * min(config.volume, 1.0))
    fade_samples = min(int(sample_rate * 0.01), length // 2)
    out = []
    total = len(frequencies)
    for position, frequency in enumerate(frequencies):
        pan = 0.0 if total <= 1 else position / (total - 1)
        for n in range(length):
            fade = 1.0
            if n < fade_samples:
                fade = n / fade_samples
            elif n >= length - fade_samples:
                fade = (length - n - 1) / fade_samples
            sample = math.sin(2.0 * math.pi * frequency * n / sample_rate)
            out.append((int(amplitude * (1.0 - pan) * fade * sample), int(amplitude * pan * fade * sample)))
    return np.array(out, dtype="<i2")


def test_legacy_preset_reproduces_version_0_1(csv_file):
    config = SonificationConfig.legacy(base_duration_ms=60)
    data = load_csv(csv_file("v\n10\n20\n15\n30\n25\n"), "v", config)
    expected = reference_0_1(data.primary.frequencies.tolist(), config, 2)
    produced = to_pcm16(render(data, config, 2), config)
    assert produced.shape == expected.shape
    assert np.abs(produced.astype(int) - expected).max() <= 1


def test_blocks_do_not_change_the_result(csv_file):
    config = SonificationConfig(base_duration_ms=40, reference="mean")
    data = load_csv(csv_file("a,b\n" + "\n".join(f"{i},{(i * 7) % 5}" for i in range(23)) + "\n"), ["a", "b"], config)
    whole = render(data, config, 1)
    pieces = np.concatenate(list(iter_blocks(data, config, 1, max_block_samples=500)))
    assert np.array_equal(whole, pieces)


def test_rendering_is_deterministic(csv_file):
    config = SonificationConfig(base_duration_ms=30)
    data = load_csv(csv_file("v\n1\n5\n2\n"), "v", config)
    assert np.array_equal(render(data, config, 3), render(data, config, 3))


@pytest.mark.parametrize("kind", ["sine", "triangle", "square", "sawtooth"])
def test_waveforms_are_bounded_and_periodic(kind):
    sample_rate = 44100
    n = np.arange(sample_rate // 10, dtype=float)[None, :]
    wave = oscillator(np.array([[441.0]]), n, sample_rate, kind)[0]
    assert np.max(np.abs(wave)) <= 1.0
    assert np.allclose(wave[:100], wave[100:200], atol=1e-9)  # 441 Hz has a 100-sample period


def test_harmonics_above_nyquist_are_removed():
    n = np.arange(2048, dtype=float)[None, :]
    wave = oscillator(np.array([[15000.0]]), n, 44100, "square")[0]
    spectrum = np.abs(np.fft.rfft(wave * np.hanning(wave.size)))
    peak_bin = np.argmax(spectrum)
    assert peak_bin == pytest.approx(15000 / 44100 * 2048, abs=2)


def test_missing_value_is_silent(csv_file):
    config = SonificationConfig(base_duration_ms=50)
    data = load_csv(csv_file("a,b\n1,1\n,2\n3,3\n"), ["a", "b"], config)
    data.series = data.series[:1]
    audio = render(data, config, 1)
    step = samples_per_step(1, config)
    assert np.all(audio[step : 2 * step] == 0)
    assert np.any(audio[:step] != 0)


def test_mix_never_clips(csv_file):
    config = SonificationConfig(base_duration_ms=50, reference="zero", reference_level=0.5)
    data = load_csv(csv_file("a,b,c,d\n1,2,3,4\n4,3,2,1\n"), ["a", "b", "c", "d"], config)
    assert np.max(np.abs(render(data, config, 1))) <= 1.0


def test_reference_tone_is_added_at_its_frequency(csv_file):
    path = csv_file("v\n1\n2\n3\n")
    plain = SonificationConfig(base_duration_ms=200)
    with_ref = SonificationConfig(base_duration_ms=200, reference="mean", reference_level=0.2)
    data = load_csv(path, "v", with_ref)
    difference = render(data, with_ref, 1) - 0.8 * render(load_csv(path, "v", plain), plain, 1)
    spectrum = np.abs(np.fft.rfft(difference[:, 0]))
    peak_hz = np.argmax(spectrum) * with_ref.sample_rate / difference.shape[0]
    assert peak_hz == pytest.approx(data.reference_frequency, abs=3)


def test_constant_power_is_louder_in_the_centre_than_linear(csv_file):
    path = csv_file("v\n1\n1\n1\n")
    rms = {}
    for law in ("linear", "constant_power"):
        config = SonificationConfig(pan_law=law, base_duration_ms=100)
        audio = render(load_csv(path, "v", config), config, 1)
        step = samples_per_step(1, config)
        centre = audio[step : 2 * step]
        rms[law] = np.sqrt(np.mean(centre**2) * 2)
    assert rms["constant_power"] / rms["linear"] == pytest.approx(math.sqrt(2), rel=1e-3)


def test_timing_helpers():
    config = SonificationConfig()
    assert step_duration_ms(1, config) == 1200 and step_duration_ms(6, config) == 200
    assert step_duration_ms(99, config) == 200 and step_duration_ms(0, config) == 1200
    assert samples_per_step(3, config) == 17640
    assert fade_envelope(4, 0).tolist() == [1, 1, 1, 1]


def test_legacy_single_point_matches_original_left_channel(csv_file):
    path = csv_file("v\n10\n")
    legacy = SonificationConfig.legacy()
    data = load_csv(path, "v", legacy)
    pcm = to_pcm16(render(data, legacy, 3), legacy)
    expected = reference_0_1([2600.0], legacy, 3)
    assert np.array_equal(pcm, expected)
    assert np.any(pcm[:, 0]) and not np.any(pcm[:, 1])
    assert load_csv(path, "v").pan.tolist() == [0.5]
