"""Deprecated Italian API of AudioCSV 0.1.

These wrappers keep scripts written for version 0.1 working. They reproduce the
0.1 sound (linear pitch and pan) and will be removed in a future major release.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any

from .config import SonificationConfig
from .data import SonificationData, describe_dataset, describe_position, load_csv
from .export import export_audio, save_config
from .mapping import stereo_position, values_to_frequencies

LEGACY_NAMES = (
    "ConfigurazioneSonificazione",
    "DatiSonori",
    "carica_dati",
    "descrivi_dataset",
    "descrivi_posizione",
    "esporta_audio_wav",
    "salva_configurazione",
    "mappa_valori_in_frequenze",
    "posizione_stereo",
)


def _warn(old: str, new: str) -> None:
    warnings.warn(f"audiocsv.{old} is deprecated; use audiocsv.{new}.", DeprecationWarning, stacklevel=3)


def ConfigurazioneSonificazione(**kwargs: Any) -> SonificationConfig:  # noqa: N802
    """Deprecated: use :meth:`SonificationConfig.legacy`."""
    _warn("ConfigurazioneSonificazione", "SonificationConfig.legacy")
    return SonificationConfig.from_dict(kwargs, legacy_schema=True)


DatiSonori = SonificationData


def carica_dati(nome_file: str, nome_colonna: str, config: SonificationConfig) -> SonificationData:
    """Deprecated: use :func:`audiocsv.load_csv`."""
    _warn("carica_dati", "load_csv")
    return load_csv(nome_file, nome_colonna, config)


def descrivi_dataset(dati: SonificationData) -> str:
    """Deprecated: use :func:`audiocsv.describe_dataset`."""
    _warn("descrivi_dataset", "describe_dataset")
    return describe_dataset(dati)


def descrivi_posizione(dati: SonificationData, posizione: int) -> str:
    """Deprecated: use :func:`audiocsv.describe_position`."""
    _warn("descrivi_posizione", "describe_position")
    return describe_position(dati, posizione)


def esporta_audio_wav(dati: SonificationData, config: SonificationConfig, velocita: int, percorso: Path) -> Path:
    """Deprecated: use :func:`audiocsv.export_audio`."""
    _warn("esporta_audio_wav", "export_audio")
    return export_audio(dati, config, velocita, percorso, fmt="wav")


def salva_configurazione(config: SonificationConfig, dati: SonificationData, velocita: int, percorso: Path) -> Path:
    """Deprecated: use :func:`audiocsv.save_config`."""
    _warn("salva_configurazione", "save_config")
    return save_config(config, dati, velocita, percorso)


def mappa_valori_in_frequenze(
    valori: Any, valore_minimo: float, valore_massimo: float, frequenza_minima: float, frequenza_massima: float
) -> list[float]:
    """Deprecated: use :func:`audiocsv.values_to_frequencies`."""
    _warn("mappa_valori_in_frequenze", "values_to_frequencies")
    return values_to_frequencies(valori, valore_minimo, valore_massimo, frequenza_minima, frequenza_massima, "linear").tolist()


def posizione_stereo(posizione: int, totale: int) -> float:
    """Deprecated: use :func:`audiocsv.stereo_position`."""
    _warn("posizione_stereo", "stereo_position")
    return stereo_position(posizione, totale)
