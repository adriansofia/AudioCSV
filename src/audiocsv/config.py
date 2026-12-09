"""Sonification settings and saved sessions.

:class:`SonificationConfig` holds every parameter that changes the sound.
:class:`Session` adds what is needed to reproduce a sonification exactly: the
CSV file, the columns and the scan speed. Sessions are stored as JSON.

Session files written by AudioCSV 0.1 (Italian keys, ``"versione": 2``) are
still accepted. Because 0.1 used a linear pitch scale and a linear pan law, a
legacy file is loaded with those settings so that it keeps sounding the same.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from .i18n import AudioCSVError, tr
from .mapping import NORMALIZATIONS, PAN_LAWS, PITCH_SCALES

TIMBRES: tuple[str, ...] = ("sine", "triangle", "square", "sawtooth")
REFERENCE_KEYWORDS: tuple[str, ...] = ("mean", "median", "zero")
AUTO_CONFIG_NAME = "audiocsv_config.json"
LEGACY_AUTO_CONFIG_NAME = "sonificatore_config.json"
SESSION_SCHEMA_VERSION = 5

Reference = str | float | None

_LEGACY_CONFIG_KEYS = {
    "frequenza_minima": "f_min",
    "frequenza_massima": "f_max",
    "volume": "volume",
    "canali_pygame": "pygame_channels",
    "larghezza_finestra": "window_width",
    "altezza_finestra": "window_height",
    "fullscreen": "fullscreen",
    "sample_rate_export": "sample_rate",
    "durata_base_ms": "base_duration_ms",
}


@dataclass
class SonificationConfig:
    """Parameters of a sonification.

    The defaults reflect current auditory-display practice: logarithmic pitch
    and constant-power panning. :meth:`legacy` returns the settings of
    AudioCSV 0.1 (linear pitch, linear panning), which reproduce its output.

    Attributes
    ----------
    f_min, f_max
        Frequency range in hertz.
    volume
        Peak amplitude, from 0 (excluded) to 1.
    pitch_scale
        ``"linear"``, ``"log"`` or ``"semitone"``; see
        :func:`audiocsv.mapping.values_to_frequencies`.
    pan_law
        ``"linear"`` or ``"constant_power"``; see :func:`audiocsv.mapping.pan_gains`.
    normalization
        ``"minmax"`` or ``"percentile"``; see
        :func:`audiocsv.mapping.normalization_bounds`.
    percentile_low, percentile_high
        Percentiles used when ``normalization == "percentile"``.
    timbres
        Waveforms assigned in turn to the sonified columns, so that several
        series played together can be told apart.
    reference
        Optional reference tone played softly under the data: ``"mean"``,
        ``"median"``, ``"zero"`` or a number in the units of the first column.
        It works like a horizontal grid line in a chart.
    reference_level
        Share of the mix given to the reference tone (0 to 0.5).
    sample_rate
        Sample rate of exported audio in hertz.
    base_duration_ms
        Duration of one point at speed 1; speed ``s`` divides it by ``s``.
    fade_ms
        Fade-in and fade-out applied to every tone to avoid clicks.
    pygame_channels, window_width, window_height, fullscreen
        Settings of the interactive window.
    legacy_single_point_left
        Place a single point with no explicit axis at the left, as in 0.1.
    keep_gaps
        Keep rows without any value between the first and the last value, so that
        gaps are heard as silence. AudioCSV 0.1 removed them (``False``).
    """

    f_min: float = 100.0
    f_max: float = 5100.0
    volume: float = 0.20
    pitch_scale: str = "log"
    pan_law: str = "constant_power"
    normalization: str = "minmax"
    percentile_low: float = 2.0
    percentile_high: float = 98.0
    timbres: tuple[str, ...] = field(default_factory=lambda: TIMBRES)
    reference: Reference = None
    reference_level: float = 0.2
    sample_rate: int = 44100
    base_duration_ms: int = 1200
    fade_ms: float = 10.0
    pygame_channels: int = 32
    window_width: int = 700
    window_height: int = 140
    fullscreen: bool = True
    legacy_single_point_left: bool = False
    keep_gaps: bool = True

    @classmethod
    def legacy(cls, **overrides: Any) -> SonificationConfig:
        """Return the settings of AudioCSV 0.1, optionally overridden."""
        base = {"pitch_scale": "linear", "pan_law": "linear", "legacy_single_point_left": True, "keep_gaps": False}
        base.update(overrides)
        return cls(**base)

    def validate(self) -> None:
        """Raise :class:`ValueError` with a translated message if a value is invalid."""
        self._validate_types()
        for name in (
            "f_min",
            "f_max",
            "sample_rate",
            "base_duration_ms",
            "fade_ms",
            "pygame_channels",
            "window_width",
            "window_height",
        ):
            if not math.isfinite(getattr(self, name)):
                raise AudioCSVError("cfg_not_finite", field=name)
        if self.f_min <= 0 or self.f_max <= 0:
            raise AudioCSVError("cfg_freq_positive")
        if self.f_min >= self.f_max:
            raise AudioCSVError("cfg_freq_order")
        if self.sample_rate < 8000:
            raise AudioCSVError("cfg_sample_rate")
        if self.f_max >= self.sample_rate / 2:
            raise AudioCSVError("cfg_freq_nyquist", limit=self.sample_rate // 2)
        if not 0 < self.volume <= 1:
            raise AudioCSVError("cfg_volume")
        if self.pygame_channels < 1:
            raise AudioCSVError("cfg_channels")
        if self.base_duration_ms <= 0:
            raise AudioCSVError("cfg_duration")
        if self.fade_ms < 0:
            raise AudioCSVError("cfg_fade")
        for name, allowed in (
            ("pitch_scale", PITCH_SCALES),
            ("pan_law", PAN_LAWS),
            ("normalization", NORMALIZATIONS),
        ):
            value = getattr(self, name)
            if value not in allowed:
                raise AudioCSVError("cfg_choice", value=value, field=name, allowed=", ".join(allowed))
        if not 0 <= self.percentile_low < self.percentile_high <= 100:
            raise AudioCSVError("cfg_percentiles")
        if not self.timbres:
            raise AudioCSVError("cfg_timbres")
        for timbre in self.timbres:
            if timbre not in TIMBRES:
                raise AudioCSVError("cfg_choice", value=timbre, field="timbres", allowed=", ".join(TIMBRES))
        if self.reference is not None:
            if isinstance(self.reference, str):
                if self.reference not in REFERENCE_KEYWORDS:
                    raise AudioCSVError("cfg_reference")
            elif not math.isfinite(float(self.reference)):
                raise AudioCSVError("cfg_reference")
        if not 0 <= self.reference_level <= 0.5:
            raise AudioCSVError("cfg_reference_level")

    def _validate_types(self) -> None:
        # Session files are edited by hand: report the parameter, not a Python type error.
        numbers = ("f_min", "f_max", "volume", "percentile_low", "percentile_high", "reference_level", "fade_ms")
        integers = ("sample_rate", "base_duration_ms", "pygame_channels", "window_width", "window_height")
        for name in numbers + integers:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise AudioCSVError("cfg_type_number", field=name, value=value)
            if name in integers and isinstance(value, float):
                if not value.is_integer():
                    raise AudioCSVError("cfg_type_integer", field=name, value=value)
                setattr(self, name, int(value))
        for name in ("pitch_scale", "pan_law", "normalization"):
            if not isinstance(getattr(self, name), str):
                raise AudioCSVError("cfg_type_text", field=name, value=getattr(self, name))
        for name in ("fullscreen", "legacy_single_point_left", "keep_gaps"):
            if not isinstance(getattr(self, name), bool):
                raise AudioCSVError("cfg_type_bool", field=name, value=getattr(self, name))
        if isinstance(self.timbres, str) or not all(isinstance(t, str) for t in self.timbres):
            raise AudioCSVError("cfg_type_text", field="timbres", value=self.timbres)
        if self.reference is not None and (isinstance(self.reference, bool) or not isinstance(self.reference, (str, int, float))):
            raise AudioCSVError("cfg_reference")

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable dictionary."""
        data = asdict(self)
        data["timbres"] = list(self.timbres)
        return data

    @classmethod
    def from_dict(
        cls, data: dict[str, Any], *, legacy_schema: bool = False, base: SonificationConfig | None = None
    ) -> SonificationConfig:
        """Build a configuration from a dictionary, ignoring unknown keys.

        Parameters
        ----------
        data
            Values to apply. Italian keys from AudioCSV 0.1 are translated.
        legacy_schema
            Start from :meth:`legacy` instead of the current defaults.
        base
            Configuration to start from; overrides ``legacy_schema``.
        """
        start = base if base is not None else (cls.legacy() if legacy_schema else cls())
        values = start.to_dict()
        known = {f.name for f in fields(cls)}
        for key, value in data.items():
            key = _LEGACY_CONFIG_KEYS.get(key, key)
            if key in known:
                values[key] = value
        timbres = values["timbres"]
        values["timbres"] = tuple(timbres) if isinstance(timbres, (list, tuple)) else timbres
        return cls(**values)


def parse_reference(text: str | float | None) -> Reference:
    """Parse a reference given on the command line or in JSON.

    Examples
    --------
    >>> parse_reference("mean"), parse_reference("2.5"), parse_reference("none")
    ('mean', 2.5, None)
    """
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    cleaned = text.strip().lower()
    if cleaned in ("", "none", "off", "no"):
        return None
    if cleaned in REFERENCE_KEYWORDS:
        return cleaned
    try:
        return float(cleaned.replace(",", "."))
    except ValueError as exc:
        raise AudioCSVError("cfg_reference") from exc


@dataclass
class Session:
    """Everything needed to reproduce a sonification.

    Attributes
    ----------
    file
        Path of the CSV file.
    columns
        Names of the sonified columns (the first one drives the reference tone).
    x_column
        Optional column used as horizontal axis.
    speed
        Scan speed from 1 to 6.
    config
        Sound parameters.
    sep, decimal
        CSV separator (None for automatic detection) and decimal mark ("auto" for
        automatic detection).
    sort_by_x
        Whether to sort rows by the horizontal axis.
    encoding
        Text encoding of the CSV file (None for automatic detection).
    date_order
        How dates with slashes are read: "auto", "dmy" or "mdy".
    """

    file: str | None = None
    columns: list[str] = field(default_factory=list)
    x_column: str | None = None
    speed: int | None = None
    config: SonificationConfig = field(default_factory=SonificationConfig)
    sep: str | None = ","
    decimal: str = "."
    sort_by_x: bool = True
    encoding: str | None = None
    date_order: str = "auto"

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON representation of the session."""
        return {
            "schema_version": SESSION_SCHEMA_VERSION,
            "file": self.file,
            "columns": list(self.columns),
            "x_column": self.x_column,
            "speed": self.speed,
            "config": self.config.to_dict(),
            "sep": self.sep,
            "decimal": self.decimal,
            "sort_by_x": self.sort_by_x,
            "encoding": self.encoding,
            "date_order": self.date_order,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Session:
        """Read a session, accepting the AudioCSV 0.1 format."""
        legacy = "schema_version" not in payload and (
            "versione" in payload or "configurazione" in payload or "colonna" in payload
        )
        if legacy:
            column = payload.get("colonna")
            columns = [column] if column else []
            config_data = payload.get("configurazione") or {}
            speed = payload.get("velocita")
        else:
            columns = list(payload.get("columns") or [])
            config_data = payload.get("config") or {}
            speed = payload.get("speed")
        if not isinstance(config_data, dict):
            config_data = {}
        config = SonificationConfig.from_dict(config_data, legacy_schema=legacy)
        return cls(
            file=payload.get("file"),
            columns=[str(c) for c in columns],
            x_column=None if legacy else payload.get("x_column"),
            speed=int(speed) if speed is not None else None,
            config=config,
            sep=payload.get("sep", ","),
            decimal=payload.get("decimal", "."),
            sort_by_x=payload.get("sort_by_x", True),
            encoding=payload.get("encoding"),
            date_order=payload.get("date_order") or "auto",
        )


def read_json_object(path: Path) -> dict[str, Any]:
    """Read a JSON file that must contain an object."""
    resolved = Path(path).expanduser().resolve()
    if not resolved.exists():
        raise FileNotFoundError(tr("config_not_found", path=resolved))
    with resolved.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise AudioCSVError("config_not_object")
    return payload


def load_session(path: Path | str) -> Session:
    """Load a session file (current or AudioCSV 0.1 format)."""
    return Session.from_dict(read_json_object(Path(path)))


def save_session(session: Session, path: Path | str) -> Path:
    """Save a session as JSON and return the final path (``.json`` is enforced)."""
    target = Path(path).expanduser().resolve()
    if target.suffix.lower() != ".json":
        target = target.with_suffix(".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(session.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def auto_config_candidates(custom: str | Path | None = None, csv_file: str | Path | None = None) -> list[Path]:
    """Return, in priority order, the session files to try at start-up.

    The search covers an explicit path, the current directory and the directory
    of the CSV file, for both the current and the 0.1 file name. AudioCSV 0.1
    also looked next to its own script; an installed package has no meaningful
    script directory, so that location is no longer searched.
    """
    candidates: list[Path] = []
    if custom:
        candidates.append(Path(custom).expanduser())
    directories = [Path.cwd()]
    if csv_file:
        try:
            directories.append(Path(csv_file).expanduser().resolve().parent)
        except (OSError, RuntimeError):  # pragma: no cover - defensive
            pass
    for directory in directories:
        for name in (AUTO_CONFIG_NAME, LEGACY_AUTO_CONFIG_NAME):
            candidates.append(directory / name)
    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate.expanduser().resolve())
        if key not in seen:
            seen.add(key)
            unique.append(candidate)
    return unique


def default_auto_config_path() -> Path:
    """Return where the last valid session is saved automatically."""
    return Path.cwd() / AUTO_CONFIG_NAME
