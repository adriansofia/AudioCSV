"""Asynchronous speech synthesis.

Speech runs in a separate process with ``pyttsx3`` so that long sentences never
block the audio or the keyboard. Every message is also printed, so the program
remains usable with a screen reader that reads the terminal, or with speech
disabled (``--no-voice``). Interrupting speech (the Control key) restarts the
worker process, which is the only reliable way to silence every pyttsx3
backend immediately.
"""

from __future__ import annotations

import multiprocessing
import queue
import re
import threading
from contextlib import suppress
from typing import Any

from .i18n import get_language, tr

# How long the first start waits for the speech engine to report that it works.
STARTUP_TIMEOUT_S = 5.0

_VOICE_LANGUAGE_NAMES = {"en": {"en", "eng", "english"}, "it": {"it", "ita", "italian", "italiano"}}


def _voice_language_tokens(value: bytes | str) -> list[str]:
    # eSpeak may prefix a language tag with a priority byte.
    text = value.decode("utf-8", errors="ignore") if isinstance(value, bytes) else str(value)
    return re.findall(r"[a-z]+", text.lower())


def _select_voice(engine: Any, language: str) -> None:
    names = _VOICE_LANGUAGE_NAMES[language]
    with suppress(Exception):
        tagged = []
        inferred = []
        for voice in engine.getProperty("voices"):
            tags = voice.languages or ()
            if isinstance(tags, (str, bytes)):
                tags = (tags,)
            if any(names.intersection(_voice_language_tokens(tag)[:1]) for tag in tags):
                tagged.append(voice.id)
            elif not tags and names.intersection(_voice_language_tokens(voice.id) + _voice_language_tokens(voice.name)):
                inferred.append(voice.id)
        candidates = tagged or inferred
        if candidates and engine.getProperty("voice") not in candidates:
            engine.setProperty("voice", candidates[0])


def _report(status: Any, message: str | None) -> None:
    if status is not None:
        with suppress(Exception):
            status.put(message)


def _speech_worker(messages: Any, language: str, status: Any = None) -> None:
    """Body of the speech process; must stay a top-level function to be picklable.

    ``status`` receives ``None`` once the engine works, or the reason why it does not,
    so that a user who relies on speech is told instead of left in silence.
    """
    engine = None
    try:
        import pyttsx3

        def make_engine() -> Any:
            speech = pyttsx3.init()
            _select_voice(speech, language)
            return speech

        try:
            engine = make_engine()
        except Exception as exc:
            _report(status, f"{type(exc).__name__}: {exc}")
            return
        _report(status, None)
        while True:
            text = messages.get()
            if text is None:
                break
            try:
                engine.say(str(text))
                engine.runAndWait()
            except Exception:
                try:
                    engine.stop()
                except Exception:
                    pass
                try:
                    engine = make_engine()
                except Exception:
                    break
    except ImportError as exc:
        _report(status, f"{type(exc).__name__}: {exc}")
    except Exception:
        pass
    finally:
        if engine is not None:
            try:
                engine.stop()
            except Exception:
                pass


class Voice:
    """Speech output with a persistent worker process and immediate interruption.

    Parameters
    ----------
    active
        If ``False``, messages are only printed.
    """

    def __init__(self, active: bool = True) -> None:
        self.active = active
        self._language = get_language()
        self._lock = threading.RLock()
        self._closed = False
        self._queue: Any = None
        self._status: Any = None
        self._process: multiprocessing.Process | None = None
        if self.active:
            self._start_locked()
            self._check_startup()

    def _check_startup(self) -> None:
        """Wait briefly for the speech engine; warn and fall back to printing if it fails."""
        try:
            error = self._status.get(timeout=STARTUP_TIMEOUT_S)
        except Exception:
            return  # slow start: assume it works, as before
        if error:
            print(tr("voice_unavailable", error=error))
            with self._lock:
                self._stop_locked()
                self.active = False

    def _start_locked(self) -> None:
        if self._closed or not self.active:
            return
        if self._process is not None and self._process.is_alive():
            return
        self._queue = multiprocessing.Queue()
        self._status = multiprocessing.Queue()
        self._process = multiprocessing.Process(
            target=_speech_worker, args=(self._queue, self._language, self._status), daemon=True
        )
        self._process.start()

    def _drain_locked(self) -> None:
        if self._queue is None:
            return
        try:
            while True:
                self._queue.get_nowait()
        except queue.Empty:
            pass
        except Exception:
            pass

    def _stop_locked(self) -> None:
        process = self._process
        self._process = None
        if process is not None and process.is_alive():
            try:
                process.terminate()
                process.join(timeout=0.4)
                if process.is_alive():
                    process.kill()
                    process.join(timeout=0.4)
            except Exception:
                pass
        if self._queue is not None:
            try:
                self._queue.close()
                self._queue.join_thread()
            except Exception:
                pass
            self._queue = None

    def say(self, text: str, interrupt: bool = False) -> None:
        """Print ``text`` and speak it; with ``interrupt`` stop current speech first."""
        print(text)
        if not self.active:
            return
        with self._lock:
            if self._closed:
                return
            if interrupt:
                self._drain_locked()
                self._stop_locked()
            self._start_locked()
            if self._queue is not None:
                try:
                    self._queue.put(str(text))
                except Exception:
                    self._stop_locked()
                    self._start_locked()
                    if self._queue is not None:
                        try:
                            self._queue.put(str(text))
                        except Exception:
                            pass

    def clear_queue(self) -> None:
        """Drop messages that have not been spoken yet."""
        with self._lock:
            self._drain_locked()

    def interrupt(self, silent: bool = False) -> None:
        """Stop speaking immediately."""
        if not self.active:
            return
        with self._lock:
            if self._closed:
                return
            self._drain_locked()
            self._stop_locked()
            self._start_locked()
        if not silent:
            print(tr("voice_interrupted"))

    def close(self) -> None:
        """Finish pending speech briefly, then stop the worker process."""
        if not self.active:
            return
        with self._lock:
            self._closed = True
            if self._queue is not None:
                try:
                    self._queue.put(None)
                except Exception:
                    pass
            process = self._process
        if process is not None:
            try:
                process.join(timeout=1.0)
            except Exception:
                pass
        with self._lock:
            self._stop_locked()
