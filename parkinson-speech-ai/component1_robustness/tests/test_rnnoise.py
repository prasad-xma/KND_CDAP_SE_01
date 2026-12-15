"""RNNoise (enhancement.rnnoise), the proposal's generic baseline, on REAL recordings only.
Skipped when the optional package pyrnnoise is not installed."""

from pathlib import Path

import librosa
import numpy as np
import pytest

from component1_robustness import compare_enhancement as ce
from component1_robustness.enhancement import enhance, method_available

pytestmark = pytest.mark.skipif(not method_available("rnnoise"), reason="pyrnnoise not installed")

DATA = Path(__file__).parent / "data"
VOWEL = DATA / "real_voice" / "vowel_aaaa_1.wav"
SILENT = DATA / "real_no_speech" / "vowel_take_1.wav"


def _load(path, sr=None):
    return librosa.load(path, sr=sr, mono=True)


@pytest.mark.parametrize("sr", [None, 16000, 8000])   # the take's own rate, and the dataset rates
def test_same_length_and_finite(sr):
    y, rate = _load(VOWEL, sr)
    out = enhance(y, rate, "rnnoise", 0)
    assert len(out) == len(y) and np.all(np.isfinite(out))


def test_output_lines_up_with_the_input():
    """RNNoise delays by two 10 ms frames; after removing it the take lines up (< 0.2 ms)."""
    y, sr = _load(VOWEL)
    out = enhance(y, sr, "rnnoise", 0)
    part = slice(sr, 2 * sr)
    lag = np.argmax(np.correlate(out[part], y[part], "full")) - (sr - 1)
    assert abs(lag) / sr < 0.0002


def test_same_input_twice_identical_output():
    y, sr = _load(VOWEL)
    np.testing.assert_array_equal(enhance(y, sr, "rnnoise", 0), enhance(y, sr, "rnnoise", 0))


def test_quiet_room_is_made_quieter_and_voice_is_kept():
    room, sr = _load(SILENT)
    voice, vsr = _load(VOWEL)
    room_out, voice_out = enhance(room, sr, "rnnoise", 0), enhance(voice, vsr, "rnnoise", 0)
    rms = lambda x: np.sqrt(np.mean(np.square(x)))
    assert rms(room_out) < rms(room)
    assert rms(voice_out) > 0.3 * rms(voice)


def test_evaluation_includes_the_proposal_baseline():
    assert "rnnoise (proposal baseline)" in dict(ce.available_methods())
