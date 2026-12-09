import math

import numpy as np
import pytest

from audiocsv.mapping import (
    frequency_to_midi,
    index_positions,
    normalization_bounds,
    pan_gains,
    positions_from_axis,
    quantize_to_semitones,
    stereo_position,
    unit_interval,
    values_to_frequencies,
)


def test_linear_mapping_matches_version_0_1():
    assert values_to_frequencies([0, 5, 10], 0, 10, 100, 1100).tolist() == [100, 600, 1100]


def test_constant_values_use_centre_of_range():
    assert values_to_frequencies([3, 3, 3], 3, 3, 100, 1100).tolist() == [600, 600, 600]
    log_centre = values_to_frequencies([3, 3], 3, 3, 100, 400, "log")
    assert np.allclose(log_centre, 200.0)


def test_log_scale_gives_equal_musical_intervals():
    freqs = values_to_frequencies([0, 1, 2, 3], 0, 3, 110, 880, "log")
    ratios = freqs[1:] / freqs[:-1]
    assert np.allclose(ratios, 2.0)


def test_semitone_scale_is_quantised():
    freqs = values_to_frequencies(np.linspace(0, 1, 50), 0, 1, 200, 2000, "semitone")
    semitones = 12 * np.log2(freqs / 440.0)
    assert np.allclose(semitones, np.round(semitones))


def test_missing_values_stay_missing():
    freqs = values_to_frequencies([0, np.nan, 10], 0, 10, 100, 1100, "log")
    assert np.isnan(freqs[1]) and not np.isnan(freqs[0])


def test_values_outside_bounds_are_clipped():
    freqs = values_to_frequencies([-5, 15], 0, 10, 100, 1100)
    assert freqs.tolist() == [100, 1100]


def test_percentile_bounds_resist_outliers():
    values = list(range(100)) + [10_000]
    low, high = normalization_bounds(values, "percentile", 5, 95)
    assert high < 200
    assert normalization_bounds(values) == (0.0, 10_000.0)


def test_normalization_rejects_unknown_method_and_empty_data():
    with pytest.raises(ValueError):
        normalization_bounds([1, 2], "zscore")
    with pytest.raises(ValueError):
        normalization_bounds([np.nan])


def test_unknown_pitch_scale_is_rejected():
    with pytest.raises(ValueError):
        values_to_frequencies([1], 0, 1, 100, 200, "mel")


def test_unit_interval_constant_bounds():
    assert unit_interval([1, np.nan], 1, 1)[0] == 0.5


def test_index_positions():
    assert index_positions(5).tolist() == [0, 0.25, 0.5, 0.75, 1]
    assert index_positions(1).tolist() == [0.5]
    assert index_positions(0).size == 0


def test_single_point_is_centred():
    assert stereo_position(0, 1) == 0.5
    assert stereo_position(4, 5) == 1.0


def test_positions_from_irregular_axis():
    assert positions_from_axis([0, 1, 4]).tolist() == [0.0, 0.25, 1.0]


def test_constant_power_pan_keeps_power_constant():
    pan = np.linspace(0, 1, 11)
    left, right = pan_gains(pan, "constant_power")
    assert np.allclose(left**2 + right**2, 1.0)
    assert math.isclose(float(left[0]), 1.0) and math.isclose(float(right[-1]), 1.0)


def test_linear_pan_drops_power_in_centre():
    left, right = pan_gains(0.5, "linear")
    assert math.isclose(float(left**2 + right**2), 0.5)


def test_unknown_pan_law_is_rejected():
    with pytest.raises(ValueError):
        pan_gains(0.5, "sine")


def test_frequency_to_midi_and_semitone_rounding():
    assert frequency_to_midi([440.0, 261.63, 1e6, 1.0]).tolist() == [69, 60, 127, 0]
    assert np.allclose(quantize_to_semitones([452.0]), 440.0)
