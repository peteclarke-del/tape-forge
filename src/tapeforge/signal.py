"""The recorded signal as a list of pulses, before any sample rate is chosen.

A pulse is a duration in seconds at one level: +1, -1, or 0 for silence.
Durations stay as floats until rendering, so rounding never accumulates.
"""

from dataclasses import dataclass

import numpy as np

from .errors import TapeError

LOW, SILENT, HIGH = -1, 0, 1

# A cassette cannot hold a steady level. A longer pulse keeps this much at each
# end, which preserves both edges, and is silent in between.
LONGEST_HOLD = 0.010
HOLD_END = 0.002

MAX_SECONDS = 3 * 60 * 60


@dataclass(frozen=True)
class Block:
    """Something worth naming on the tape, and where it starts."""

    start: float
    label: str


def cycles(*halves, level=HIGH):
    """A symbol made of pulses that alternate from the given level."""
    return [(half, level if index % 2 == 0 else -level) for index, half in enumerate(halves)]


class Signal:
    def __init__(self):
        self.level = LOW  # level the next pulse will have
        self.seconds = 0.0
        self.blocks = []
        self.notes = []
        self.load = ""  # how to load this tape, if not the usual way
        self.ntsc = None  # for a Commodore, which clock was used
        self._durations = []
        self._levels = []

    def mark(self, label):
        self.blocks.append(Block(self.seconds, label))

    def note(self, text):
        if text not in self.notes:
            self.notes.append(text)

    def add(self, durations, levels):
        durations = np.asarray(durations, dtype=np.float64)
        self.seconds += float(durations.sum())
        if self.seconds > MAX_SECONDS:
            raise TapeError("The tape would run for more than three hours; the image is probably damaged.")
        self._durations.append(durations)
        self._levels.append(np.asarray(levels, dtype=np.int8))

    def pulses(self, durations):
        """Add alternating pulses, starting at the current level."""
        count = len(durations)
        levels = np.full(count, self.level, dtype=np.int8)
        levels[1::2] = -self.level
        self.add(durations, levels)
        if count % 2:
            self.level = -self.level

    def symbols(self, indices, table):
        """Add one entry of the table, a list of (duration, level), for each index."""
        durations = np.array([duration for entry in table for duration, _ in entry])
        levels = np.array([level for entry in table for _, level in entry], dtype=np.int8)
        sizes = np.array([len(entry) for entry in table])
        starts = np.cumsum(sizes) - sizes
        indices = np.asarray(indices, dtype=np.int64)
        counts = sizes[indices]
        ends = np.cumsum(counts)
        if len(indices):
            at = np.arange(ends[-1]) + np.repeat(starts[indices] - ends + counts, counts)
            self.add(durations[at], levels[at])

    def tone(self, duration, count):
        if duration * count > MAX_SECONDS:
            raise TapeError("The tape would run for more than three hours; the image is probably damaged.")
        self.pulses(np.full(count, duration))

    def silence(self, seconds):
        if seconds > 0:
            self.add([seconds], [SILENT])

    def pause(self, seconds):
        """End a run of pulses cleanly, then go quiet and leave the level low."""
        if seconds > 0:
            hold = min(seconds, 0.001)
            self.add([hold], [self.level])
            self.silence(seconds - hold)
            self.level = LOW

    def finish(self):
        """Return (durations, levels) with no empty or repeated-level pulses."""
        if not self._durations:
            return np.zeros(0), np.zeros(0, dtype=np.int8)
        durations = np.concatenate(self._durations)
        levels = np.concatenate(self._levels)
        keep = durations > 0
        durations, levels = durations[keep], levels[keep]
        if not len(durations):
            return durations, levels
        starts = np.concatenate(([0], np.flatnonzero(np.diff(levels)) + 1))
        durations = np.add.reduceat(durations, starts)
        levels = levels[starts]

        held = (levels != SILENT) & (durations > LONGEST_HOLD)
        if held.any():
            first = np.cumsum(np.where(held, 3, 1)) - np.where(held, 3, 1)
            total = int(np.where(held, 3, 1).sum())
            out_d, out_l = np.zeros(total), np.zeros(total, dtype=np.int8)
            out_d[first], out_l[first] = np.where(held, HOLD_END, durations), levels
            at = first[held]
            out_d[at + 1] = durations[held] - 2 * HOLD_END
            out_d[at + 2], out_l[at + 2] = HOLD_END, levels[held]
            durations, levels = out_d, out_l
        return durations, levels
