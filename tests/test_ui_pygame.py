"""Smoke tests of the pygame interface with SDL's dummy drivers."""

import os
import wave
from threading import Event

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from audiocsv import ui_pygame  # noqa: E402
from audiocsv.config import SonificationConfig  # noqa: E402
from audiocsv.data import load_csv  # noqa: E402
from audiocsv.voice import Voice  # noqa: E402


class RecordingAudio:
    def __init__(self):
        self.played = []

    def play_point(self, data, position):
        self.played.append(position)

    def stop_current(self):
        pass

    def silence(self):
        pass


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0)


@pytest.fixture
def session(csv_file):
    config = SonificationConfig(base_duration_ms=6, fullscreen=False)
    data = load_csv(csv_file("v\n1\n2\n3\n"), "v", config)
    ui_pygame.init_pygame(config)
    yield data, config, RecordingAudio(), Voice(active=False)
    pygame.quit()


def feed(events, monkeypatch):
    batches = iter([[event] for event in events])
    monkeypatch.setattr(pygame.event, "get", lambda: next(batches, []))


def test_automatic_scan_plays_every_point(session, monkeypatch):
    data, config, audio, voice = session
    feed([], monkeypatch)
    assert ui_pygame.automatic_scan(data, audio, 6, voice, config) == 6
    assert audio.played == [0, 1, 2]


def test_scan_can_change_speed_and_stop(session, monkeypatch):
    data, config, audio, voice = session
    feed([key(pygame.K_SPACE), key(pygame.K_SPACE), key(pygame.K_3), key(pygame.K_q)], monkeypatch)
    assert ui_pygame.automatic_scan(data, audio, 1, voice, config) == 3


def test_step_by_step_navigation(session, monkeypatch, capsys):
    data, config, audio, voice = session
    events = [
        key(pygame.K_LEFT),
        key(pygame.K_RIGHT),
        key(pygame.K_f),
        key(pygame.K_f),
        key(pygame.K_d),
        key(pygame.K_i),
        key(pygame.K_r),
        pygame.event.Event(pygame.MOUSEWHEEL, y=-1, x=0),
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=2, pos=(0, 0)),
        key(pygame.K_q),
    ]
    feed(events, monkeypatch)
    ui_pygame.step_by_step(data, audio, voice)
    out = capsys.readouterr().out
    assert "already at the first point" in out and "The data are finished" in out and "Point 2 of 3" in out
    assert audio.played[:4] == [0, 0, 1, 2]


def test_menu_exports_and_saves(session, monkeypatch, capsys):
    data, config, audio, voice = session
    feed([key(pygame.K_v), key(pygame.K_x), key(pygame.K_5), key(pygame.K_i), key(pygame.K_c), key(pygame.K_q)], monkeypatch)
    assert ui_pygame.main_menu(data, audio, voice, 2, config) == 5
    out = capsys.readouterr().out
    assert "Speed set to 5" in out and "Configuration saved" in out


def test_menu_finishes_active_export_on_exit_and_ignores_duplicate(session, monkeypatch, capsys):
    data, config, audio, voice = session
    started = Event()
    finish = Event()
    destination = ui_pygame.default_output_path(data)
    real_export = ui_pygame.export_audio
    calls = []

    def slowed_export(data, config, speed, path):
        calls.append(path)
        started.set()
        assert finish.wait(timeout=5)
        return real_export(data, config, speed, path)

    def events():
        yield [key(pygame.K_e)]
        assert started.wait(timeout=5)
        assert not destination.exists()
        yield [key(pygame.K_e)]
        yield [key(pygame.K_q)]

    feed_events = events()

    # Unblock the writer as the exit event is delivered.
    def next_events():
        batch = next(feed_events, [])
        if batch and batch[0].key == pygame.K_q:
            finish.set()
        return batch

    monkeypatch.setattr(ui_pygame, "export_audio", slowed_export)
    monkeypatch.setattr(pygame.event, "get", next_events)
    ui_pygame.main_menu(data, audio, voice, 6, config)
    assert len(calls) == 1 and calls[0] != destination
    assert not calls[0].parent.exists()
    with wave.open(str(destination), "rb") as handle:
        assert handle.getnframes() == 3 * 44
        assert len(handle.readframes(handle.getnframes())) == 3 * 44 * 4
    output = capsys.readouterr().out
    assert "already in progress" in output and "Audio exported to" in output


def test_menu_failed_export_keeps_previous_file(session, monkeypatch, capsys):
    data, config, audio, voice = session
    destination = ui_pygame.default_output_path(data)
    destination.write_bytes(b"previous file")

    def failed_export(data, config, speed, path):
        path.write_bytes(b"partial output")
        raise OSError("cannot complete write")

    monkeypatch.setattr(ui_pygame, "export_audio", failed_export)
    feed([key(pygame.K_e), key(pygame.K_q)], monkeypatch)
    ui_pygame.main_menu(data, audio, voice, 6, config)
    assert destination.read_bytes() == b"previous file"
    assert "cannot complete write" in capsys.readouterr().out


def test_speed_menu_accepts_numeric_keypad(session, monkeypatch):
    _, _, _, voice = session
    feed([key(pygame.K_KP4), key(pygame.K_q)], monkeypatch)
    assert ui_pygame.choose_speed(voice, 1) == 4
