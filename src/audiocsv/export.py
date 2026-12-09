"""Exporting a sonification to audio and MIDI files.

The format is chosen from the file extension:

* ``.wav``: 16-bit stereo PCM, written with the standard library. The format
  cannot exceed 4 GB (about 6.7 hours of stereo audio at 44.1 kHz), so the size
  is checked before anything is written.
* ``.flac``: lossless and without the 4 GB limit; requires the optional
  package ``soundfile`` (``pip install "audiocsv[flac]"``).
* ``.mid`` / ``.midi``: a Standard MIDI File, see :mod:`audiocsv.midi`.

All exports are deterministic: the same data and settings give byte-identical
files, which makes them suitable for archiving and for regression tests.
"""

from __future__ import annotations

import wave
from pathlib import Path

from .config import Session, SonificationConfig, save_session
from .data import SonificationData
from .i18n import AudioCSVError, tr
from .midi import write_midi
from .synthesis import iter_blocks, to_pcm16, total_samples

AUDIO_FORMATS: tuple[str, ...] = (".wav", ".flac", ".mid", ".midi")
WAV_HEADER_BYTES = 44
WAV_LIMIT_BYTES = 0xFFFFFFFF


def estimate_wav_bytes(data: SonificationData, config: SonificationConfig, speed: int) -> int:
    """Size in bytes of the WAV file that :func:`export_audio` would write."""
    return WAV_HEADER_BYTES + total_samples(data, config, speed) * 2 * 2


def _write_wav(data: SonificationData, config: SonificationConfig, speed: int, path: Path) -> None:
    size = estimate_wav_bytes(data, config, speed)
    if size > WAV_LIMIT_BYTES:
        raise AudioCSVError("wav_too_large", size=size / 1e9)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(config.sample_rate)
        for block in iter_blocks(data, config, speed):
            handle.writeframesraw(to_pcm16(block, config).tobytes())


def _write_flac(data: SonificationData, config: SonificationConfig, speed: int, path: Path) -> None:
    try:
        import soundfile
    except ImportError as exc:
        raise ImportError(tr("flac_requires_soundfile")) from exc
    with soundfile.SoundFile(
        str(path), "w", samplerate=config.sample_rate, channels=2, subtype="PCM_16", format="FLAC"
    ) as handle:
        for block in iter_blocks(data, config, speed):
            handle.write(to_pcm16(block, config))


def export_audio(
    data: SonificationData,
    config: SonificationConfig,
    speed: int,
    path: str | Path,
    fmt: str | None = None,
) -> Path:
    """Export the full scan and return the absolute path written.

    Parameters
    ----------
    data
        Output of :func:`audiocsv.data.load_csv`.
    config
        Sound parameters.
    speed
        Scan speed from 1 (slowest) to 6.
    path
        Output file. If its extension is not a supported format and ``fmt`` is
        not given, ``.wav`` is used, as in AudioCSV 0.1.
    fmt
        Optional explicit format: ``"wav"``, ``"flac"`` or ``"mid"``.

    Raises
    ------
    ValueError
        If the format is unknown or a WAV file would exceed 4 GB.
    ImportError
        If FLAC is requested and ``soundfile`` is not installed.
    """
    config.validate()
    if not 1 <= int(speed) <= 6:
        raise AudioCSVError("speed_range")
    target = Path(path).expanduser().resolve()
    if fmt is not None:
        suffix = "." + fmt.lower().lstrip(".")
        if suffix not in AUDIO_FORMATS:
            raise AudioCSVError("unsupported_format", suffix=suffix)
        target = target.with_suffix(suffix)
    elif target.suffix.lower() not in AUDIO_FORMATS:
        target = target.with_suffix(".wav")
    suffix = target.suffix.lower()
    target.parent.mkdir(parents=True, exist_ok=True)
    if suffix == ".wav":
        _write_wav(data, config, int(speed), target)
    elif suffix == ".flac":
        _write_flac(data, config, int(speed), target)
    else:
        write_midi(data, config, int(speed), target)
    return target


def default_output_path(data: SonificationData, suffix: str = ".wav") -> Path:
    """Default export path next to the CSV file."""
    names = "_".join(series.name for series in data.series)
    return data.source.with_name(f"{data.source.stem}_{names}_sonification{suffix}")


def default_session_path(data: SonificationData) -> Path:
    """Default session path next to the CSV file."""
    names = "_".join(series.name for series in data.series)
    return data.source.with_name(f"{data.source.stem}_{names}_audiocsv_config.json")


def session_for(data: SonificationData, config: SonificationConfig, speed: int) -> Session:
    """Build the :class:`~audiocsv.config.Session` that reproduces ``data``."""
    return Session(
        file=str(data.source),
        columns=[series.name for series in data.series],
        x_column=data.x_name,
        speed=int(speed),
        config=config,
        sep=data.sep,
        decimal=data.decimal,
        sort_by_x=data.sort_by_x,
        encoding=data.encoding,
        date_order=data.date_order or "auto",
    )


def save_config(config: SonificationConfig, data: SonificationData, speed: int, path: str | Path) -> Path:
    """Save the session that reproduces this sonification and return its path."""
    return save_session(session_for(data, config, speed), path)
