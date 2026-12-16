"""Standard clinical voice measures, computed with Praat, independent of Components 2 and 3.

Used to judge enhancement against the CLEAN original take (compare_enhancement.py)
and to report, for every gated take, the voice measures and a measurement-confidence
SNR (pipeline.py). Not Component 2's or Component 3's code, so the gate is judged by
the measures voice research uses, not by one downstream model.

Measures (sustained vowel, over its steady part):
    f0_hz        mean F0 (Praat pitch, 75-500 Hz)
    jitter_pct   jitter (local), %       Praat voice report settings 0.0001/0.02/1.3
    shimmer_pct  shimmer (local), %      ... and 1.6
    hnr_db       mean HNR (cross-correlation), dB
    cpps_db      smoothed cepstral peak prominence, dB (PowerCepstrogram 60 Hz, 0.01 s,
                 5 kHz; Get CPPS with Praat's standard smoothing). The fit method is
                 "Robust", not Praat's default "Robust slow": it is ~300x faster
                 (0.09 s vs 26 s per take) and reads ~0.8 dB lower on a real take.
                 Always the same setting, so comparisons between versions are fair;
                 absolute values are not comparable with papers using the default.
The steady part is the longest voiced stretch (task_check's pitch track) with
TRIM_S cut from each end (onset and offset change naturally).

SNR (measurement confidence): voice power over the steady part vs noise power from a
noise-only sample (the room check clip when the app sends one, else the take's own
unvoiced samples). Voice research reports jitter and shimmer become unreliable when
the SNR is below 30 dB (Deliyski et al., J. Voice 2005; restated by Yousef & Hunter,
Bioengineering 2024), so RESEARCH_MIN_SNR_DB = 30 is reported next to it.
"""

from __future__ import annotations

import math

import numpy as np
import parselmouth
from parselmouth.praat import call

from component1_robustness.quality_metrics import rms_level
from component1_robustness.task_check import TIME_STEP_S, pitch_track, voiced_runs

PITCH_FLOOR_HZ = 75.0
PITCH_CEILING_HZ = 500.0
TRIM_S = 0.1
MIN_SEGMENT_S = 0.5
RESEARCH_MIN_SNR_DB = 30.0
MEASURES = ("f0_hz", "jitter_pct", "shimmer_pct", "hnr_db", "cpps_db")


def steady_segment(y: np.ndarray, sr: int) -> tuple[int, int] | None:
    """(start, stop) samples of the longest voiced stretch minus TRIM_S at each end."""
    runs = voiced_runs(pitch_track(y, sr))
    if not runs:
        return None
    first, last = max(runs, key=lambda r: r[1] - r[0])
    start = int((first * TIME_STEP_S + TRIM_S) * sr)
    stop = int(((last + 1) * TIME_STEP_S - TRIM_S) * sr)
    return (start, stop) if stop - start >= MIN_SEGMENT_S * sr else None


def voice_measures(y: np.ndarray, sr: int, segment: tuple[int, int] | None = None) -> dict | None:
    """The five measures over `segment` (default: this take's own steady part).

    Pass the CLEAN take's segment when comparing versions of one take, so every
    version is measured over the same stretch of time. None when there is no
    steady voiced part.
    """
    segment = segment or steady_segment(y, sr)
    if segment is None:
        return None
    part = np.asarray(y[segment[0]:segment[1]], dtype=np.float64)
    sound = parselmouth.Sound(part, sampling_frequency=sr)
    pitch = sound.to_pitch(time_step=0.01, pitch_floor=PITCH_FLOOR_HZ, pitch_ceiling=PITCH_CEILING_HZ)
    f0 = pitch.selected_array["frequency"]
    f0 = f0[f0 > 0]
    points = call(sound, "To PointProcess (periodic, cc)", PITCH_FLOOR_HZ, PITCH_CEILING_HZ)
    jitter = call(points, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shimmer = call([sound, points], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
    hnr = call(sound.to_harmonicity_cc(time_step=0.01, minimum_pitch=PITCH_FLOOR_HZ), "Get mean", 0, 0)
    cepstrogram = call(sound, "To PowerCepstrogram", 60, 0.01, 5000, 50)
    cpps = call(cepstrogram, "Get CPPS", "yes", 0.02, 0.0005, 60, 330, 0.05, "Parabolic",
                0.001, 0.05, "Exponential decay", "Robust")
    return {
        "f0_hz": float(np.mean(f0)) if len(f0) else math.nan,
        "jitter_pct": 100 * float(jitter),
        "shimmer_pct": 100 * float(shimmer),
        "hnr_db": float(hnr),
        "cpps_db": float(cpps),
    }


def measure_errors(measured: dict | None, clean: dict) -> dict:
    """How far each measure is from the clean take's: F0 in % of clean, the rest in their own units."""
    if measured is None:
        return {m: math.nan for m in MEASURES}
    errors = {m: abs(measured[m] - clean[m]) for m in MEASURES}
    errors["f0_hz"] = 100 * errors["f0_hz"] / clean["f0_hz"] if clean["f0_hz"] else math.nan
    return errors


def snr_db(y: np.ndarray, sr: int, noise: np.ndarray | None, segment: tuple[int, int] | None = None) -> float | None:
    """Voice power over the steady part vs the noise sample's power, in dB (None if either is missing)."""
    segment = segment or steady_segment(y, sr)
    return None if segment is None else voice_to_noise_db(y[segment[0]:segment[1]], noise)


def voiced_audio(y: np.ndarray, sr: int) -> np.ndarray | None:
    """The take's voiced stretches joined together (pa-ta-ka: its vowels). None if there are none."""
    runs = voiced_runs(pitch_track(y, sr))
    if not runs:
        return None
    return np.concatenate([y[int(first * TIME_STEP_S * sr):int((last + 1) * TIME_STEP_S * sr)]
                           for first, last in runs])


def voice_to_noise_db(voice: np.ndarray | None, noise: np.ndarray | None) -> float | None:
    """Power of voiced audio vs a noise sample, in dB (None if either is missing)."""
    if voice is None or len(voice) == 0 or noise is None or len(noise) == 0:
        return None
    if not np.any(noise):
        return math.inf
    voice_rms, noise_rms = rms_level(voice), rms_level(noise)
    # the voiced audio also contains the noise: subtract its power (floor: -30 dB,
    # where the "voice" is no louder than the noise sample)
    voice_power = max(voice_rms ** 2 - noise_rms ** 2, 1e-3 * noise_rms ** 2)
    return float(10 * math.log10(voice_power / noise_rms ** 2))
