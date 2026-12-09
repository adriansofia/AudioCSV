import os
import runpy
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

import audiocsv


def test_main_module_is_guarded(monkeypatch):
    called = []
    monkeypatch.setattr("audiocsv.cli.main", lambda *a, **k: called.append(1) or 0)
    runpy.run_module("audiocsv.__main__", run_name="__mp_main__")  # what spawn does on Windows/macOS
    assert called == []
    with pytest.raises(SystemExit):
        runpy.run_module("audiocsv.__main__", run_name="__main__")
    assert called == [1]


def test_python_dash_m_help():
    source_dir = str(Path(audiocsv.__file__).resolve().parent.parent)
    env = {**os.environ, "PYTHONPATH": source_dir + os.pathsep + os.environ.get("PYTHONPATH", "")}
    result = subprocess.run([sys.executable, "-m", "audiocsv", "--help"], capture_output=True, text=True, check=True, env=env)
    assert "--pitch-scale" in result.stdout


def test_deprecated_italian_api(csv_file, tmp_path):
    path = csv_file("valore\n10\n20\n30\n")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        config = audiocsv.ConfigurazioneSonificazione(frequenza_minima=200)
        dati = audiocsv.carica_dati(str(path), "valore", config)
        assert audiocsv.mappa_valori_in_frequenze([0, 10], 0, 10, 100, 1100) == [100, 1100]
        assert audiocsv.posizione_stereo(0, 1) == 0.5
        assert "Point 1 of 3" in audiocsv.descrivi_posizione(dati, 0)
        assert "valore" in audiocsv.descrivi_dataset(dati)
        assert audiocsv.esporta_audio_wav(dati, config, 3, tmp_path / "o").suffix == ".wav"
        assert audiocsv.salva_configurazione(config, dati, 3, tmp_path / "c").exists()
    assert config.pitch_scale == "linear" and config.f_min == 200
    assert audiocsv.DatiSonori is audiocsv.SonificationData
    assert sum(issubclass(w.category, DeprecationWarning) for w in caught) == 8
    with pytest.raises(AttributeError):
        audiocsv.does_not_exist  # noqa: B018
