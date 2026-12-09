"""Pure functions that map data to sound parameters.

This module is the scientific core of AudioCSV. It depends only on NumPy and
has no side effects, so every function can be documented, tested and cited on
its own. The mapping has three independent stages:

1. **Normalisation**: data values are mapped to the unit interval using either
   the minimum and maximum (``"minmax"``) or two percentiles (``"percentile"``),
   which keeps a few outliers from compressing all other values.
2. **Pitch**: the unit interval is mapped to a frequency range on a linear
   scale (equal steps in hertz, the behaviour of AudioCSV 0.1), a logarithmic
   scale (equal steps in musical pitch, which matches human perception), or a
   logarithmic scale quantised to the nearest equal-tempered semitone.
3. **Space**: the position of each point in the series (its index, or the value
   of an explicit horizontal-axis column) is mapped to a stereo pan between 0
   (left) and 1 (right). The pan is turned into channel gains with either a
   linear law (AudioCSV 0.1) or a constant-power law, which keeps the perceived
   loudness constant across the stereo field.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

import numpy as np

PITCH_SCALES: tuple[str, ...] = ("linear", "log", "semitone")
PAN_LAWS: tuple[str, ...] = ("linear", "constant_power")
NORMALIZATIONS: tuple[str, ...] = ("minmax", "percentile")
A4_HZ = 440.0


def _as_float_array(values: Iterable[float] | np.ndarray) -> np.ndarray:
    return np.asarray(list(values) if not isinstance(values, np.ndarray) else values, dtype=float)


# Relative tolerance under which two normalisation bounds count as equal. Double precision
# resolves about 1e-16, so 1e-12 keeps real variation (for example 1.7e9 to 1.7e9 + 1, a
# relative spread of 6e-10 that math.isclose would have hidden) while absorbing rounding.
BOUNDS_REL_TOL = 1e-12


def same_bounds(lower: float, upper: float) -> bool:
    """Return ``True`` when the data range is too narrow to be mapped.

    Examples
    --------
    >>> same_bounds(3.0, 3.0), same_bounds(1.7e9, 1.7e9 + 1)
    (True, False)
    """
    return math.isclose(lower, upper, rel_tol=BOUNDS_REL_TOL, abs_tol=0.0)


def normalization_bounds(
    values: Iterable[float] | np.ndarray,
    method: str = "minmax",
    percentile_low: float = 2.0,
    percentile_high: float = 98.0,
) -> tuple[float, float]:
    """Return the data values mapped to the bottom and top of the pitch range.

    Parameters
    ----------
    values
        Data values; ``NaN`` entries are ignored.
    method
        ``"minmax"`` uses the minimum and maximum. ``"percentile"`` uses the
        ``percentile_low`` and ``percentile_high`` percentiles, so that values
        outside them are clipped to the extremes of the pitch range.

    Returns
    -------
    tuple of float
        ``(lower, upper)`` with ``lower <= upper``.

    Examples
    --------
    >>> normalization_bounds([1, 2, 3, 100])
    (1.0, 100.0)
    >>> normalization_bounds([1, 2, 3, 100], "percentile", 0, 75)
    (1.0, 27.25)
    """
    array = _as_float_array(values)
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        raise ValueError("No finite values to normalise.")
    if method == "minmax":
        return float(finite.min()), float(finite.max())
    if method == "percentile":
        low, high = np.percentile(finite, [percentile_low, percentile_high])
        return float(low), float(high)
    raise ValueError(f"Unknown normalization method: {method!r}")


def unit_interval(values: Iterable[float] | np.ndarray, lower: float, upper: float) -> np.ndarray:
    """Map values to ``[0, 1]`` given the normalisation bounds.

    Values outside ``[lower, upper]`` are clipped; ``NaN`` stays ``NaN``. When the
    bounds coincide every finite value maps to 0.5, the centre of the range.

    Examples
    --------
    >>> unit_interval([0, 5, 10, 20], 0, 10).tolist()
    [0.0, 0.5, 1.0, 1.0]
    """
    array = _as_float_array(values)
    if same_bounds(lower, upper):
        return np.where(np.isnan(array), np.nan, 0.5)
    with np.errstate(over="ignore", invalid="ignore"):
        unit = (array - lower) / (upper - lower)
    return np.clip(unit, 0.0, 1.0)


def quantize_to_semitones(frequencies: Iterable[float] | np.ndarray, reference_hz: float = A4_HZ) -> np.ndarray:
    """Round frequencies to the nearest equal-tempered semitone.

    Examples
    --------
    >>> quantize_to_semitones([450.0, 430.0]).round(2).tolist()
    [440.0, 440.0]
    """
    array = _as_float_array(frequencies)
    with np.errstate(invalid="ignore", divide="ignore"):
        semitones = np.round(12.0 * np.log2(array / reference_hz))
    return reference_hz * np.power(2.0, semitones / 12.0)


def values_to_frequencies(
    values: Iterable[float] | np.ndarray,
    lower: float,
    upper: float,
    f_min: float,
    f_max: float,
    scale: str = "linear",
) -> np.ndarray:
    """Map data values to frequencies in hertz.

    Parameters
    ----------
    values
        Data values. ``NaN`` maps to ``NaN`` (a silent point).
    lower, upper
        Normalisation bounds, see :func:`normalization_bounds`. Values outside
        them are clipped.
    f_min, f_max
        Frequency range in hertz.
    scale
        ``"linear"``: ``f = f_min + (v - lower) * (f_max - f_min) / (upper - lower)``.
        ``"log"``: ``f = f_min * (f_max / f_min) ** u`` with ``u`` in ``[0, 1]``,
        so equal data steps give equal musical intervals.
        ``"semitone"``: like ``"log"`` but rounded to the nearest semitone.

    Notes
    -----
    When ``lower`` and ``upper`` coincide (see :func:`same_bounds`) the centre of the range is used: the arithmetic mean
    of ``f_min`` and ``f_max`` for the linear scale and the geometric mean for
    the logarithmic ones. With ``scale="linear"`` and min-max bounds the result
    is identical to AudioCSV 0.1.

    Examples
    --------
    >>> values_to_frequencies([0, 5, 10], 0, 10, 100, 1100).tolist()
    [100.0, 600.0, 1100.0]
    >>> values_to_frequencies([0, 5, 10], 0, 10, 100, 400, "log").round(6).tolist()
    [100.0, 200.0, 400.0]
    """
    if scale not in PITCH_SCALES:
        raise ValueError(f"Unknown pitch scale: {scale!r}")
    array = _as_float_array(values)
    linear_slope = (f_max - f_min) / (upper - lower) if not same_bounds(lower, upper) else math.inf
    if same_bounds(lower, upper):
        centre = (f_min + f_max) / 2 if scale == "linear" else math.sqrt(f_min * f_max)
        result = np.where(np.isnan(array), np.nan, centre)
    elif scale == "linear" and math.isfinite(linear_slope):
        # Same expression as AudioCSV 0.1, so the legacy preset stays sample-exact.
        clipped = np.clip(array, lower, upper)
        result = f_min + (clipped - lower) * linear_slope
    elif scale == "linear":
        # A range so narrow that the slope overflows: go through the unit interval instead.
        result = f_min + unit_interval(array, lower, upper) * (f_max - f_min)
    else:
        unit = unit_interval(array, lower, upper)
        result = f_min * np.power(f_max / f_min, unit)
    if scale == "semitone":
        result = quantize_to_semitones(result)
    return result


def index_positions(count: int) -> np.ndarray:
    """Return evenly spaced stereo positions for ``count`` points.

    The first point is at 0 (left) and the last at 1 (right). A single point is
    placed in the centre (0.5) so that it is heard in both ears.

    Examples
    --------
    >>> index_positions(3).tolist()
    [0.0, 0.5, 1.0]
    >>> index_positions(1).tolist()
    [0.5]
    """
    if count <= 0:
        return np.zeros(0)
    if count == 1:
        return np.array([0.5])
    return np.arange(count, dtype=float) / (count - 1)


def positions_from_axis(axis_values: Iterable[float] | np.ndarray) -> np.ndarray:
    """Return stereo positions proportional to the values of a horizontal axis.

    Unevenly spaced samples (for example irregular measurement times) are placed
    in the stereo field according to their real distance, not their index.

    Examples
    --------
    >>> positions_from_axis([0, 1, 4]).tolist()
    [0.0, 0.25, 1.0]
    """
    array = _as_float_array(axis_values)
    lower, upper = float(np.nanmin(array)), float(np.nanmax(array))
    return unit_interval(array, lower, upper)


def stereo_position(position: int, total: int) -> float:
    """Return the stereo position of one point given its index (scalar helper)."""
    return 0.5 if total <= 1 else position / (total - 1)


def pan_gains(pan: float | np.ndarray, law: str = "constant_power") -> tuple[np.ndarray, np.ndarray]:
    """Convert stereo positions to left and right channel gains.

    Parameters
    ----------
    pan
        Position(s) between 0 (left) and 1 (right).
    law
        ``"linear"``: ``left = 1 - pan`` and ``right = pan`` (AudioCSV 0.1). The
        total power drops by 3 dB in the centre, which can be mistaken for data.
        ``"constant_power"``: ``left = cos(pan * pi / 2)`` and
        ``right = sin(pan * pi / 2)``, so ``left**2 + right**2 == 1`` everywhere.

    Examples
    --------
    >>> [round(float(g), 4) for g in pan_gains(0.5, "constant_power")]
    [0.7071, 0.7071]
    >>> [float(g) for g in pan_gains(0.5, "linear")]
    [0.5, 0.5]
    """
    array = np.asarray(pan, dtype=float)
    if law == "linear":
        return 1.0 - array, array.copy()
    if law == "constant_power":
        angle = array * (np.pi / 2.0)
        return np.cos(angle), np.sin(angle)
    raise ValueError(f"Unknown pan law: {law!r}")


def frequency_to_midi(frequencies: Iterable[float] | np.ndarray) -> np.ndarray:
    """Return the nearest MIDI note number (0-127) for each frequency.

    Examples
    --------
    >>> frequency_to_midi([440.0, 261.63]).tolist()
    [69, 60]
    """
    array = _as_float_array(frequencies)
    notes = np.round(69.0 + 12.0 * np.log2(array / A4_HZ))
    return np.clip(notes, 0, 127).astype(int)
