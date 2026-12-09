import json
import wave

import pytest

from audiocsv import __version__
from audiocsv.cli import build_config, build_parser, main, split_columns
from audiocsv.config import AUTO_CONFIG_NAME, load_session


def run(*args):
    return main([*args, "--no-voice"])


def test_cli_export_wav(tmp_path, csv_file):
    path = csv_file("valore\n0\n5\n10\n")
    wav = tmp_path / "out.wav"
    assert run("--file", str(path), "--column", "valore", "--speed", "2", "--no-autosave", "--export", str(wav)) == 0
    with wave.open(str(wav), "rb") as handle:
        assert (handle.getnchannels(), handle.getsampwidth(), handle.getframerate()) == (2, 2, 44100)
        assert handle.getnframes() == 3 * 26460


def test_italian_option_names_still_work(tmp_path, csv_file):
    path = csv_file("valore\n0\n5\n10\n")
    wav = tmp_path / "out.wav"
    code = main(
        [
            "--file",
            str(path),
            "--colonna",
            "valore",
            "--velocita",
            "3",
            "--senza-voce",
            "--no-salva-auto",
            "--esporta-wav",
            str(wav),
        ]
    )
    assert code == 0 and wav.exists()


def test_several_columns_midi_and_options(tmp_path, csv_file):
    path = csv_file("t;a;b\n3;1,5;2\n1;2,5;3\n2;0,5;1\n")
    midi = tmp_path / "out.mid"
    code = run(
        "--file",
        str(path),
        "--column",
        "a,b",
        "--x-column",
        "t",
        "--sep",
        ";",
        "--decimal",
        ",",
        "--speed",
        "6",
        "--pitch-scale",
        "semitone",
        "--pan-law",
        "linear",
        "--percentiles",
        "5",
        "95",
        "--timbre",
        "square",
        "--timbre",
        "sine",
        "--reference",
        "median",
        "--no-autosave",
        "--export",
        str(midi),
    )
    assert code == 0 and midi.read_bytes().startswith(b"MThd")


def test_autosave_and_reuse(tmp_path, csv_file, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    path = csv_file("v\n1\n2\n")
    assert (
        run("--file", str(path), "--column", "v", "--speed", "4", "--reference", "mean", "--export", str(tmp_path / "a.wav")) == 0
    )
    session = load_session(tmp_path / AUTO_CONFIG_NAME)
    assert session.speed == 4 and session.config.reference == "mean"
    assert run("--use-auto-config", "--no-autosave", "--export", str(tmp_path / "b.wav")) == 0
    assert (tmp_path / "a.wav").read_bytes() == (tmp_path / "b.wav").read_bytes()
    assert "Configuration loaded" in capsys.readouterr().out


def test_interactive_confirmation_of_auto_session(tmp_path, csv_file, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = csv_file("v\n1\n2\n")
    run("--file", str(path), "--column", "v", "--speed", "4", "--export", str(tmp_path / "a.wav"))
    answers = iter(["?", "sì"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert run("--no-autosave", "--export", str(tmp_path / "b.wav")) == 0
    answers = iter(["m", str(path), "v", "x", "9", "5"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert run("--no-autosave", "--export", str(tmp_path / "c.wav")) == 0


def test_version_0_1_session_file_is_found(tmp_path, csv_file, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = csv_file("valore\n1\n2\n3\n")
    (tmp_path / "sonificatore_config.json").write_text(
        json.dumps({"versione": 2, "file": str(path), "colonna": "valore", "velocita": 5, "configurazione": {"volume": 0.3}}),
        encoding="utf-8",
    )
    assert run("--use-auto-config", "--no-autosave", "--export", str(tmp_path / "old.wav")) == 0


def test_errors_return_1(tmp_path, csv_file, capsys):
    path = csv_file("v\n1\n")
    assert (
        run("--file", str(path), "--column", "missing", "--speed", "1", "--no-autosave", "--export", str(tmp_path / "x.wav")) == 1
    )
    assert "Error: Column 'missing' not found" in capsys.readouterr().out
    assert (
        run(
            "--file",
            str(path),
            "--column",
            "v",
            "--speed",
            "1",
            "--freq-min",
            "900",
            "--freq-max",
            "100",
            "--no-autosave",
            "--export",
            str(tmp_path / "x.wav"),
        )
        == 1
    )


def test_italian_interface(tmp_path, csv_file, capsys):
    path = csv_file("v\n1\n")
    run(
        "--lang", "it", "--file", str(path), "--column", "v", "--speed", "1", "--no-autosave", "--export", str(tmp_path / "x.wav")
    )
    assert "Audio esportato in" in capsys.readouterr().out


def test_build_config_precedence():
    args = build_parser().parse_args(["--preset", "legacy", "--volume", "0.5", "--window"])
    config = build_config(args, None)
    assert (config.pitch_scale, config.pan_law, config.volume, config.fullscreen) == ("linear", "linear", 0.5, False)


def test_split_columns():
    assert split_columns(["a, b", "c"]) == ["a", "b", "c"]
    assert split_columns(None) == []


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert __version__ in capsys.readouterr().out


@pytest.mark.parametrize("sep", [";", "auto"])
def test_session_preserves_csv_dialect_and_order(tmp_path, csv_file, sep):
    path = csv_file("x;vendite\n9;42,5\n0;13,75\n1;17,25\n")
    session_path = str(tmp_path / "session.json")
    original = tmp_path / "original.wav"
    reopened = tmp_path / "reopened.wav"
    sorted_wav = tmp_path / "sorted.wav"
    options = ("--no-autosave", "--ignore-auto-config")
    result = run(
        *options,
        "--file",
        str(path),
        "--column",
        "vendite",
        "--x-column",
        "x",
        "--no-sort-x",
        "--sep",
        sep,
        "--decimal",
        ",",
        "--speed",
        "6",
        "--save-config",
        session_path,
        "--export",
        str(original),
    )
    assert result == 0
    session = load_session(session_path)
    assert session.sep == (None if sep == "auto" else ";")
    assert session.decimal == "," and not session.sort_by_x
    assert run(*options, "--config", session_path, "--export", str(reopened)) == 0
    assert original.read_bytes() == reopened.read_bytes()
    assert run(*options, "--config", session_path, "--sort-x", "--export", str(sorted_wav)) == 0
    assert original.read_bytes() != sorted_wav.read_bytes()


def test_cli_rejects_nan_frequency_before_writing(tmp_path, csv_file, capsys):
    path = csv_file("v\n1\n3\n")
    output = tmp_path / "bad.wav"
    result = run(
        "--file",
        str(path),
        "--column",
        "v",
        "--speed",
        "6",
        "--freq-max",
        "nan",
        "--export",
        str(output),
        "--no-autosave",
        "--ignore-auto-config",
    )
    assert result == 1 and not output.exists()
    assert "'f_max' must be a finite number" in capsys.readouterr().out
