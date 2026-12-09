"""Loading CSV data and describing it in words.

:func:`load_csv` turns one or more numeric columns of a CSV file into a
:class:`SonificationData` object, which holds the values, their frequencies,
the stereo position of every point and the descriptive statistics read aloud
by the interface. Nothing here produces sound.
"""

from __future__ import annotations

import csv
import io
import math
import re
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import SonificationConfig
from .i18n import AudioCSVError, get_language, tr
from .mapping import index_positions, normalization_bounds, positions_from_axis, values_to_frequencies


@dataclass
class Series:
    """One sonified column.

    ``values`` and ``frequencies`` are aligned with the points of the parent
    :class:`SonificationData`; a missing value is ``NaN`` and is played as
    silence.
    """

    name: str
    values: np.ndarray
    frequencies: np.ndarray
    lower: float
    upper: float
    minimum: float
    maximum: float
    mean: float
    median: float
    std: float
    n_valid: int
    n_missing: int
    n_clipped: int


@dataclass
class SonificationData:
    """Data ready to be sonified.

    Attributes
    ----------
    source
        Absolute path of the CSV file.
    series
        Sonified columns; the first one is the primary series.
    pan
        Stereo position of every point, from 0 (left) to 1 (right).
    x_name, x_values
        Optional horizontal-axis column and its values (numbers or dates).
    reference_value, reference_frequency, reference_label
        Optional reference tone, computed from the primary series.
    rows_dropped
        Rows removed because no selected column (or the axis) had a value.
    sep, decimal, sort_by_x, encoding, date_order
        CSV loading options used to reproduce the sonification. ``sep=None`` and
        ``decimal="auto"`` mean automatic detection; ``encoding`` and
        ``date_order`` hold the values actually used.
    date_order_guessed
        ``True`` when dates with slashes could be read either way and
        ``date_order`` was chosen automatically, so the user must be told.
    reference_outside
        ``-1`` or ``1`` when the reference value lies below or above the pitch range
        and is therefore heard at its lowest or highest note; ``0`` otherwise.
    """

    source: Path
    series: list[Series]
    pan: np.ndarray
    x_name: str | None = None
    x_values: np.ndarray | None = None
    reference_value: float | None = None
    reference_frequency: float | None = None
    reference_label: str | None = None
    rows_dropped: int = 0
    sep: str | None = ","
    decimal: str = "."
    sort_by_x: bool = True
    encoding: str = "utf-8"
    date_order: str | None = None
    date_order_guessed: bool = False
    reference_outside: int = 0

    @property
    def n_points(self) -> int:
        """Number of points in the scan."""
        return int(self.pan.shape[0])

    @property
    def primary(self) -> Series:
        """The first sonified column."""
        return self.series[0]


ENCODINGS: tuple[str, ...] = ("utf-8-sig", "cp1252", "latin-1")
DATE_ORDERS: tuple[str, ...] = ("auto", "dmy", "mdy")
_SEPARATORS = ",;\t|"
_GROUPING = " \u00a0\u202f'"  # spaces and apostrophe used as thousands separators in many locales


def _grouped_number(decimal: str) -> re.Pattern[str]:
    thousands = re.escape(("." if decimal == "," else ",") + _GROUPING)
    return re.compile(rf"^[+-]?\d{{1,3}}(?:[{thousands}]\d{{3}})+(?:{re.escape(decimal)}\d+)?$")


def _clean_number(text: str, decimal: str, grouped: re.Pattern[str]) -> str:
    """Turn a localised number such as ``1.234,5`` or ``1,234.5`` into ``1234.5``."""
    text = text.strip()
    if grouped.match(text):
        text = re.sub(r"[^\d+\-" + re.escape(decimal) + "]", "", text)
    return text.replace(decimal, ".") if decimal != "." else text


def _finite_numeric(raw: pd.Series, decimal: str) -> pd.Series:
    # pandas leaves a column as text when a single cell is not a number, and never removes
    # thousands separators unless told which one is used; both cases are handled here.
    if not pd.api.types.is_numeric_dtype(raw):
        grouped = _grouped_number(decimal)
        raw = raw.map(lambda value: _clean_number(value, decimal, grouped) if isinstance(value, str) else value)
    numeric = pd.to_numeric(raw, errors="coerce")
    return numeric.where(np.isfinite(numeric))


_ISO_DATE = re.compile(r"^\s*\d{4}-\d{1,2}-\d{1,2}")
_SLASH_DATE = re.compile(r"^\s*\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}")
_SLASH_PARTS = re.compile(r"^\s*(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)(.*)$")


def _as_iso(value: object, order: str) -> object:
    """Rewrite ``dd/mm/yyyy`` or ``mm/dd/yyyy`` (also with ``.`` or ``-``) as ISO ``yyyy-mm-dd``.

    The day order is applied explicitly instead of being left to pandas, whose
    behaviour differs between versions: pandas 1.5 silently swaps day and month
    for single dates that only make sense the other way, mixing two readings in
    one column. An impossible date (month 13, 30 February) becomes invalid.

    >>> _as_iso("13/02/2024 10:30", "dmy"), _as_iso("13/02/2024", "mdy"), _as_iso("5.3.24", "dmy")
    ('2024-02-13 10:30', '2024-13-02', '2024-03-05')
    """
    if not isinstance(value, str):
        return value
    match = _SLASH_PARTS.match(value)
    if not match:
        return value
    first, second, year_text, rest = match.groups()
    day, month = (first, second) if order == "dmy" else (second, first)
    year = int(year_text)
    if len(year_text) == 2:  # the same pivot as strptime's %y
        year += 2000 if year < 69 else 1900
    return f"{year:04d}-{int(month):02d}-{int(day):02d}{rest}"


def _to_datetime(raw: pd.Series, dayfirst: bool) -> pd.Series:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # pandas warns when it guesses formats or day order
        try:
            dates = pd.to_datetime(raw, errors="coerce", dayfirst=dayfirst)
        except (ValueError, TypeError):
            dates = None
        if dates is None or not pd.api.types.is_datetime64_any_dtype(dates):
            # Mixed time zones (for example across a change of daylight saving time):
            # convert everything to UTC, which keeps the true order of the instants.
            dates = pd.to_datetime(raw, errors="coerce", dayfirst=dayfirst, utc=True)
    return dates


def _parse_dates(raw: pd.Series, date_order: str, european: bool) -> tuple[pd.Series, str | None, bool]:
    """Parse a date column; return the dates, the day order used and whether it was a guess."""
    text = raw.dropna().astype(str)
    if date_order == "auto" and (text.empty or not text.map(lambda v: bool(_SLASH_DATE.match(v))).any()):
        return _to_datetime(raw, dayfirst=False), None, False
    if date_order in ("dmy", "mdy"):
        return _to_datetime(raw.map(lambda v: _as_iso(v, date_order)), dayfirst=False), date_order, False
    day_first = _to_datetime(raw.map(lambda v: _as_iso(v, "dmy")), dayfirst=False)
    month_first = _to_datetime(raw.map(lambda v: _as_iso(v, "mdy")), dayfirst=False)
    n_day, n_month = int(day_first.notna().sum()), int(month_first.notna().sum())
    if n_day != n_month:
        return (day_first, "dmy", False) if n_day > n_month else (month_first, "mdy", False)
    if day_first.equals(month_first):
        return day_first, None, False
    # Every date reads both ways (all days are 12 or less): follow the conventions of the file
    # (a ";" separator or a decimal comma) or of the interface language, and say so.
    prefer_day_first = european or get_language() != "en"
    return (day_first, "dmy", True) if prefer_day_first else (month_first, "mdy", True)


def _axis_to_numeric(
    raw: pd.Series, column: str, decimal: str, date_order: str = "auto", european: bool = False
) -> tuple[pd.Series, bool, str | None, bool]:
    numeric = _finite_numeric(raw, decimal)
    text = raw.dropna().astype(str)
    looks_like_dates = not text.empty and text.map(lambda v: bool(_SLASH_DATE.match(v) or _ISO_DATE.match(v))).all()
    if (numeric.notna().any() or raw.isna().all()) and not looks_like_dates:
        return numeric, False, None, False
    dates, order, guessed = _parse_dates(raw, date_order, european or decimal == ",")
    if dates.notna().any():
        return dates, True, order, guessed
    if numeric.notna().any():
        return numeric, False, None, False
    raise AudioCSVError("x_not_usable", column=column)


def _decode(source: Path, encoding: str | None) -> tuple[str, str]:
    """Read the file as text, trying UTF-8 first and then the usual Windows encodings."""
    data = source.read_bytes()
    for candidate in [encoding] if encoding else ENCODINGS:
        try:
            return data.decode(candidate), ("utf-8" if candidate == "utf-8-sig" else candidate)
        except UnicodeDecodeError:
            continue
        except LookupError as exc:
            raise AudioCSVError("csv_encoding_unknown", encoding=candidate) from exc
    raise AudioCSVError("csv_encoding", encoding=encoding)


def _detect_separator(text: str) -> str:
    sample = "\n".join(line for line in text.splitlines()[:50] if line.strip())
    try:
        return csv.Sniffer().sniff(sample, delimiters=_SEPARATORS).delimiter
    except csv.Error:
        header = sample.splitlines()[0] if sample else ""
        counts = {sep: header.count(sep) for sep in _SEPARATORS}
        best = max(counts, key=counts.get)
        return best if counts[best] else ","


_COMMA_DECIMAL = re.compile(r"^[+-]?\d+,\d+$")
_DOT_DECIMAL = re.compile(r"^[+-]?\d+\.\d+$")


def _detect_decimal(text: str, sep: str) -> str:
    """Guess the decimal mark from the cells: a comma is only possible when it is not the separator."""
    if sep == ",":
        return "."
    comma = dot = 0
    for line in text.splitlines()[1:200]:
        for cell in line.split(sep):
            cell = cell.strip().strip('"')
            comma += bool(_COMMA_DECIMAL.match(cell))
            dot += bool(_DOT_DECIMAL.match(cell) and not _grouped_number(",").match(cell))
    if comma == dot == 0:
        return "," if sep == ";" else "."
    return "," if comma > dot else "."


def _reference(values: np.ndarray, reference: object) -> tuple[float | None, str | None]:
    finite = values[np.isfinite(values)]
    if reference is None or finite.size == 0:
        return None, None
    if reference == "mean":
        return float(finite.mean()), "ref_mean"
    if reference == "median":
        return float(np.median(finite)), "ref_median"
    if reference == "zero":
        return 0.0, "ref_zero"
    return float(reference), "ref_value"


def load_csv(
    path: str | Path,
    columns: str | Sequence[str],
    config: SonificationConfig | None = None,
    *,
    x_column: str | None = None,
    sort_by_x: bool = True,
    sep: str | None = ",",
    decimal: str = ".",
    encoding: str | None = None,
    date_order: str = "auto",
) -> SonificationData:
    """Load numeric columns of a CSV file and map them to sound.

    Parameters
    ----------
    path
        CSV file.
    columns
        One column name or a list of names. Several columns are played together,
        each with its own timbre.
    config
        Sound parameters; the defaults of :class:`SonificationConfig` if omitted.
    x_column
        Optional column with the horizontal axis (numbers or dates). Points are
        placed in the stereo field according to its values instead of their
        index, and its value is read aloud with each point.
    sort_by_x
        Sort the rows by ``x_column`` before sonifying them.
    sep, decimal
        Field separator and decimal mark. Use ``sep=";"`` and ``decimal=","`` for
        CSV files written by Italian spreadsheets. ``sep=None`` (or ``"auto"``)
        detects the separator and ``decimal="auto"`` the decimal mark. Thousands
        separators (``1.234,5``, ``1,234.5``, ``1 234,5``, ``1'234.5``) are recognised
        in either case.
    encoding
        Text encoding. ``None`` tries UTF-8 (with or without the byte-order mark
        written by Excel) and then Windows-1252 and Latin-1, used by Excel on Windows.
    date_order
        How dates written with slashes are read: ``"dmy"`` (day first, as in Italy),
        ``"mdy"`` (month first, as in the United States) or ``"auto"``, which picks the
        reading that makes sense of every date and, when both do, follows the
        decimal mark and the interface language; the choice is then announced.

    Returns
    -------
    SonificationData

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    ValueError
        If a column is missing or contains no numbers.

    Notes
    -----
    Non-numeric and non-finite cells are treated as missing and played as
    silence, so gaps in the data are heard as gaps. Rows with no value at all
    before the first and after the last value are removed (spreadsheets often
    add empty rows at the end); with ``config.keep_gaps=False`` (the legacy
    preset) every row without values is removed, as in AudioCSV 0.1. Statistics
    use the population standard deviation (``ddof=0``), as in AudioCSV 0.1.
    """
    config = config or SonificationConfig()
    config.validate()
    names = [columns] if isinstance(columns, str) else [str(c) for c in columns]
    source = Path(path).expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(tr("file_not_found", path=source))

    if date_order not in DATE_ORDERS:
        raise AudioCSVError("cfg_choice", value=date_order, field="date_order", allowed=", ".join(DATE_ORDERS))
    text, used_encoding = _decode(source, encoding)
    if text.startswith("\ufeff"):
        text = text[1:]
    resolved_sep = _detect_separator(text) if sep in (None, "auto") else sep
    resolved_decimal = _detect_decimal(text, resolved_sep) if decimal == "auto" else decimal
    if not text.strip():
        raise AudioCSVError("csv_empty", path=source.name)
    try:
        frame = pd.read_csv(io.StringIO(text), sep=resolved_sep, decimal=resolved_decimal, skipinitialspace=True)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, ValueError) as exc:
        raise AudioCSVError("csv_unreadable", path=source.name, error=exc) from exc
    frame.columns = [str(column).strip() for column in frame.columns]
    names = [name.strip() for name in names]
    x_column = x_column.strip() if x_column else x_column

    available = ", ".join(str(c) for c in frame.columns)
    for name in names + ([x_column] if x_column else []):
        if name not in frame.columns:
            if len(frame.columns) == 1 and any(mark in frame.columns[0] for mark in ";\t|"):
                raise AudioCSVError("column_not_found_sep", column=name, available=available)
            raise AudioCSVError("column_not_found", column=name, available=available)

    numeric = pd.DataFrame({name: _finite_numeric(frame[name], resolved_decimal) for name in names})
    missing_per_column = {name: int(numeric[name].isna().sum()) for name in names}
    for name in names:
        if numeric[name].notna().sum() == 0:
            raise AudioCSVError("no_numeric", column=name)

    has_value = numeric.notna().any(axis=1)
    if config.keep_gaps and has_value.any():
        positions = np.flatnonzero(has_value.to_numpy())
        inside = np.zeros(len(has_value), dtype=bool)
        inside[positions[0] : positions[-1] + 1] = True
        keep = pd.Series(inside, index=numeric.index)
    else:
        keep = has_value
    axis: pd.Series | None = None
    is_datetime = False
    used_date_order: str | None = None
    date_guessed = False
    if x_column:
        axis, is_datetime, used_date_order, date_guessed = _axis_to_numeric(
            frame[x_column], x_column, resolved_decimal, date_order, european=resolved_sep == ";"
        )
        keep &= axis.notna()
    rows_dropped = int((~keep).sum())
    numeric = numeric[keep]
    if x_column and axis is not None:
        axis = axis[keep]
        if sort_by_x:
            order = np.argsort(axis.to_numpy(), kind="stable")
            numeric = numeric.iloc[order]
            axis = axis.iloc[order]
    numeric = numeric.reset_index(drop=True)
    if numeric.empty:
        raise AudioCSVError("no_rows")

    series_list: list[Series] = []
    for name in names:
        values = numeric[name].to_numpy(dtype=float)
        finite = values[np.isfinite(values)]
        if not finite.size:
            raise AudioCSVError("no_numeric", column=name)
        lower, upper = normalization_bounds(finite, config.normalization, config.percentile_low, config.percentile_high)
        frequencies = values_to_frequencies(values, lower, upper, config.f_min, config.f_max, config.pitch_scale)
        series_list.append(
            Series(
                name=name,
                values=values,
                frequencies=frequencies,
                lower=lower,
                upper=upper,
                minimum=float(finite.min()),
                maximum=float(finite.max()),
                mean=float(finite.mean()),
                median=float(np.median(finite)),
                std=float(finite.std(ddof=0)) if finite.size > 1 else 0.0,
                n_valid=int(finite.size),
                n_missing=missing_per_column[name],
                n_clipped=int(((finite < lower) | (finite > upper)).sum()),
            )
        )

    x_values: np.ndarray | None = None
    if x_column and axis is not None:
        x_values = axis.to_numpy()
        # Seconds from the first date: independent of the time unit and time zone pandas uses.
        axis_numeric = (axis - axis.min()).dt.total_seconds().to_numpy() if is_datetime else axis.to_numpy(dtype=float)
        pan = positions_from_axis(axis_numeric)
    else:
        pan = index_positions(len(numeric))
        if config.legacy_single_point_left and len(pan) == 1:
            pan[0] = 0.0

    primary = series_list[0]
    reference_value, reference_label = _reference(primary.values, config.reference)
    reference_frequency = None
    reference_outside = 0
    if reference_value is not None:
        reference_outside = -1 if reference_value < primary.lower else (1 if reference_value > primary.upper else 0)
        reference_frequency = float(
            values_to_frequencies(
                [reference_value], primary.lower, primary.upper, config.f_min, config.f_max, config.pitch_scale
            )[0]
        )

    return SonificationData(
        source=source,
        series=series_list,
        pan=pan,
        x_name=x_column,
        x_values=x_values,
        reference_value=reference_value,
        reference_frequency=reference_frequency,
        reference_label=reference_label,
        rows_dropped=rows_dropped,
        sep=None if sep == "auto" else sep,
        decimal=decimal,
        sort_by_x=sort_by_x,
        encoding=used_encoding,
        date_order=used_date_order,
        date_order_guessed=date_guessed,
        reference_outside=reference_outside,
    )


SPOKEN_SIGNIFICANT_DIGITS = 4


def _decimal_mark(text: str, lang: str | None) -> str:
    return text.replace(".", ",") if (lang or get_language()) == "it" else text


def format_number(value: float, lang: str | None = None) -> str:
    """Write a number so that speech synthesis reads it naturally.

    The integer part is never rounded and never written in scientific notation
    (``15432`` and not ``1.543e+04``, which speech engines read as "one point five
    four three e plus zero four"); small numbers keep four significant digits.
    Italian uses the decimal comma, read as "virgola". Only values beyond what can
    be said plainly (from 1e15, or below 1e-6) use a spoken power of ten.

    Examples
    --------
    >>> format_number(15432.4, "en"), format_number(0.81649, "en"), format_number(15.98, "it")
    ('15432', '0.8165', '15,98')
    >>> format_number(2.0, "en"), format_number(-0.00001234, "en"), format_number(-0.0, "en")
    ('2', '-0.00001234', '0')
    >>> format_number(3.2e18, "it")
    '3,2 per dieci alla 18'
    """
    if not math.isfinite(value):
        return str(value)
    magnitude = abs(value)
    if magnitude and (magnitude >= 1e15 or magnitude < 1e-6):
        exponent = math.floor(math.log10(magnitude))
        mantissa = round(value / 10**exponent, SPOKEN_SIGNIFICANT_DIGITS - 1)
        if abs(mantissa) >= 10:  # rounding reached the next power of ten
            mantissa, exponent = mantissa / 10, exponent + 1
        return tr("number_power_of_ten", lang, mantissa=format_number(mantissa, lang), exponent=exponent)
    decimals = 0 if magnitude == 0 else max(0, SPOKEN_SIGNIFICANT_DIGITS - 1 - math.floor(math.log10(magnitude)))
    text = f"{value:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("-0", ""):
        text = "0"
    return _decimal_mark(text, lang)


def format_frequency(hertz: float, lang: str | None = None) -> str:
    """Frequency with one decimal, with the decimal mark of the language."""
    return _decimal_mark(f"{hertz:.1f}", lang)


def _format_number(value: float, lang: str | None = None) -> str:
    return format_number(value, lang)


def _format_axis_value(value: object, lang: str | None = None) -> str:
    if isinstance(value, (np.datetime64, pd.Timestamp)):
        timestamp = pd.Timestamp(value)
        return timestamp.strftime("%Y-%m-%d") if timestamp == timestamp.normalize() else timestamp.isoformat(sep=" ")
    try:
        return _format_number(float(value), lang)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return str(value)


def describe_dataset(data: SonificationData, lang: str | None = None) -> str:
    """Return a spoken summary of the dataset: size, statistics, axis and reference."""
    parts = [tr("dataset_header", lang, file=data.source.name, n=data.n_points)]
    for series in data.series:
        parts.append(
            tr(
                "series_description",
                lang,
                name=series.name,
                valid=series.n_valid,
                missing=series.n_missing,
                min=_format_number(series.minimum, lang),
                max=_format_number(series.maximum, lang),
                mean=_format_number(series.mean, lang),
                std=_format_number(series.std, lang),
            )
        )
        if series.n_clipped:
            parts.append(_clipped_text(series, lang))
    if data.rows_dropped:
        parts.append(tr("rows_dropped", lang, count=data.rows_dropped))
    if data.x_name and data.x_values is not None and len(data.x_values):
        parts.append(
            tr(
                "x_axis_info",
                lang,
                name=data.x_name,
                start=_format_axis_value(data.x_values[0], lang),
                end=_format_axis_value(data.x_values[-1], lang),
            )
        )
        if data.date_order_guessed and data.date_order:
            parts.append(tr("date_order_" + data.date_order, lang))
    if data.reference_value is not None and data.reference_label and data.reference_frequency is not None:
        parts.append(
            tr(
                "reference_info",
                lang,
                label=tr(data.reference_label, lang),
                value=_format_number(data.reference_value, lang),
                freq=format_frequency(data.reference_frequency, lang),
            )
        )
        if data.reference_outside:
            parts.append(tr("reference_below" if data.reference_outside < 0 else "reference_above", lang))
    return " ".join(parts)


def _clipped_text(series: Series, lang: str | None) -> str:
    return tr(
        "series_clipped",
        lang,
        count=series.n_clipped,
        low=_format_number(series.lower, lang),
        high=_format_number(series.upper, lang),
    )


def describe_position(data: SonificationData, position: int, lang: str | None = None) -> str:
    """Return a spoken description of one point: index, axis value, values and frequencies."""
    parts = [tr("position", lang, pos=position + 1, n=data.n_points)]
    if data.x_name and data.x_values is not None:
        parts.append(tr("position_x", lang, name=data.x_name, value=_format_axis_value(data.x_values[position], lang)))
    for series in data.series:
        value = series.values[position]
        if np.isnan(value):
            parts.append(tr("position_missing", lang, name=series.name))
        else:
            parts.append(
                tr(
                    "position_series",
                    lang,
                    name=series.name,
                    value=_format_number(float(value), lang),
                    freq=format_frequency(series.frequencies[position], lang),
                )
            )
    return " ".join(parts)
