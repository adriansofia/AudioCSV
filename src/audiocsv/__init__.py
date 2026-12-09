"""AudioCSV: accessible sonification of numeric CSV data.

AudioCSV turns numeric columns of a CSV file into sound: each value becomes a
pitch and each position in the series becomes a place in the stereo field. It
is designed for blind and low-vision users, with an interface driven entirely
by keyboard, mouse and speech, and for anyone who needs reproducible audio
renderings of data.

Quick start::

    from audiocsv import SonificationConfig, load_csv, export_audio

    config = SonificationConfig(reference="mean")
    data = load_csv("measurements.csv", ["temperature"], config, x_column="date")
    export_audio(data, config, speed=3, path="temperature.flac")

The Italian names of AudioCSV 0.1 (``carica_dati``, ``esporta_audio_wav``...)
are still importable from this package and emit a :class:`DeprecationWarning`.
"""

from __future__ import annotations

__version__ = "0.2.3"

from .config import Session, SonificationConfig, load_session, save_session
from .data import Series, SonificationData, describe_dataset, describe_position, load_csv
from .export import export_audio, save_config
from .i18n import get_language, set_language
from .mapping import (
    index_positions,
    normalization_bounds,
    pan_gains,
    positions_from_axis,
    stereo_position,
    values_to_frequencies,
)
from .synthesis import render

__all__ = [
    "__version__",
    "Series",
    "Session",
    "SonificationConfig",
    "SonificationData",
    "describe_dataset",
    "describe_position",
    "export_audio",
    "get_language",
    "index_positions",
    "load_csv",
    "load_session",
    "normalization_bounds",
    "pan_gains",
    "positions_from_axis",
    "render",
    "save_config",
    "save_session",
    "set_language",
    "stereo_position",
    "values_to_frequencies",
]


_LEGACY_NAMES = frozenset(
    {
        "ConfigurazioneSonificazione",
        "DatiSonori",
        "carica_dati",
        "descrivi_dataset",
        "descrivi_posizione",
        "esporta_audio_wav",
        "salva_configurazione",
        "mappa_valori_in_frequenze",
        "posizione_stereo",
    }
)


def __getattr__(name: str) -> object:
    """Serve the deprecated Italian names of AudioCSV 0.1 lazily."""
    if name in _LEGACY_NAMES:
        import importlib

        return getattr(importlib.import_module(f"{__name__}.compat"), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
