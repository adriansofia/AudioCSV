"""Navigation logic of the interactive interface, independent of pygame.

The pygame module only translates key presses into calls to these classes and
their results into sound and speech. Keeping the logic here makes it testable
without a display or an audio device.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import SonificationConfig
from .synthesis import step_duration_ms


@dataclass
class Navigator:
    """Step-by-step position in a series of ``n_points`` points."""

    n_points: int
    position: int = 0

    def forward(self) -> bool:
        """Move one point forward; return ``False`` at the last point."""
        if self.position >= self.n_points - 1:
            return False
        self.position += 1
        return True

    def backward(self) -> bool:
        """Move one point back; return ``False`` at the first point."""
        if self.position <= 0:
            return False
        self.position -= 1
        return True


@dataclass
class ScanState:
    """Timing of the automatic scan.

    Times are in seconds from a monotonic clock. Each point is held for
    ``base_duration_ms / speed``. Every method returns the position that must
    start sounding now, or ``None`` if nothing changes.

    AudioCSV 0.1 scheduled the first change for the moment the scan started, so
    the first point (and the current point after a pause) was cut short after a
    single frame. Here every point is held for its full duration.

    Changes are scheduled on a fixed grid (``next_change += step``) rather than
    from the moment a frame happens to be processed, so the delay of the display
    loop (up to one frame, about 17 ms) does not accumulate and the scan keeps the
    same rhythm as the exported files. If the loop falls behind by more than a
    whole step (for example while the system is busy), the grid restarts from now
    instead of rushing through the points it missed.
    """

    n_points: int
    speed: int
    config: SonificationConfig
    now: float
    position: int = 0
    paused: bool = False
    finished: bool = False
    next_change: float = field(init=False)

    def __post_init__(self) -> None:
        self.next_change = self.now + self.step_seconds

    @property
    def step_seconds(self) -> float:
        """Duration of one point at the current speed."""
        return step_duration_ms(self.speed, self.config) / 1000.0

    def tick(self, now: float) -> int | None:
        """Advance the scan; return the new position, if any."""
        if self.paused or self.finished or now < self.next_change:
            return None
        self.position += 1
        if self.position >= self.n_points:
            self.position = self.n_points - 1
            self.finished = True
            return None
        self.next_change += self.step_seconds
        if self.next_change <= now:
            self.next_change = now + self.step_seconds
        return self.position

    def toggle_pause(self, now: float) -> bool:
        """Pause or resume; return ``True`` if the scan is now paused.

        On resume the current point is played again for a full step.
        """
        self.paused = not self.paused
        if not self.paused:
            self.next_change = now + self.step_seconds
        return self.paused

    def set_speed(self, speed: int, now: float) -> None:
        """Change speed; the current point is held for a full step at the new speed."""
        self.speed = max(1, min(6, int(speed)))
        self.next_change = now + self.step_seconds


def speed_from_key(key: int, digit_zero: int, keypad_zero: int) -> int | None:
    """Return 1-6 if ``key`` is a digit 1-6 on the main keyboard or the keypad."""
    if digit_zero + 1 <= key <= digit_zero + 6:
        return key - digit_zero
    # SDL orders keypad 1 through 9 before keypad 0.
    keypad_one = keypad_zero - 9
    if keypad_one <= key <= keypad_one + 5:
        return key - keypad_one + 1
    return None
