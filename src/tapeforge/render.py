"""Pulses to 16-bit mono PCM."""

import os
import tempfile
import wave
from pathlib import Path

import numpy as np

from .errors import TapeError

SHAPES = ("square", "sine")
CHUNK = 1 << 19


def samples(durations, levels, rate=44100, shape="square", volume=0.8, invert=False):
    """Yield int16 arrays.

    Square: each sample is the average of the wave over that sample's time, so
    an edge between two samples still lands in the right place. Sine: each pulse
    is half a sine wave that crosses zero exactly on the pulse's edges.
    """
    if shape not in SHAPES:
        raise ValueError(shape)
    if not len(durations):
        return
    edges = np.concatenate(([0.0], np.cumsum(durations)))
    peak = 32767 * volume * (-1 if invert else 1)
    total = int(np.ceil(edges[-1] * rate))
    area = np.concatenate(([0.0], np.cumsum(durations * levels)))
    for begin in range(0, total, CHUNK):
        end = min(begin + CHUNK, total)
        if shape == "square":
            times = np.arange(begin, end + 1) / rate
        else:
            times = (np.arange(begin, end) + 0.5) / rate
        lo = max(int(np.searchsorted(edges, times[0], "right")) - 1, 0)
        hi = int(np.searchsorted(edges, times[-1], "left")) + 1
        if shape == "square":
            wanted = np.diff(np.interp(times, edges[lo:hi], area[lo:hi])) * rate
        else:
            index = np.searchsorted(edges[lo:hi], times, "right") - 1 + lo
            index = np.minimum(index, len(durations) - 1)
            within = np.clip((times - edges[index]) / durations[index], 0, 1)
            wanted = levels[index] * np.sin(np.pi * within)
        yield np.rint(np.clip(wanted, -1, 1) * peak).astype("<i2")


def write_wav(path, durations, levels, rate=44100, progress=None, **options):
    """Write a WAV file. The target only appears once it is complete."""
    path = Path(path)
    total = max(int(np.ceil(durations.sum() * rate)), 1)
    done = 0
    try:
        handle, partial = tempfile.mkstemp(dir=path.parent, prefix=".tapeforge-", suffix=".wav")
    except OSError as error:
        raise TapeError(f"Cannot write to {path.parent}: {error.strerror}") from error
    try:
        with os.fdopen(handle, "wb") as raw, wave.open(raw, "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            for part in samples(durations, levels, rate, **options):
                out.writeframes(part.tobytes())
                done += len(part)
                if progress:
                    progress(done / total)
        umask = os.umask(0)
        os.umask(umask)
        os.chmod(partial, 0o666 & ~umask)
        os.replace(partial, path)
    except OSError as error:
        raise TapeError(f"Cannot write {path}: {error.strerror}") from error
    finally:
        if os.path.exists(partial):
            os.unlink(partial)
