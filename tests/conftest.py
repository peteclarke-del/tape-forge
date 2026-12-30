import wave

import numpy as np
import pytest

from tapeforge.convert import Options, Recording, load, write


@pytest.fixture
def record(tmp_path):
    """Convert a tape image and give back (samples, sample rate, tape)."""
    def go(data, name, options=None, **recording):
        source = tmp_path / name
        source.write_bytes(data)
        tape = load(source, options or Options())
        target = tmp_path / "out.wav"
        write(tape, target, Recording(**recording))
        with wave.open(str(target)) as wav:
            assert (wav.getnchannels(), wav.getsampwidth()) == (1, 2)
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
            return pcm, wav.getframerate(), tape
    return go
