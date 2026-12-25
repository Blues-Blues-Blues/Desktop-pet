"""One manually started interval per deadline, in monotonic milliseconds."""
from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class PhaseCompletion:
    phase: str
    next_phase: str


class PomodoroTimer:
    def __init__(self, focus_duration_ms=1_500_000, short_break_duration_ms=300_000,
                 long_break_duration_ms=900_000, focuses_per_cycle=4):
        self.durations = dict(focus=focus_duration_ms, short_break=short_break_duration_ms,
                              long_break=long_break_duration_ms)
        self.focuses_per_cycle = focuses_per_cycle
        self.phase = "focus"
        self.status = "ready"
        self.completed_focus_count = 0
        self.last_completed_phase = None
        self.deadline_ms = self.paused_remaining_ms = self.active_duration_ms = None

    def duration_ms_for(self, phase: str) -> int:
        return self.durations[phase]

    def configure(self, settings):
        for phase in self.durations:
            self.durations[phase] = getattr(settings, phase + "_minutes") * 60_000

    def remaining_ms(self, now_ms: float) -> float:
        if self.status == "running":
            # Adding then subtracting fractional clock readings can add a fraction of a ms.
            return min(self.active_duration_ms, max(0, self.deadline_ms - now_ms))
        if self.status == "paused":
            return self.paused_remaining_ms
        return self.duration_ms_for(self.phase)

    def display(self, now_ms):
        minutes, seconds = divmod(ceil(self.remaining_ms(now_ms) / 1000), 60)
        return f"{minutes:02}:{seconds:02}"

    def start(self, now_ms):
        if self.status == "ready":
            self.last_completed_phase = None
            self.active_duration_ms = self.duration_ms_for(self.phase)
            self.deadline_ms = now_ms + self.active_duration_ms
            self.status = "running"

    def pause(self, now_ms):
        if self.status == "running" and not self.update(now_ms):
            self.paused_remaining_ms = self.remaining_ms(now_ms)
            self.deadline_ms = None
            self.status = "paused"

    def resume(self, now_ms):
        if self.status == "paused":
            self.deadline_ms = now_ms + self.paused_remaining_ms
            self.paused_remaining_ms = None
            self.status = "running"

    def stop(self):
        self.status = "ready"
        self.deadline_ms = self.paused_remaining_ms = self.active_duration_ms = None

    def update(self, now_ms: float) -> PhaseCompletion | None:
        if self.status != "running" or now_ms < self.deadline_ms:
            return None
        self.stop()
        self.last_completed_phase = self.phase
        if self.phase == "focus":
            self.completed_focus_count += 1
            self.phase = ("long_break" if self.completed_focus_count == self.focuses_per_cycle
                          else "short_break")
        else:
            if self.phase == "long_break":
                self.completed_focus_count = 0
            self.phase = "focus"
        return PhaseCompletion(self.last_completed_phase, self.phase)
