"""Real media benchmark (media_benchmark.py): mixing, determinism, summary, one real run.

All audio here is real: the user's takes (tests/data/real_voice) and the real music /
speech clips in data/component1_media (skipped if that folder is missing).
"""

import copy
import math
from pathlib import Path

import librosa
import numpy as np
import pandas as pd
import pytest

from component1_robustness import media_benchmark as mb
from component1_robustness.config import REPO_ROOT, load_config
from component1_robustness.quality_metrics import rms_level

VOWEL = Path(__file__).parent / "data" / "real_voice" / "vowel_aaaa_1.wav"
MEDIA_DIR = REPO_ROOT / "data" / "component1_media"
needs_media = pytest.mark.skipif(not (MEDIA_DIR / "music").is_dir(), reason="data/component1_media not present")


def _real_pair():
    y, sr = librosa.load(VOWEL, sr=None, mono=True)
    music = sorted((MEDIA_DIR / "music").glob("*"))[0]
    m = librosa.load(music, sr=sr, mono=True)[0]
    return y, sr, m


@needs_media
@pytest.mark.parametrize("level", [20.0, 5.0, 0.0, -5.0])
def test_mix_hits_the_requested_voice_to_media_level(level):
    y, sr, m = _real_pair()
    segment = mb.media_segment(m, len(y), np.random.default_rng(0))
    mixed = mb.mix_media(y, segment, level)
    added = mixed - y
    measured = 20 * math.log10(rms_level(y) / rms_level(added))
    assert measured == pytest.approx(level, abs=0.1)   # tiny loss only where the mix clips
    assert np.abs(mixed).max() <= 1.0


@needs_media
def test_same_take_gets_the_same_media_every_run():
    y, sr, m = _real_pair()
    a = mb.media_segment(m, len(y), mb.mix_rng(42, VOWEL.name, "music"))
    b = mb.media_segment(m, len(y), mb.mix_rng(42, VOWEL.name, "music"))
    c = mb.media_segment(m, len(y), mb.mix_rng(42, VOWEL.name, "speech"))
    assert np.array_equal(a, b) and not np.array_equal(a, c)


def test_short_media_is_looped_to_the_take_length():
    y, sr = librosa.load(VOWEL, sr=None, mono=True)
    short = y[: len(y) // 3]
    assert len(mb.media_segment(short, len(y), np.random.default_rng(0))) == len(y)


def test_summary_counts_false_accepts_and_rejects():
    rows = [
        # passed & reliable, passed & unreliable (false accept), failed & reliable (false reject), failed & unreliable
        ("PASS", "ok", True), ("PASS", "ok", False), ("FAIL", "low_snr", True), ("FAIL", "low_snr", False),
    ]
    table = pd.DataFrame([{"task": "vowel", "take": f"t{i}", "media_kind": "music", "voice_to_media_db": 0.0,
                           "decision": d, "reason": r, "used": True, "reliable": rel}
                          for i, (d, r, rel) in enumerate(rows)])
    s = mb.summarise(table).iloc[0]
    assert (s["n"], s["pass_rate"], s["reliable_rate"]) == (4, 0.5, 0.5)
    assert (s["false_accept_rate"], s["false_reject_rate"]) == (0.5, 0.5)
    assert s["fail_reasons"] == "low_snr 2"


@needs_media
def test_one_real_take_runs_end_to_end():
    config = copy.deepcopy(load_config())
    config["media_benchmark"]["takes"] = {"vowel": [str(VOWEL.relative_to(REPO_ROOT))]}
    config["media_benchmark"]["levels_db"] = [20]
    table = mb.run_media_benchmark(config)
    assert list(table["media_kind"]) == ["clean", "music", "speech"]
    assert table["used"].all()
    # media 20 dB under a real held "aaaa": the gate passes it and Component 2 keeps its answer
    assert table["decision"].eq("PASS").all() and table["reliable"].all()
    assert "voice_to_media_db" in mb.summarise(table).columns
