"""Regression tests for the problems found in version 0.2.1 and fixed in 0.2.2."""

import sys
import wave

import numpy as np
import pytest

from audiocsv import SonificationConfig, describe_dataset, describe_position, export_audio, load_csv, set_language
from audiocsv.cli import main
from audiocsv.config import load_session
from audiocsv.i18n import AudioCSVError
from audiocsv.mapping import values_to_frequencies
from audiocsv.midi import _name_event
from audiocsv.navigation import ScanState
from audiocsv.voice import Voice


def run(*args):
    return main(["--no-voice", *args])


# --- reading CSV files written by spreadsheets ---------------------------------------
@pytest.mark.parametrize(
    "text,sep,decimal,expected",
    [
        ('a;b\n1;"1.234,5"\n2;2.000\n3;10,5\n', ";", ",", [1234.5, 2000.0, 10.5]),
        ('a,b\n1,"1,234.5"\n2,"2,000"\n', ",", ".", [1234.5, 2000.0]),
        ("a;b\n1;1 234,5\n2;1\u00a0000\n", ";", ",", [1234.5, 1000.0]),
        ("a;b\n1;1'234.5\n", ";", ".", [1234.5]),
    ],
)
def test_thousands_separators(csv_file, text, sep, decimal, expected):
    assert load_csv(csv_file(text), "b", sep=sep, decimal=decimal).primary.values.tolist() == expected


def test_windows_encoding_and_byte_order_mark(tmp_path):
    path = tmp_path / "excel.csv"
    path.write_bytes("città;temperatura °C\nTorino;12,5\n".encode("cp1252"))
    data = load_csv(path, "temperatura °C", sep=";", decimal=",")
    assert data.primary.values.tolist() == [12.5] and data.encoding == "cp1252"
    path.write_bytes("\ufeffvalore\n1\n2\n".encode())
    assert load_csv(path, "valore").encoding == "utf-8"
    with pytest.raises(AudioCSVError, match="encoding"):
        load_csv(path, "valore", encoding="no-such-codec")


def test_spaces_after_separators(csv_file):
    assert load_csv(csv_file("a, b\n1, 2\n3, 4\n"), "b").primary.values.tolist() == [2, 4]


def test_empty_file_and_wrong_separator_give_clear_errors(csv_file):
    with pytest.raises(AudioCSVError, match="empty"):
        load_csv(csv_file(""), "a")
    with pytest.raises(AudioCSVError, match="--sep"):
        load_csv(csv_file("mese;vendite\n1;12,5\n"), "vendite")


@pytest.mark.parametrize(
    "text,sep,decimal",
    [("m;v\n1;12,5\n2;3\n", ";", ","), ("m\tv\n1\t12,5\n", "\t", ","), ("m;v\n1;12.5\n", ";", "."), ("m,v\n1,12.5\n", ",", ".")],
)
def test_automatic_separator_and_decimal(csv_file, text, sep, decimal):
    data = load_csv(csv_file(text), "v", sep=None, decimal="auto")
    assert data.primary.values[0] == 12.5


# --- dates -----------------------------------------------------------------------------
def test_day_first_dates_are_not_lost(csv_file):
    data = load_csv(csv_file("d;v\n01/02/2024;1\n13/02/2024;2\n05/03/2024;3\n"), "v", sep=";", x_column="d")
    assert data.n_points == 3 and data.rows_dropped == 0 and data.date_order == "dmy"
    assert not data.date_order_guessed


def test_forced_date_order_never_mixes_readings(csv_file):
    """pandas 1.5 swapped day and month for single dates; one column must use one reading."""
    path = csv_file("d;v\n01/02/2024;1\n13/02/2024;2\n")
    us = load_csv(path, "v", sep=";", x_column="d", date_order="mdy")
    assert us.n_points == 1 and us.rows_dropped == 1
    assert str(us.x_values[0])[:10] == "2024-01-02"
    italian = load_csv(path, "v", sep=";", x_column="d", date_order="dmy")
    assert [str(x)[:10] for x in italian.x_values] == ["2024-02-01", "2024-02-13"]


def test_dates_with_dots_two_digit_years_and_times(csv_file):
    text = "d;v\n5.3.24 10:30;1\n13.03.2024 08:00;2\n"
    data = load_csv(csv_file(text), "v", sep=";", x_column="d")
    assert data.date_order == "dmy" and [str(x)[:16].replace("T", " ") for x in data.x_values] == [
        "2024-03-05 10:30",
        "2024-03-13 08:00",
    ]


def test_ambiguous_dates_follow_the_file_and_are_announced(csv_file):
    path = csv_file("d;v\n02/01/2024;1\n01/02/2024;2\n")
    data = load_csv(path, "v", sep=";", x_column="d")
    assert data.primary.values.tolist() == [1, 2] and data.date_order_guessed
    assert "day, month, year" in describe_dataset(data)
    us = load_csv(path, "v", sep=";", x_column="d", date_order="mdy")
    assert us.primary.values.tolist() == [2, 1] and not us.date_order_guessed
    english = load_csv(csv_file("d,v\n02/01/2024,1\n01/02/2024,2\n", "e.csv"), "v", x_column="d")
    assert english.date_order == "mdy" and "month, day, year" in describe_dataset(english)


def test_mixed_time_zones(csv_file):
    text = "t,v\n2024-03-30T10:00:00+01:00,1\n2024-04-01T10:00:00+02:00,2\n2024-03-31T10:00:00+02:00,3\n"
    data = load_csv(csv_file(text), "v", x_column="t")
    assert data.primary.values.tolist() == [1, 3, 2]


# --- what the user is told -------------------------------------------------------------
def test_removed_rows_are_announced(csv_file):
    data = load_csv(csv_file("t,v\n1,1\nabc,2\n3,3\n"), "v", x_column="t")
    assert "Rows removed" in describe_dataset(data) and ": 1." in describe_dataset(data)
    set_language("it")
    assert "Righe eliminate" in describe_dataset(data)


@pytest.mark.parametrize("reference,word", [("zero", "below"), (99.0, "above")])
def test_reference_outside_the_data_is_announced(csv_file, reference, word):
    data = load_csv(csv_file("v\n10\n20\n"), "v", SonificationConfig(reference=reference))
    assert f"{word} the range" in describe_dataset(data)


# --- gaps ------------------------------------------------------------------------------
def test_single_column_gap_is_silence(csv_file, tmp_path):
    config = SonificationConfig()
    data = load_csv(csv_file("v\n\n1\nabc\n3\n\n"), "v", config)
    assert data.n_points == 3 and np.isnan(data.primary.frequencies[1])
    path = export_audio(data, config, 6, tmp_path / "gap.wav")
    with wave.open(str(path)) as handle:
        samples = np.frombuffer(handle.readframes(handle.getnframes()), "<i2")
    step = samples.size // 3
    assert not samples[step : 2 * step].any() and samples[:step].any()
    assert load_csv(csv_file("v\n1\nabc\n3\n"), "v", SonificationConfig.legacy()).n_points == 2


# --- mapping and configuration ----------------------------------------------------------
def test_narrow_and_tiny_ranges():
    freqs = values_to_frequencies([1.7e9, 1.7e9 + 1], 1.7e9, 1.7e9 + 1, 100, 5100, "log")
    assert freqs.tolist() == pytest.approx([100, 5100])
    tiny = 2.2250738585072014e-308
    assert values_to_frequencies([0, tiny], 0, tiny, 100, 5100, "linear").tolist() == [100, 5100]


@pytest.mark.parametrize(
    "field,value,word",
    [("f_min", "cento", "f_min"), ("sample_rate", 44100.5, "sample_rate"), ("fullscreen", "yes", "fullscreen")],
)
def test_wrong_types_name_the_parameter(field, value, word):
    with pytest.raises(AudioCSVError, match=word):
        SonificationConfig(**{field: value}).validate()


# --- command line -------------------------------------------------------------------------
def test_repeated_exports_in_one_folder(tmp_path, monkeypatch, csv_file):
    monkeypatch.chdir(tmp_path)

    def no_prompt(prompt=""):
        raise AssertionError("a non-interactive export must not ask anything")

    monkeypatch.setattr("builtins.input", no_prompt)
    path = csv_file("a,b\n1,2\n3,4\n")
    assert run("--file", str(path), "--column", "a", "--speed", "6", "--export", "a.wav") == 0
    assert (tmp_path / "audiocsv_config.json").exists()
    assert run("--file", str(path), "--column", "b", "--speed", "6", "--export", "b.wav") == 0


def test_export_without_speed_uses_default(tmp_path, csv_file, capsys):
    path = csv_file("a\n1\n2\n")
    assert run("--no-autosave", "--file", str(path), "--column", "a", "--export", str(tmp_path / "a.wav")) == 0
    assert "speed 3" in capsys.readouterr().out


def test_closed_input_gives_a_clear_error(tmp_path, monkeypatch, capsys):
    def no_input(prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", no_input)
    assert run("--no-autosave", "--ignore-auto-config") == 1
    assert "input has ended" in capsys.readouterr().out


def test_session_keeps_encoding_and_date_order(tmp_path):
    source = tmp_path / "d.csv"
    source.write_bytes("d;v°\n02/01/2024;1,5\n01/02/2024;2,5\n".encode("cp1252"))
    session = tmp_path / "s.json"
    assert (
        run(
            "--no-autosave",
            "--file",
            str(source),
            "--column",
            "v°",
            "--x-column",
            "d",
            "--speed",
            "6",
            "--save-config",
            str(session),
            "--export",
            str(tmp_path / "a.wav"),
        )
        == 0
    )
    saved = load_session(session)
    assert saved.encoding == "cp1252" and saved.date_order == "dmy" and saved.decimal == "auto"
    assert run("--no-autosave", "--config", str(session), "--export", str(tmp_path / "b.wav")) == 0
    assert (tmp_path / "a.wav").read_bytes() == (tmp_path / "b.wav").read_bytes()


# --- interactive parts ---------------------------------------------------------------------
def test_scan_keeps_a_fixed_rhythm():
    scan = ScanState(10, 6, SonificationConfig(), now=0.0)  # 200 ms per point
    frame = 1 / 60
    changes, now = [], 0.0
    while not scan.finished:
        now += frame
        if scan.tick(now) is not None:
            changes.append(now)
    assert np.mean(np.diff(changes)) == pytest.approx(0.2, abs=0.002)
    late = ScanState(5, 6, SonificationConfig(), now=0.0)
    assert late.tick(1.0) == 1 and late.tick(1.01) is None, "after a long stall the points are not rushed"


def test_midi_track_name_is_not_cut_inside_a_character():
    payload = _name_event("temperatura_" + "è" * 80)[3:]
    payload.decode("utf-8")
    assert len(payload) <= 127


def test_missing_speech_engine_is_reported(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "pyttsx3", None)
    voice = Voice(active=True)
    try:
        assert not voice.active
        assert "speech synthesis is not available" in capsys.readouterr().out
        voice.say("still printed")
        assert "still printed" in capsys.readouterr().out
    finally:
        voice.close()


# --- numbers read by speech synthesis ---------------------------------------------------
@pytest.mark.parametrize(
    "value,lang,expected",
    [
        (15432.4, "en", "15432"),
        (120000.0, "en", "120000"),
        (15.98, "it", "15,98"),
        (0.81649, "it", "0,8165"),
        (-3.5, "it", "-3,5"),
        (1e-7, "en", "1 times ten to the power of -7"),
        (9.99996e15, "en", "1 times ten to the power of 16"),
    ],
)
def test_spoken_numbers(value, lang, expected):
    from audiocsv.data import format_number

    assert format_number(value, lang) == expected


def test_summaries_never_use_scientific_notation(csv_file):
    data = load_csv(csv_file("v\n15432\n120000\n98765.4\n"), "v", SonificationConfig(reference="mean"))
    for lang in ("en", "it"):
        text = describe_dataset(data, lang) + " " + describe_position(data, 1, lang)
        assert "e+" not in text and "120000" in text
    assert "frequenza 5100,0 hertz" in describe_position(data, 1, "it")
