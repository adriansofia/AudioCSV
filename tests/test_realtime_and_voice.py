import sys
import types

import pytest

from audiocsv.config import SonificationConfig
from audiocsv.data import load_csv
from audiocsv.realtime_audio import AudioEngine, MissingDependencyError
from audiocsv.voice import Voice, _select_voice, _speech_worker


class FakeTone:
    log: list = []

    def __init__(self, kind, **kwargs):
        self.kind, self.kwargs, self.stopped = kind, kwargs, False

    def out(self, channel):
        self.channel = channel
        FakeTone.log.append(self)
        return self

    def stop(self):
        self.stopped = True


class FakeFader:
    log: list = []

    def __init__(self, **kwargs):
        self.kwargs, self.playing = kwargs, False
        FakeFader.log.append(self)

    def play(self):
        self.playing = True
        return self

    def stop(self):
        self.playing = False  # starts the fade-out

    def __mul__(self, gain):
        return ("enveloped", self, gain)


@pytest.fixture
def fake_pyo(monkeypatch):
    module = types.ModuleType("pyo")

    class Server:
        def boot(self):
            return self

        def start(self):
            pass

        def stop(self):
            pass

        def shutdown(self):
            pass

    module.Server = Server
    module.Sine = lambda **kw: FakeTone("sine", **kw)
    module.LFO = lambda **kw: FakeTone("lfo", **kw)
    module.Fader = FakeFader
    monkeypatch.setitem(sys.modules, "pyo", module)
    FakeTone.log = []
    FakeFader.log = []
    return module


def test_engine_plays_every_series_and_reference(fake_pyo, csv_file):
    config = SonificationConfig(reference="mean", timbres=("sine", "square"))
    data = load_csv(csv_file("a,b\n1,3\n2,\n3,1\n"), ["a", "b"], config)
    engine = AudioEngine(config)
    engine.play_point(data, 0)
    kinds = [tone.kind for tone in FakeTone.log]
    assert kinds.count("lfo") == 2 and kinds.count("sine") == 4  # a (2 ch), reference (2 ch), b square (2 ch)
    _, envelope, left_a = FakeTone.log[0].kwargs["mul"]
    assert left_a == pytest.approx(config.volume * 0.4 * 1.0)  # pan 0, two series, 20 % reference
    assert envelope.kwargs["fadein"] == envelope.kwargs["fadeout"] == pytest.approx(config.fade_ms / 1000)
    assert all(isinstance(tone.kwargs["mul"], tuple) for tone in FakeTone.log), "every tone has a fade envelope"
    engine.play_point(data, 1)  # b missing: only a is played
    assert sum(1 for tone in FakeTone.log[-2:] if tone.kind == "sine") == 2
    assert not envelope.playing, "the previous point fades out instead of stopping abruptly"
    assert not any(tone.stopped for tone in FakeTone.log), "no oscillator is cut in the middle of a cycle"
    engine.silence()
    assert not any(fader.playing for fader in FakeFader.log)
    engine.stop()
    assert not engine.active


def test_engine_without_pyo(monkeypatch, csv_file):
    monkeypatch.setitem(sys.modules, "pyo", None)
    engine = AudioEngine(SonificationConfig())
    with pytest.raises(MissingDependencyError, match="audiocsv\\[interactive\\]"):
        engine.start()


def test_silent_voice_prints(capsys):
    voice = Voice(active=False)
    voice.say("hello", interrupt=True)
    voice.interrupt()
    voice.clear_queue()
    voice.close()
    assert capsys.readouterr().out == "hello\n"


def test_active_voice_without_pyttsx3_does_not_crash(capsys):
    voice = Voice(active=True)
    voice.say("one")
    voice.interrupt()
    voice.close()
    voice.say("after close")
    assert "one" in capsys.readouterr().out


def test_speech_worker_selects_and_restores_italian_voice(monkeypatch):
    voices = [
        types.SimpleNamespace(id="default-en", name="English", languages=[b"\x05en-us"]),
        types.SimpleNamespace(id="wrong-region", name="German", languages=["de-IT"]),
        types.SimpleNamespace(id="italian", name="Italian", languages=[b"\x05it-it"]),
    ]
    selected = []
    spoken = []

    class Engine:
        def __init__(self, fail):
            self.fail = fail

        def getProperty(self, key):  # noqa: N802
            return voices if key == "voices" else "default-en"

        def setProperty(self, key, value):  # noqa: N802
            selected.append((key, value))

        def say(self, message):
            if self.fail:
                raise RuntimeError("backend must restart")
            spoken.append(message)

        def runAndWait(self):  # noqa: N802 - name imposed by the pyttsx3 API
            pass

        def stop(self):
            pass

    engines = iter([Engine(fail=True), Engine(fail=False)])
    monkeypatch.setitem(sys.modules, "pyttsx3", types.SimpleNamespace(init=lambda: next(engines)))
    messages = iter(["primo", "secondo", None])
    _speech_worker(types.SimpleNamespace(get=lambda: next(messages)), "it")
    assert selected == [("voice", "italian"), ("voice", "italian")]
    assert spoken == ["secondo"]


def test_voice_falls_back_to_system_voice_when_target_unavailable():
    selected = []
    english = types.SimpleNamespace(id="default-en", name="English", languages=["en"])
    engine = types.SimpleNamespace(getProperty=lambda key: [english], setProperty=lambda *args: selected.append(args))
    _select_voice(engine, "it")
    assert selected == []
