import json

import pytest

from audiocsv.config import (
    AUTO_CONFIG_NAME,
    LEGACY_AUTO_CONFIG_NAME,
    Session,
    SonificationConfig,
    auto_config_candidates,
    load_session,
    parse_reference,
    save_session,
)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"f_min": 1000, "f_max": 100},
        {"f_min": 0},
        {"f_min": float("-inf")},
        {"f_max": float("nan")},
        {"fade_ms": float("inf")},
        {"sample_rate": float("nan")},
        {"base_duration_ms": float("inf")},
        {"volume": 0},
        {"volume": 1.5},
        {"sample_rate": 4000},
        {"f_max": 30000},
        {"base_duration_ms": 0},
        {"fade_ms": -1},
        {"pitch_scale": "mel"},
        {"pan_law": "sine"},
        {"normalization": "zscore"},
        {"percentile_low": 60, "percentile_high": 40},
        {"timbres": ()},
        {"timbres": ("violin",)},
        {"reference": "mode"},
        {"reference": float("nan")},
        {"reference_level": 0.9},
        {"pygame_channels": 0},
    ],
)
def test_invalid_values_are_rejected(kwargs):
    with pytest.raises(ValueError):
        SonificationConfig(**kwargs).validate()


def test_defaults_and_legacy_preset():
    SonificationConfig().validate()
    legacy = SonificationConfig.legacy()
    assert (legacy.pitch_scale, legacy.pan_law) == ("linear", "linear")
    assert SonificationConfig().pitch_scale == "log"


def test_from_dict_translates_italian_keys_and_ignores_unknown():
    config = SonificationConfig.from_dict({"frequenza_minima": 200, "volume": 0.4, "campo_ignoto": 1})
    assert config.f_min == 200 and config.volume == 0.4


def test_session_round_trip(tmp_path):
    config = SonificationConfig(reference="mean", timbres=("square", "sine"))
    session = Session(file="data.csv", columns=["a", "b"], x_column="t", speed=4, config=config)
    path = save_session(session, tmp_path / "session")
    assert path.suffix == ".json"
    loaded = load_session(path)
    assert loaded == session


def test_version_0_1_session_keeps_its_sound(tmp_path):
    payload = {
        "versione": 2,
        "file": "dati.csv",
        "colonna": "valore",
        "velocita": 3,
        "configurazione": {"frequenza_minima": 150.0, "volume": 0.5, "canali_pygame": 16},
    }
    path = tmp_path / "old.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    session = load_session(path)
    assert session.columns == ["valore"] and session.speed == 3
    assert session.config.f_min == 150.0 and session.config.pygame_channels == 16
    assert session.config.pitch_scale == "linear" and session.config.pan_law == "linear"
    assert session.config.legacy_single_point_left
    assert session.sep == "," and session.decimal == "." and session.sort_by_x


def test_non_object_json_is_rejected(tmp_path):
    path = tmp_path / "list.json"
    path.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ValueError):
        load_session(path)
    with pytest.raises(FileNotFoundError):
        load_session(tmp_path / "missing.json")


def test_parse_reference():
    assert parse_reference("Mean") == "mean"
    assert parse_reference("1,5") == 1.5
    assert parse_reference("none") is None
    assert parse_reference(None) is None
    assert parse_reference(3) == 3.0
    with pytest.raises(ValueError):
        parse_reference("high")


def test_auto_config_candidates_cover_new_and_old_names(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    csv_dir = tmp_path / "data"
    csv_dir.mkdir()
    names = [p.name for p in auto_config_candidates("custom.json", csv_dir / "x.csv")]
    assert names[0] == "custom.json"
    assert names.count(AUTO_CONFIG_NAME) == 2 and names.count(LEGACY_AUTO_CONFIG_NAME) == 2
    duplicates = auto_config_candidates(None, tmp_path / "x.csv")
    assert len(duplicates) == 2


def test_session_v3_loads_with_original_defaults():
    session = Session.from_dict({"schema_version": 3, "columns": ["v"], "config": {"pan_law": "linear"}})
    assert session.sep == "," and session.decimal == "." and session.sort_by_x
    assert session.config.pan_law == "linear"
    assert not session.config.legacy_single_point_left
