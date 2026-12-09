"""Real-time playback with pyo.

The engine plays the same frequencies, timbres, pan law and reference tone used
by the exporters, so what users hear interactively matches the exported files.
Every tone starts and stops with the same short fade (``fade_ms``) as the
exported tones: stopping an oscillator in the middle of a cycle would produce a
click at every change of point, which listeners could mistake for data.
pyo is imported only when playback starts, so the rest of AudioCSV works
without it.
"""

from __future__ import annotations

import math
from typing import Any

from .config import SonificationConfig
from .data import SonificationData
from .i18n import tr
from .mapping import pan_gains

# pyo LFO waveform codes; sine uses pyo.Sine directly.
PYO_LFO_TYPES = {"sawtooth": 0, "square": 2, "triangle": 3}
# Groups of fading tones kept alive; each group lasts at least one step, far longer than a fade.
RELEASED_GROUPS_KEPT = 4


class MissingDependencyError(ImportError):
    """An optional package required for interactive use is not installed."""


def _import_pyo() -> Any:
    try:
        import pyo
    except ImportError as exc:
        raise MissingDependencyError(tr("missing_dependency", package="pyo")) from exc
    return pyo


class AudioEngine:
    """Real-time tone generator for the interactive interface."""

    def __init__(self, config: SonificationConfig) -> None:
        self.config = config
        self.server: Any = None
        self._voices: list[Any] = []
        self._envelopes: list[Any] = []
        self._releasing: list[list[Any]] = []
        self._reference: list[Any] = []
        self._reference_envelopes: list[Any] = []
        self.active = False

    def start(self) -> None:
        """Boot the pyo audio server."""
        if self.active:
            return
        pyo = _import_pyo()
        self.server = pyo.Server().boot()
        self.server.start()
        self.active = True

    def stop(self) -> None:
        """Stop all sound and shut the audio server down."""
        self.stop_current()
        self.stop_reference()
        self._releasing = []
        if self.server is not None:
            try:
                self.server.stop()
                self.server.shutdown()
            except Exception:
                pass
        self.server = None
        self.active = False

    def _envelope(self, pyo: Any) -> Any:
        fade = max(self.config.fade_ms, 0.0) / 1000.0
        return pyo.Fader(fadein=fade, fadeout=fade, dur=0).play()

    def _oscillator(self, pyo: Any, kind: str, frequency: float, gain: Any) -> Any:
        if kind == "sine":
            return pyo.Sine(freq=frequency, mul=gain)
        return pyo.LFO(freq=frequency, type=PYO_LFO_TYPES[kind], mul=gain)

    def play_point(self, data: SonificationData, position: int) -> None:
        """Play the tones of one point until the next call or :meth:`stop_current`."""
        if not self.active:
            self.start()
        pyo = _import_pyo()
        self.stop_current()
        left_gain, right_gain = pan_gains(float(data.pan[position]), self.config.pan_law)
        has_reference = data.reference_frequency is not None and self.config.reference_level > 0
        share = (1.0 - self.config.reference_level if has_reference else 1.0) / len(data.series)
        envelope = None
        for index, series in enumerate(data.series):
            frequency = float(series.frequencies[position])
            if math.isnan(frequency):
                continue
            if envelope is None:
                envelope = self._envelope(pyo)
                self._envelopes.append(envelope)
            kind = self.config.timbres[index % len(self.config.timbres)]
            for channel, gain in ((0, float(left_gain)), (1, float(right_gain))):
                voice = self._oscillator(pyo, kind, frequency, envelope * (self.config.volume * share * gain))
                self._voices.append(voice.out(channel))
        if has_reference and not self._reference:
            self.start_reference(data)

    def start_reference(self, data: SonificationData) -> None:
        """Start the soft reference tone, if the data define one."""
        if data.reference_frequency is None or self._reference:
            return
        pyo = _import_pyo()
        left, right = pan_gains(0.5, self.config.pan_law)
        level = self.config.volume * self.config.reference_level
        envelope = self._envelope(pyo)
        self._reference_envelopes.append(envelope)
        for channel, gain in ((0, float(left)), (1, float(right))):
            tone = pyo.Sine(freq=float(data.reference_frequency), mul=envelope * (level * gain))
            self._reference.append(tone.out(channel))

    def _release(self, envelopes: list[Any], tones: list[Any]) -> None:
        # Fader.stop() starts the fade-out. The tones must stay alive until it has ended,
        # so the last few released groups are kept and older (long silent) ones are freed.
        for envelope in envelopes:
            try:
                envelope.stop()
            except Exception:
                pass
        self._releasing = [*self._releasing[-(RELEASED_GROUPS_KEPT - 1) :], envelopes + tones]

    def stop_reference(self) -> None:
        """Silence the reference tone with a short fade."""
        if self._reference:
            self._release(self._reference_envelopes, self._reference)
        self._reference = []
        self._reference_envelopes = []

    def silence(self) -> None:
        """Silence both the current point and the reference tone."""
        self.stop_current()
        self.stop_reference()

    def stop_current(self) -> None:
        """Silence the tones of the current point with a short fade."""
        if self._voices:
            self._release(self._envelopes, self._voices)
        self._voices = []
        self._envelopes = []
