"""Tests for component2_phonation.preprocessing (synthetic audio only)."""

import numpy as np
import pytest
import soundfile as sf

from component2_phonation.preprocessing import (
    ANALYSIS_WINDOW_SECONDS,
    MERGE_GAP_SECONDS,
    PEAK_TARGET,
    TARGET_SR,
    VowelTooShortError,
    _merge_segments,
    extract_preprocessed_features,
    preprocess_vowel,
)

from conftest import make_silence, make_vowel


def _write_wav(tmp_path, y, sr, name="clip.wav"):
    path = tmp_path / name
    sf.write(path, y, sr)
    return str(path)


def test_silence_returns_none(tmp_path):
    assert preprocess_vowel(_write_wav(tmp_path, make_silence(), 16000)) is None


def test_output_is_resampled_to_target_rate(tmp_path):
    path = _write_wav(tmp_path, make_vowel(sr=44100), 44100)
    clip_path, _ = preprocess_vowel(path, out_path=str(tmp_path / "out.wav"))
    info = sf.info(clip_path)
    assert info.samplerate == TARGET_SR
    assert info.channels == 1


def test_silence_trimmed_and_centred_window_kept(tmp_path):
    # 1 s silence + 3 s vowel + 1 s silence: vowel found at 1-4 s, and the
    # analysed window is its centred 2 s, i.e. 1.5-3.5 s.
    sr = 16000
    y = np.concatenate([make_silence(1.0, sr), make_vowel(duration_s=3.0, sr=sr), make_silence(1.0, sr)])
    clip_path, info = preprocess_vowel(_write_wav(tmp_path, y, sr), out_path=str(tmp_path / "out.wav"))
    assert abs(info["vowel_duration_seconds"] - 3.0) < 0.15
    assert abs(info["segment_start_seconds"] - 1.5) < 0.1
    assert info["segment_duration_seconds"] == ANALYSIS_WINDOW_SECONDS
    assert len(sf.read(clip_path)[0]) == int(ANALYSIS_WINDOW_SECONDS * TARGET_SR)


def test_vowel_shorter_than_window_is_rejected(tmp_path):
    sr = 16000
    y = np.concatenate([make_silence(1.0, sr), make_vowel(duration_s=1.2, sr=sr), make_silence(1.0, sr)])
    with pytest.raises(VowelTooShortError, match="held for only"):
        preprocess_vowel(_write_wav(tmp_path, y, sr))


def test_quiet_and_loud_recordings_end_up_at_the_same_peak(tmp_path):
    sr = 16000
    quiet = _write_wav(tmp_path, make_vowel(peak=0.05, sr=sr), sr, "quiet.wav")
    loud = _write_wav(tmp_path, make_vowel(peak=0.8, sr=sr), sr, "loud.wav")
    for path in (quiet, loud):
        clip_path, _ = preprocess_vowel(path, out_path=path + ".out.wav")
        y, _ = sf.read(clip_path)
        assert abs(np.max(np.abs(y)) - PEAK_TARGET) < 0.01


def test_short_voice_break_is_kept_inside_the_vowel(tmp_path):
    # A brief break mid-"aaa" (a PD sign) must not split the vowel in two.
    sr = 16000
    y = np.concatenate([make_vowel(duration_s=1.2, sr=sr), make_silence(0.1, sr),
                        make_vowel(duration_s=1.2, sr=sr)])
    _, info = preprocess_vowel(_write_wav(tmp_path, y, sr), out_path=str(tmp_path / "out.wav"))
    assert info["vowel_duration_seconds"] > 2.3


def test_merge_segments_joins_only_short_gaps():
    segs = [(0.0, 1.0, 1.0), (1.0 + MERGE_GAP_SECONDS / 2, 2.0, 0.0), (3.0, 3.5, 0.5)]
    merged = _merge_segments(segs, MERGE_GAP_SECONDS)
    assert [(round(s, 3), round(e, 3)) for s, e, _ in merged] == [(0.0, 2.0), (3.0, 3.5)]


def test_extract_preprocessed_features_on_a_tone(tmp_path):
    path = _write_wav(tmp_path, make_vowel(f0_hz=150.0, sr=44100), 44100)
    features, info = extract_preprocessed_features(path)
    assert features is not None
    assert abs(features["mean_f0"] - 150.0) < 5.0
    assert info["vowel_duration_seconds"] > 2.5
