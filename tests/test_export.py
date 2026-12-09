import struct
import wave

import pytest

from audiocsv.config import SonificationConfig, load_session
from audiocsv.data import load_csv
from audiocsv.export import (
    default_output_path,
    default_session_path,
    estimate_wav_bytes,
    export_audio,
    save_config,
)
from audiocsv.midi import build_midi
from audiocsv.synthesis import total_samples


@pytest.fixture
def data_and_config(csv_file):
    config = SonificationConfig(base_duration_ms=60)
    return load_csv(csv_file("x,valore\n1,10\n2,20\n3,non_num\n4,30\n"), "valore", config), config


def test_wav_export(tmp_path, data_and_config):
    data, config = data_and_config
    path = export_audio(data, config, 3, tmp_path / "out.wav")
    with wave.open(str(path), "rb") as handle:
        assert handle.getnchannels() == 2
        assert handle.getsampwidth() == 2
        assert handle.getframerate() == config.sample_rate
        assert handle.getnframes() == total_samples(data, config, 3)
    assert path.stat().st_size == estimate_wav_bytes(data, config, 3)


def test_export_is_byte_identical_across_runs(tmp_path, data_and_config):
    data, config = data_and_config
    first = export_audio(data, config, 2, tmp_path / "a.wav").read_bytes()
    second = export_audio(data, config, 2, tmp_path / "b.wav").read_bytes()
    assert first == second


def test_unknown_suffix_falls_back_to_wav(tmp_path, data_and_config):
    data, config = data_and_config
    assert export_audio(data, config, 3, tmp_path / "out.txt").suffix == ".wav"
    assert export_audio(data, config, 3, tmp_path / "noext").suffix == ".wav"
    assert export_audio(data, config, 3, tmp_path / "x.wav", fmt="mid").suffix == ".mid"
    with pytest.raises(ValueError):
        export_audio(data, config, 3, tmp_path / "x", fmt="ogg")
    with pytest.raises(ValueError):
        export_audio(data, config, 7, tmp_path / "x.wav")


def test_wav_size_limit(tmp_path, data_and_config, monkeypatch):
    data, config = data_and_config
    monkeypatch.setattr("audiocsv.export.total_samples", lambda *args: 2**31)
    with pytest.raises(ValueError, match="4 GB"):
        export_audio(data, config, 1, tmp_path / "huge.wav")
    assert not (tmp_path / "huge.wav").exists()


def test_flac_export(tmp_path, data_and_config):
    soundfile = pytest.importorskip("soundfile")
    data, config = data_and_config
    path = export_audio(data, config, 3, tmp_path / "out.flac")
    info = soundfile.info(str(path))
    assert (info.channels, info.samplerate, info.frames) == (2, config.sample_rate, total_samples(data, config, 3))
    flac_samples, _ = soundfile.read(str(path), dtype="int16")
    with wave.open(str(export_audio(data, config, 3, tmp_path / "same.wav")), "rb") as handle:
        wav_bytes = handle.readframes(handle.getnframes())
    assert flac_samples.tobytes() == wav_bytes  # lossless


def test_flac_without_soundfile(tmp_path, data_and_config, monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "soundfile":
            raise ImportError("no soundfile")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    data, config = data_and_config
    with pytest.raises(ImportError, match="audiocsv\\[flac\\]"):
        export_audio(data, config, 3, tmp_path / "out.flac")


def parse_midi(blob):
    """Tiny parser returning (format, tracks, note-on events per track)."""
    assert blob[:4] == b"MThd"
    fmt, ntracks, division = struct.unpack(">HHH", blob[8:14])
    offset, tracks = 14, []
    for _ in range(ntracks):
        assert blob[offset : offset + 4] == b"MTrk"
        length = struct.unpack(">I", blob[offset + 4 : offset + 8])[0]
        tracks.append(blob[offset + 8 : offset + 8 + length])
        offset += 8 + length
    assert offset == len(blob)
    return fmt, division, tracks


def test_midi_export(tmp_path, csv_file):
    config = SonificationConfig(reference="mean", pitch_scale="semitone")
    data = load_csv(csv_file("a,b\n1,4\n2,\n3,2\n"), ["a", "b"], config)
    path = export_audio(data, config, 2, tmp_path / "out.mid")
    fmt, division, tracks = parse_midi(path.read_bytes())
    assert (fmt, division, len(tracks)) == (1, 480, 4)  # conductor, a, b, reference
    tempo = tracks[0][tracks[0].index(b"\xff\x51\x03") + 3 :][:3]
    assert int.from_bytes(tempo, "big") == 600_000
    assert tracks[1].count(b"\x90") >= 3 and tracks[1].endswith(b"\xff\x2f\x00")
    assert build_midi(data, config, 2) == path.read_bytes()


def test_midi_is_valid_for_an_independent_reader(tmp_path, csv_file):
    mido = pytest.importorskip("mido")
    config = SonificationConfig(reference="mean")
    data = load_csv(csv_file("a,b\n1,4\n2,\n3,2\n"), ["a", "b"], config)
    midi = mido.MidiFile(str(export_audio(data, config, 6, tmp_path / "out.mid")))
    assert midi.type == 1 and len(midi.tracks) == 4
    assert midi.length == pytest.approx(3 * 0.2)
    notes = [sum(1 for m in track if m.type == "note_on") for track in midi.tracks]
    assert notes == [0, 3, 2, 1]


def test_session_paths_and_saving(tmp_path, data_and_config):
    data, config = data_and_config
    assert default_output_path(data).name == "data_valore_sonification.wav"
    assert default_session_path(data).name == "data_valore_audiocsv_config.json"
    saved = save_config(config, data, 4, tmp_path / "s")
    session = load_session(saved)
    assert session.columns == ["valore"] and session.speed == 4 and session.config == config


@pytest.mark.parametrize("columns,reference", [(16, None), (15, "mean")])
def test_midi_rejects_channel_collision_without_replacing_existing_file(tmp_path, csv_file, columns, reference):
    names = [f"v{i}" for i in range(columns)]
    path = csv_file(",".join(names) + "\n" + ",".join(["1"] * columns) + "\n")
    config = SonificationConfig(reference=reference)
    data = load_csv(path, names, config)
    target = tmp_path / "existing.mid"
    target.write_bytes(b"previous data")
    with pytest.raises(ValueError, match="needs 16 melodic channels, but only 15"):
        export_audio(data, config, 6, target)
    assert target.read_bytes() == b"previous data"


def test_midi_supports_15_melodic_channels_including_reference(tmp_path, csv_file):
    names = [f"v{i}" for i in range(14)]
    path = csv_file(",".join(names) + "\n" + ",".join(["1"] * 14) + "\n")
    config = SonificationConfig(reference="mean")
    data = load_csv(path, names, config)
    midi = export_audio(data, config, 6, tmp_path / "out.mid")
    _, _, tracks = parse_midi(midi.read_bytes())
    programs = [track[5 + track[3]] & 15 for track in tracks[1:]]
    assert programs == [*range(9), *range(10, 16)]
