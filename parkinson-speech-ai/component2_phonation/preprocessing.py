"""Audio preprocessing for Component 2's sustained-vowel ("aaa") task.

ONE function, `preprocess_vowel`, used for BOTH training and prediction, for
the same reason features.py is a single function: before this existed the
models were trained on whole raw recordings (leading/trailing silence
included, each file at its own sample rate and loudness) but the API scored a
cropped vowel clip, so the model saw different data at prediction time than
it was trained on.

Steps, in order:
  1. Decode any format to mono (common.audio_io.ensure_wav).
  2. Resample to TARGET_SR. Recordings arrive at 8 kHz (telephone datasets),
     44.1 kHz (phone mic) or 48 kHz; ZCR and pitch-tracking resolution depend
     on the rate, so features are only comparable at one fixed rate.
  3. Remove DC offset (some phone mics record a constant bias).
  4. Find the held vowel: Praat's continuous-voicing segments (see
     vowel_segmentation.find_vowel_segments), with segments separated by
     gaps of at most MERGE_GAP_SECONDS joined into one region, then keep the
     longest region. Joining short gaps matters: a PD voice can break for a
     moment mid-"aaa", and those breaks are part of the signal - taking only
     the longest unbroken run (the old API behaviour) would cut them out.
     Leading/trailing silence and stray sounds before/after the vowel are
     dropped.
  5. Fixed analysis window: the held vowel must last at least
     ANALYSIS_WINDOW_SECONDS, and only its centred ANALYSIS_WINDOW_SECONDS are
     kept (onset and offset, the least stable parts, fall outside). Without
     this, clip length varied 1.1-7.1 s and healthy clips were longer than
     PD ones (median 3.9 s vs 2.7 s); std_f0, max_f0 and std_rms grow with
     length, so the model could learn duration instead of voice quality.
     The app records a fixed 5 s, leaving room for the 2 s window.
  6. Peak-normalise the clip to PEAK_TARGET, so microphone gain and mouth-
     to-mic distance stop shifting the loudness-based features (mean_rms,
     std_rms). Jitter, shimmer and HNR are ratios and are unaffected.
"""

import os
import tempfile

import librosa
import numpy as np
import soundfile as sf

from common.audio_io import ensure_wav
from .vowel_segmentation import find_vowel_segments

TARGET_SR = 16000
PEAK_TARGET = 0.9
MERGE_GAP_SECONDS = 0.25
MIN_VOWEL_SECONDS = 0.15
ANALYSIS_WINDOW_SECONDS = 2.0
PREPROCESSING_VERSION = "v2-16k-merge0.25-win2.0-peak0.9"


class VowelTooShortError(ValueError):
    """The held vowel is shorter than ANALYSIS_WINDOW_SECONDS. str() is user-facing."""


def _merge_segments(segments, max_gap):
    """(start, end, dur) segments -> same, with gaps <= max_gap joined."""
    spans = sorted((s, e) for s, e, _ in segments)
    merged = []
    for s, e in spans:
        if merged and s - merged[-1][1] <= max_gap:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [(s, e, e - s) for s, e in merged]


def _write_temp_wav(y, sr):
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    sf.write(path, y, sr)
    return path


def find_held_vowel(audio_path):
    """Steps 1-4: returns (y, vowel_start, vowel_end) with y the DC-free
    TARGET_SR signal and the held-vowel region in seconds, or None if no
    vowel was found. Shared by preprocess_vowel and the augmentation
    experiment (which takes other windows from the same region)."""
    y, _ = librosa.load(ensure_wav(audio_path), sr=TARGET_SR, mono=True)
    if y.size == 0:
        return None
    y = y - np.mean(y)

    resampled_path = _write_temp_wav(y, TARGET_SR)
    try:
        segments = find_vowel_segments(resampled_path, min_duration=MIN_VOWEL_SECONDS)
    finally:
        os.remove(resampled_path)
    if not segments:
        return None

    vowel_start, vowel_end, _ = max(
        _merge_segments(segments, MERGE_GAP_SECONDS), key=lambda s: s[2]
    )
    return y, vowel_start, vowel_end


def preprocess_vowel(audio_path, out_path=None):
    """Preprocess one sustained-vowel recording.

    Returns (clip_path, info) where clip_path is a TARGET_SR mono wav of the
    centred ANALYSIS_WINDOW_SECONDS of the held vowel. info has
    segment_start/end/duration_seconds (the analysed window) and
    vowel_duration_seconds (how long the vowel was actually held).
    Returns None if no vowel at all was found; raises VowelTooShortError if
    one was found but is shorter than the window. The caller owns clip_path
    (delete it when done).
    """
    found = find_held_vowel(audio_path)
    if found is None:
        return None
    y, vowel_start, vowel_end = found
    vowel_duration = vowel_end - vowel_start
    if vowel_duration < ANALYSIS_WINDOW_SECONDS:
        raise VowelTooShortError(
            f"The 'aaa' sound was held for only {vowel_duration:.1f} s; at least "
            f"{ANALYSIS_WINDOW_SECONDS:.0f} s of steady 'aaa' is needed. Please take a "
            f"breath and hold 'aaa' steadily until the recording stops."
        )

    mid = (vowel_start + vowel_end) / 2
    start = mid - ANALYSIS_WINDOW_SECONDS / 2
    end = start + ANALYSIS_WINDOW_SECONDS
    duration = ANALYSIS_WINDOW_SECONDS
    clip = y[int(round(start * TARGET_SR)):int(round(start * TARGET_SR)) + int(ANALYSIS_WINDOW_SECONDS * TARGET_SR)]

    peak = np.max(np.abs(clip)) if clip.size else 0.0
    if peak <= 0:
        return None
    clip = clip * (PEAK_TARGET / peak)

    if out_path is None:
        clip_path = _write_temp_wav(clip, TARGET_SR)
    else:
        sf.write(out_path, clip, TARGET_SR)
        clip_path = out_path

    return clip_path, {
        "segment_start_seconds": round(start, 3),
        "segment_end_seconds": round(end, 3),
        "segment_duration_seconds": round(duration, 3),
        "vowel_duration_seconds": round(vowel_duration, 3),
    }


def extract_preprocessed_features(audio_path):
    """preprocess_vowel + extract_phonation_features, cleaning up the temp clip.

    Returns (features_dict, info) or (None, None) when no vowel/voicing is
    found; VowelTooShortError propagates.
    """
    from .features import extract_phonation_features

    result = preprocess_vowel(audio_path)
    if result is None:
        return None, None
    clip_path, info = result
    try:
        return extract_phonation_features(clip_path), info
    finally:
        os.remove(clip_path)
