"""Task check: did the user actually do the task, or just make some sound?

Why this exists: the quality gate judges HOW WELL a take was recorded, not WHAT
was said. Clear gibberish is a good-quality recording, so it passed (real app
take, 2026-10-28). Component 2 needs one steady "aaaa"; anything else gives it
features it was never trained on.

Vowel rule (config task_check.vowel), on the RAW audio, Praat pitch track
(10 ms frames, 70-400 Hz, gaps <= 0.10 s bridged):
    longest_voiced_s >= min_longest_voiced_s   one unbroken voiced stretch, i.e. a held vowel
    voiced_share     >= min_voiced_share       that stretch is most of the voicing in the take
    otherwise FAIL "wrong_task" ("say one steady 'aaaa'").
pitch_spread_semitones is recorded for information only: inside the longest stretch
it did not separate gibberish from real vowels (gibberish 3.5, real dataset vowels
up to 6.6 semitones), so it is not used to reject.

Calibration (scratch analysis, 2026-10-28):
    81 real sustained vowels (AH dataset, PD + HC): longest 1.31-7.16 s, share 0.58-1.00
        -> 0 of 81 rejected by the thresholds below
    user's real app takes (3): longest 1.84-3.47 s, share 0.98-1.00 -> pass
    user's doubtful take (1, not sure if gibberish): 1.48 s, share 0.90 -> pass
    user's gibberish take (1): longest 0.33 s, share 0.28 -> wrong_task
Thresholds sit below every real vowel, matching the gate's priority that good
recordings must pass. PLACEHOLDERS until more labelled wrong-task takes exist.

Silence is NOT this check's job: room hum can look voiced for 1-3 s. The voice
check (voice_check.py) catches silent takes first.

DDK rule (config task_check.ddk, v1.9; without that section DDK is reported as not
checked and always passes, as before). In "pa-ta-ka" every p/t/k briefly stops the
voice, so it never has one long voiced stretch; the likeliest wrong task, a vowel
said in the DDK step, does. A DDK take FAILS "wrong_task_ddk" when it looks like a
held vowel, i.e. ALL of:
    longest_voiced_s   >= min_held_voiced_s (1.2 s)
    held_coverage      >= min_held_coverage (0.45)   longest stretch / take duration
    beat_rate_hz       <  max_held_beat_rate_hz (3.0) syllable beats per second
The beat-rate condition is a safety margin for a slurred Parkinson's "pa-ta-ka" that
keeps voicing through the consonants: it still has a syllable rhythm.
Calibration (real recordings, 2026-12-15):
    6 real pa-ta-ka takes:  longest 0.50-1.53 s, coverage 0.06-0.30  -> 0 of 6 rejected
    16 real app vowel takes: longest 1.76-5.16 s, coverage 0.52-1.00 -> 16 of 16 caught
    81 AH dataset vowels:    longest 1.31-7.16 s, coverage 0.48-1.00 -> 76 of 81 caught
                             (the 5 missed have choppy voices, >= 3 beats/s)
Not checked: normal talking or gibberish in the DDK step (no labelled real examples
yet; syllable rate alone did not separate them), and no Parkinson's pa-ta-ka recordings
were available. PLACEHOLDERS until both exist.
"""

import librosa
import numpy as np
import parselmouth
import scipy.signal

from component1_robustness.quality_metrics import SPEECH_BAND_HZ

# Same pitch range as Component 2, taken from its feature extractor (one source of truth).
from component2_phonation.features import F0_MAX_HZ, F0_MIN_HZ

TIME_STEP_S = 0.01
MAX_GAP_S = 0.10          # short voicing dropouts inside one held vowel are bridged

DEFAULT_VOWEL_CHECK = {
    "min_longest_voiced_s": 1.0,
    "min_voiced_share": 0.5,
}
DEFAULT_DDK_CHECK = {
    "min_held_voiced_s": 1.2,
    "min_held_coverage": 0.45,
    "max_held_beat_rate_hz": 3.0,
}

# Syllable beats: peaks of the 300-3400 Hz (voice band) energy, 10 ms frames.
BEAT_PROMINENCE_DB = 4.0   # a beat rises at least this far above the dips around it
BEAT_FLOOR_DB = 25.0       # and is within this of the take's loudest frames (not room noise)
BEAT_MIN_GAP_S = 0.07      # at most ~14 beats per second


def task_check_config(config: dict) -> dict | None:
    """config["task_check"] with defaults filled in; None when absent or disabled.

    "ddk" is None unless config task_check.ddk.enabled is true.
    """
    section = config.get("task_check")
    if not section or not section.get("enabled", False):
        return None
    ddk = section.get("ddk")
    return {**section,
            "vowel": {**DEFAULT_VOWEL_CHECK, **(section.get("vowel") or {})},
            "ddk": {**DEFAULT_DDK_CHECK, **ddk} if ddk and ddk.get("enabled", False) else None}


def voiced_runs(f0: np.ndarray, time_step: float = TIME_STEP_S, max_gap_s: float = MAX_GAP_S) -> list[tuple[int, int]]:
    """(first, last) frame index of each voiced run (f0 > 0); gaps <= max_gap_s are bridged."""
    max_gap = int(round(max_gap_s / time_step))
    runs, start, last, gap = [], None, None, 0
    for i, voiced in enumerate(np.asarray(f0) > 0):
        if voiced:
            if start is None:
                start = i
            last, gap = i, 0
        elif start is not None:
            gap += 1
            if gap > max_gap:
                runs.append((start, last))
                start = None
    if start is not None:
        runs.append((start, last))
    return runs


def pitch_track(y: np.ndarray, sr: int) -> np.ndarray:
    """Praat F0 per 10 ms frame (0 = unvoiced). Also used by enhancement.noise_reference()."""
    sound = parselmouth.Sound(np.asarray(y, dtype=np.float64), sampling_frequency=sr)
    return sound.to_pitch(time_step=TIME_STEP_S, pitch_floor=F0_MIN_HZ,
                          pitch_ceiling=F0_MAX_HZ).selected_array["frequency"]


def vowel_task_metrics(y: np.ndarray, sr: int) -> dict:
    """Longest unbroken voiced stretch, its share of all voicing, and its pitch spread."""
    f0 = pitch_track(y, sr)
    runs = voiced_runs(f0)
    if not runs:
        return {"longest_voiced_s": 0.0, "voiced_share": 0.0, "n_voiced_runs": 0,
                "pitch_spread_semitones": None}
    lengths = [(b - a + 1) * TIME_STEP_S for a, b in runs]
    a, b = runs[int(np.argmax(lengths))]
    segment = f0[a:b + 1]
    segment = segment[segment > 0]
    semitones = 12.0 * np.log2(segment / np.median(segment))
    return {
        "longest_voiced_s": float(max(lengths)),
        "voiced_share": float(max(lengths) / sum(lengths)),
        "n_voiced_runs": len(runs),
        "pitch_spread_semitones": float(np.std(semitones)),
    }


def syllable_beats(y: np.ndarray, sr: int) -> tuple[int, float]:
    """Number of syllable beats and their rate (beats per second between the first and last)."""
    n_fft = int(2 ** np.ceil(np.log2(0.03 * sr)))
    spec = np.abs(librosa.stft(np.asarray(y, dtype=np.float32), n_fft=n_fft,
                               hop_length=int(TIME_STEP_S * sr), win_length=int(0.025 * sr))) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    energy = spec[(freqs >= SPEECH_BAND_HZ[0]) & (freqs <= SPEECH_BAND_HZ[1])].sum(axis=0)
    energy_db = 10 * np.log10(np.convolve(energy, np.ones(3) / 3, mode="same") + 1e-12)
    peaks, _ = scipy.signal.find_peaks(energy_db, prominence=BEAT_PROMINENCE_DB,
                                       distance=max(1, int(BEAT_MIN_GAP_S / TIME_STEP_S)))
    peaks = peaks[energy_db[peaks] >= np.percentile(energy_db, 99) - BEAT_FLOOR_DB]
    if len(peaks) < 2:
        return len(peaks), 0.0
    span = (peaks[-1] - peaks[0]) * TIME_STEP_S
    return len(peaks), float((len(peaks) - 1) / span)


def ddk_task_metrics(y: np.ndarray, sr: int) -> dict:
    """Does a DDK take look like a held vowel? Longest voiced stretch, its share of the
    take, and the syllable beat rate."""
    runs = voiced_runs(pitch_track(y, sr))
    longest = max(((b - a + 1) * TIME_STEP_S for a, b in runs), default=0.0)
    duration = len(y) / sr
    beats, rate = syllable_beats(y, sr)
    return {
        "longest_voiced_s": float(longest),
        "held_coverage": float(longest / duration) if duration else 0.0,
        "beat_count": int(beats),
        "beat_rate_hz": rate,
    }


def sustained_voice_metrics(y: np.ndarray, sr: int) -> dict:
    """The longest unbroken voiced stretch, for the voice check's sustained-voice exception.

    longest_voiced_s        length of the stretch
    pitch_spread_semitones  how much its pitch moves; a human voice always wobbles a little,
                            machine hum does not (None when nothing is voiced)
    hnr_db                  harmonics-to-noise ratio inside the stretch; low when the voice
                            is drowned in noise (None when the stretch is too short to measure)
    """
    metrics = vowel_task_metrics(y, sr)
    hnr = None
    f0 = pitch_track(y, sr)
    runs = voiced_runs(f0)
    if runs:
        a, b = max(runs, key=lambda r: r[1] - r[0])
        segment = np.asarray(y[int(a * TIME_STEP_S * sr):int((b + 1) * TIME_STEP_S * sr)], dtype=np.float64)
        if len(segment) >= int(0.1 * sr):
            harmonicity = parselmouth.Sound(segment, sampling_frequency=sr).to_harmonicity_cc(
                time_step=TIME_STEP_S, minimum_pitch=F0_MIN_HZ)
            values = harmonicity.values[harmonicity.values != -200]
            hnr = float(np.mean(values)) if len(values) else None
    return {
        "longest_voiced_s": metrics["longest_voiced_s"],
        "pitch_spread_semitones": metrics["pitch_spread_semitones"],
        "hnr_db": hnr,
    }


def check_task(y_raw: np.ndarray, sr: int, task: str, config: dict) -> dict | None:
    """Task check for one take. None when task_check is disabled in the config.

    Returns the measured values, the thresholds, "checked", "passed" and
    "fail_reason" ("wrong_task" for a vowel take, "wrong_task_ddk" for a DDK take that
    is a held vowel; None when passed).
    """
    c = task_check_config(config)
    if c is None:
        return None
    if task == "ddk" and c["ddk"] is not None:
        thresholds = c["ddk"]
        metrics = ddk_task_metrics(y_raw, sr)
        held_vowel = (metrics["longest_voiced_s"] >= thresholds["min_held_voiced_s"]
                      and metrics["held_coverage"] >= thresholds["min_held_coverage"]
                      and metrics["beat_rate_hz"] < thresholds["max_held_beat_rate_hz"])
        return {
            "task": task,
            "checked": True,
            **metrics,
            "min_held_voiced_s": float(thresholds["min_held_voiced_s"]),
            "min_held_coverage": float(thresholds["min_held_coverage"]),
            "max_held_beat_rate_hz": float(thresholds["max_held_beat_rate_hz"]),
            "passed": not held_vowel,
            "fail_reason": "wrong_task_ddk" if held_vowel else None,
        }
    if task != "vowel":
        return {"task": task, "checked": False, "passed": True, "fail_reason": None}
    thresholds = c["vowel"]
    metrics = vowel_task_metrics(y_raw, sr)
    passed = (metrics["longest_voiced_s"] >= thresholds["min_longest_voiced_s"]
              and metrics["voiced_share"] >= thresholds["min_voiced_share"])
    return {
        "task": task,
        "checked": True,
        **metrics,
        "min_longest_voiced_s": float(thresholds["min_longest_voiced_s"]),
        "min_voiced_share": float(thresholds["min_voiced_share"]),
        "passed": bool(passed),
        "fail_reason": None if passed else "wrong_task",
    }
