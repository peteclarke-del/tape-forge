"""Run one piece of work in a thread, and let the window look in on it."""

import threading

from ..errors import TapeError


class Stopped(Exception):
    pass


class Job:
    """work(job) runs in a thread, which only replaces the fraction done."""

    def __init__(self, work):
        self.fraction = 0.0
        self.result, self.error, self.stopped = None, None, False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(work,), name="work")

    def start(self):
        self._thread.start()

    def _run(self, work):
        try:
            self.result = work(self)
        except Stopped:
            self.stopped = True
        except TapeError as error:
            self.error = str(error)
        except Exception as error:  # the window must hear of it, or it would wait for ever
            self.error = f"Unexpected {type(error).__name__}: {error}"
            raise

    @property
    def running(self):
        return self._thread.is_alive()

    def stop(self):
        self._stop.set()

    def progress(self, fraction):
        self.fraction = fraction
        if self._stop.is_set():
            raise Stopped
