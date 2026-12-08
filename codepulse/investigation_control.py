"""Cooperative deadlines and cancellation for bounded source investigations."""
import threading
import time


class InvestigationStopped(Exception):
    def __init__(self, state, message):
        super().__init__(message)
        self.state = state


class InvestigationControl:
    def __init__(self, seconds=180, progress=None):
        self.started = time.monotonic()
        self.deadline = self.started + seconds
        self.cancelled = threading.Event()
        self.progress = progress or (lambda *args: None)

    def check(self):
        if self.cancelled.is_set():
            raise InvestigationStopped('cancelled', 'Investigation cancelled. Your repository was not modified.')
        if time.monotonic() >= self.deadline:
            raise InvestigationStopped('timed_out', 'Investigation reached its time limit. Try a narrower question or turn off model-selected steps.')

    def remaining(self, limit=180):
        self.check()
        return max(1, min(limit, int(self.deadline-time.monotonic())))

    def update(self, stage, percent, message):
        self.check()
        self.progress(stage, percent, message)
