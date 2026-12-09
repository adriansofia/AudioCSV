import pytest

from audiocsv.i18n import MESSAGES, SUPPORTED_LANGUAGES, detect_language, placeholders, set_language, tr


def test_every_language_has_every_key_with_the_same_placeholders():
    reference = MESSAGES["en"]
    for lang in SUPPORTED_LANGUAGES:
        assert MESSAGES[lang].keys() == reference.keys(), lang
        for key, template in reference.items():
            assert placeholders(MESSAGES[lang][key]) == placeholders(template), (lang, key)


def test_italian_text_keeps_accents():
    assert "velocità" in tr("prompt_speed", "it")
    assert "già" in tr("start_of_data", "it")


def test_unknown_key_raises():
    with pytest.raises(KeyError):
        tr("does_not_exist")


def test_language_selection(monkeypatch):
    monkeypatch.setenv("AUDIOCSV_LANG", "it_IT")
    assert detect_language() == "it"
    monkeypatch.setenv("AUDIOCSV_LANG", "")
    monkeypatch.setenv("LC_ALL", "fr_FR.UTF-8")
    monkeypatch.setenv("LANG", "it_IT.UTF-8")
    assert detect_language() == "it"
    assert set_language("en") == "en" and tr("speed_set", speed=2) == "Speed 2."
    assert set_language("de") in SUPPORTED_LANGUAGES
