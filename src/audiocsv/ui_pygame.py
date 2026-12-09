"""Keyboard- and mouse-driven interface built on pygame.

The window has no visual content: it captures keyboard and mouse input while
every piece of information is given by sound and speech. The decision logic
lives in :mod:`audiocsv.navigation`; this module only maps pygame events to it.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from .config import SonificationConfig
from .data import SonificationData, describe_dataset, describe_position
from .export import default_output_path, default_session_path, export_audio, save_config
from .i18n import tr
from .navigation import Navigator, ScanState, speed_from_key
from .realtime_audio import AudioEngine, MissingDependencyError
from .voice import Voice

try:
    import pygame
except ImportError as exc:  # pragma: no cover - depends on the environment
    raise MissingDependencyError(tr("missing_dependency", package="pygame")) from exc

FRAME_RATE = 60
# The automatic scan polls more often, so each change of point happens within 5 ms
# of its scheduled time instead of within one 60 Hz frame (17 ms).
SCAN_FRAME_RATE = 200


def _handle_ctrl_event(event: Any, voice: Voice) -> bool:
    is_key = event.type in (pygame.KEYDOWN, pygame.KEYUP)
    if is_key and (event.key in (pygame.K_LCTRL, pygame.K_RCTRL) or getattr(event, "mod", 0) & pygame.KMOD_CTRL):
        voice.interrupt()
        return True
    return False


def _ctrl_pressed() -> bool:
    try:
        keys = pygame.key.get_pressed()
        return bool(keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL])
    except Exception:
        return False


def _poll_ctrl(voice: Voice, previous: bool) -> bool:
    pressed = _ctrl_pressed()
    if pressed and not previous:
        voice.interrupt()
    return pressed


def _key_speed(key: int) -> int | None:
    return speed_from_key(key, pygame.K_0, pygame.K_KP0)


def automatic_scan(data: SonificationData, audio: AudioEngine, speed: int, voice: Voice, config: SonificationConfig) -> int:
    """Play every point in turn; return the speed in use when the scan ends."""
    voice.say(tr("scan_start"), interrupt=True)
    clock = pygame.time.Clock()
    scan = ScanState(data.n_points, speed, config, now=time.monotonic())
    audio.play_point(data, scan.position)
    ctrl = False
    while not scan.finished:
        ctrl = _poll_ctrl(voice, ctrl)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                audio.silence()
                raise KeyboardInterrupt
            if _handle_ctrl_event(event, voice) or event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_q:
                voice.say(tr("scan_stopped"), interrupt=True)
                audio.silence()
                return scan.speed
            if event.key == pygame.K_SPACE:
                if scan.toggle_pause(time.monotonic()):
                    audio.silence()
                    voice.say(tr("scan_paused"), interrupt=True)
                else:
                    voice.say(tr("scan_resumed"), interrupt=True)
                    audio.play_point(data, scan.position)
            new_speed = _key_speed(event.key)
            if new_speed is not None:
                scan.set_speed(new_speed, time.monotonic())
                voice.say(tr("speed_set", speed=new_speed), interrupt=True)
        position = scan.tick(time.monotonic())
        if position is not None:
            audio.play_point(data, position)
        clock.tick(SCAN_FRAME_RATE)
    audio.silence()
    voice.say(tr("scan_completed"), interrupt=True)
    return scan.speed


def step_by_step(data: SonificationData, audio: AudioEngine, voice: Voice) -> None:
    """Explore the points one at a time with keyboard or mouse."""
    voice.say(tr("step_mode"), interrupt=True)
    navigator = Navigator(data.n_points)
    audio.play_point(data, navigator.position)

    def move(forward: bool) -> None:
        moved = navigator.forward() if forward else navigator.backward()
        if not moved:
            audio.stop_current()
            voice.say(tr("end_of_data" if forward else "start_of_data"), interrupt=True)
        audio.play_point(data, navigator.position)

    def read_current() -> None:
        audio.stop_current()
        voice.say(describe_position(data, navigator.position), interrupt=True)
        audio.play_point(data, navigator.position)

    clock = pygame.time.Clock()
    ctrl = False
    running = True
    while running:
        ctrl = _poll_ctrl(voice, ctrl)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                raise KeyboardInterrupt
            if _handle_ctrl_event(event, voice):
                continue
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button in (3, 5):
                    move(True)
                elif event.button in (1, 4):
                    move(False)
                elif event.button == 2:
                    read_current()
            elif event.type == pygame.MOUSEWHEEL:
                if event.y < 0:
                    move(True)
                elif event.y > 0:
                    move(False)
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_f, pygame.K_RIGHT):
                    move(True)
                elif event.key in (pygame.K_d, pygame.K_LEFT):
                    move(False)
                elif event.key == pygame.K_i:
                    read_current()
                elif event.key == pygame.K_r:
                    audio.play_point(data, navigator.position)
                elif event.key == pygame.K_q:
                    running = False
        clock.tick(FRAME_RATE)
    audio.silence()
    voice.say(tr("back_to_menu"), interrupt=True)


def choose_speed(voice: Voice, current: int) -> int:
    """Ask for a new speed with a single key press."""
    voice.say(tr("speed_prompt", speed=current), interrupt=True)
    clock = pygame.time.Clock()
    ctrl = False
    while True:
        ctrl = _poll_ctrl(voice, ctrl)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                raise KeyboardInterrupt
            if _handle_ctrl_event(event, voice) or event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_ESCAPE, pygame.K_q):
                voice.say(tr("speed_cancelled"), interrupt=True)
                return current
            new_speed = _key_speed(event.key)
            if new_speed is not None:
                voice.say(tr("speed_changed", speed=new_speed), interrupt=True)
                return new_speed
            voice.say(tr("invalid_key"), interrupt=True)
        clock.tick(FRAME_RATE)


def _export_menu_wav(data: SonificationData, config: SonificationConfig, speed: int, destination: Path, voice: Voice) -> None:
    try:
        with TemporaryDirectory(dir=destination.parent) as directory:
            written = export_audio(data, config, speed, Path(directory) / destination.name)
            written.replace(destination)
        voice.say(tr("audio_exported", path=destination))
    except Exception as exc:
        voice.say(tr("export_error", error=exc))


def main_menu(data: SonificationData, audio: AudioEngine, voice: Voice, speed: int, config: SonificationConfig) -> int:
    """Run the main menu until the user quits; return the last speed."""
    menu = tr("main_menu")
    voice.say(menu, interrupt=True)
    clock = pygame.time.Clock()
    ctrl = False
    running = True
    export = None
    # Drain a pending export before the CLI closes the voice or exits.
    with ThreadPoolExecutor(max_workers=1) as worker:
        while running:
            ctrl = _poll_ctrl(voice, ctrl)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                if _handle_ctrl_event(event, voice) or event.type != pygame.KEYDOWN:
                    continue
                if event.key == pygame.K_s:
                    speed = automatic_scan(data, audio, speed, voice, config)
                    voice.say(menu, interrupt=True)
                elif event.key == pygame.K_p:
                    step_by_step(data, audio, voice)
                    voice.say(menu, interrupt=True)
                elif event.key == pygame.K_i:
                    voice.say(describe_dataset(data), interrupt=True)
                elif event.key == pygame.K_v:
                    speed = choose_speed(voice, speed)
                    voice.say(menu, interrupt=True)
                elif event.key == pygame.K_e:
                    if export is not None and not export.done():
                        voice.say(tr("export_in_progress"), interrupt=True)
                        continue
                    audio.silence()
                    destination = default_output_path(data)
                    voice.say(tr("export_started"), interrupt=True)
                    export = worker.submit(_export_menu_wav, data, config, speed, destination, voice)
                    voice.say(menu)
                elif event.key == pygame.K_c:
                    try:
                        written = save_config(config, data, speed, default_session_path(data))
                        voice.say(tr("config_saved", path=written), interrupt=True)
                    except Exception as exc:
                        voice.say(tr("config_save_error", error=exc), interrupt=True)
                    voice.say(menu)
                elif event.key == pygame.K_q:
                    running = False
                    break
            if running:
                clock.tick(FRAME_RATE)
        if export is not None and not export.done():
            voice.say(tr("export_waiting"))
    return speed


def init_pygame(config: SonificationConfig) -> None:
    """Open the (visually empty) window that receives keyboard and mouse input."""
    pygame.init()
    try:
        pygame.mixer.set_num_channels(config.pygame_channels)
    except pygame.error:  # pragma: no cover - no audio device
        pass
    flags = pygame.FULLSCREEN if config.fullscreen else 0
    pygame.display.set_mode((config.window_width, config.window_height), flags)
    pygame.display.set_caption(tr("window_title"))
