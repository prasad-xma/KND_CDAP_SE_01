"""Voice presence check: is someone actually speaking in the recording?

Why this exists: real laptop-mic takes with nobody speaking (steady room noise,
fan, mains hum) passed the old SNR/HNR rule, or were told "too much background
noise" when the truth was "no voice". Config v1.2-v1.4 tried Praat voicing
(rule A) and voice activity after noise reduction (rule B); on labelled real
takes both failed: room hum looked up to 87% "voiced", and noise reduction also
removed the user's real sustained vowel.

Rule (config v1.5), on the RAW audio:
    speech_band_contrast_db >= min_speech_band_contrast_db (6 dB)  -> voice present
    otherwise the take is flat (no voice starting/stopping):
        level_dbfs <  no_voice_max_level_dbfs (-30 dBFS) -> "no_voice"  (quiet room, nobody spoke)
        level_dbfs >= no_voice_max_level_dbfs             -> "low_snr"   (loud steady noise drowned the voice)

Labelled real takes, 2026-10-28 (laptop mic, Chrome): 10 silent takes had
contrast 2.3-3.4 dB at -36 to -43 dBFS; 3 voice takes had 11.1-15.0 dB.

Sustained-voice exception (config v1.9, voice_check.sustained_voice; off when the
section is absent, so older configs and the golden set behave exactly as before):
a vowel held from the first to the last moment has no quiet part, so it looks flat
even though it is clean voice. On the 81 real dataset vowels (AH, PD + HC), 40 were
flat (contrast 0.97-5.8 dB, level -7 to -15 dBFS) and were wrongly told "low_snr".
Those 40 had one unbroken voiced stretch of 1.48-6.88 s covering 83-99% of the take;
the 6 labelled silent app takes had at most 0.94 s covering at most 19%. A long
voiced stretch alone is not enough: the test suite's steady hum (110 Hz + harmonics)
and a vowel drowned in 0 dB noise both have one too. So a flat vowel take still
counts as voice only when ALL of these hold for its longest voiced stretch:
    longest_voiced_s >= min_longest_voiced_s (1.2 s)
    longest_voiced_s / duration >= min_coverage (0.5)
    pitch_spread_semitones >= min_pitch_spread_semitones (0.08)
        a human voice always wobbles: 40 flat vowels 0.12-6.56, user's takes 0.34-0.75;
        machine hum does not: test hum 0.035
    hnr_db >= min_hnr_db (4 dB; 5 dB until v1.14)
        40 flat vowels 8.7-23.3 dB, user's laptop takes 7.5-9.1 dB; 0 dB noise 1.7 dB;
        a real, very rough Parkinson's vowel (Italian PVS VA2GMIAOSVI44) ~4.5 dB
(jitter and speech-band energy share were also measured and did NOT separate them.)
Only applied to the vowel task (DDK has natural gaps, so a real DDK take is not flat).
PLACEHOLDERS: the hum and noise cases are synthetic test signals; re-check with real
takes of a fan / mains hum next to the microphone.

The pipeline applies this to a PASS and to a quality FAIL (low_snr / low_quality),
so a silent take is told "no voice" instead of "too noisy". Duration, clipping and
the gate's own "no_voice" precheck are left as they are.

Thresholds are PLACEHOLDERS calibrated on one device; recheck on phones (Phase 2).
"""

DEFAULT_VOICE_CHECK = {
    "min_speech_band_contrast_db": 6.0,
    "no_voice_max_level_dbfs": -30.0,
}

# Gate reasons the voice check may replace: a quality FAIL on a take with no voice
# is really "no voice". Hard-rule reasons (too_short, too_long, clipped) are kept.
OVERRIDABLE_REASONS = {"ok", "low_snr", "low_quality"}


def voice_check_config(config: dict) -> dict:
    """config["voice_check"] merged over DEFAULT_VOICE_CHECK."""
    return {**DEFAULT_VOICE_CHECK, **(config.get("voice_check") or {})}


def sustained_voice_config(config: dict) -> dict | None:
    """config["voice_check"]["sustained_voice"], or None when absent or disabled."""
    section = (config.get("voice_check") or {}).get("sustained_voice")
    if not section or not section.get("enabled", False):
        return None
    return section


def check_voice_presence(quality_raw: dict, config: dict, sustained: dict | None = None) -> dict:
    """Voice presence from the raw audio's quality metrics (a compute_quality() dict).

    sustained: {"longest_voiced_s", "duration_s", "pitch_spread_semitones", "hnr_db"} for a
    vowel take (task_check.sustained_voice_metrics), used only when the sustained_voice
    exception is enabled in the config.

    Returns the measured values, the thresholds, "passed", and "fail_reason"
    ("no_voice" or "low_snr" when not passed, else None). When the exception is enabled
    the result also says whether it applied ("passed_by": "contrast" or "sustained_voice").
    """
    c = voice_check_config(config)
    contrast = float(quality_raw["speech_band_contrast_db"])
    level = float(quality_raw["level_dbfs"])
    passed = contrast >= c["min_speech_band_contrast_db"]
    passed_by = "contrast" if passed else None

    exception = sustained_voice_config(config)
    extra = {}
    if exception is not None and sustained is not None:
        longest = float(sustained["longest_voiced_s"])
        coverage = longest / float(sustained["duration_s"]) if sustained["duration_s"] else 0.0
        spread = sustained.get("pitch_spread_semitones")
        hnr = sustained.get("hnr_db")
        if (not passed and longest >= exception["min_longest_voiced_s"]
                and coverage >= exception["min_coverage"]
                and spread is not None and spread >= exception["min_pitch_spread_semitones"]
                and hnr is not None and hnr >= exception["min_hnr_db"]):
            passed, passed_by = True, "sustained_voice"
        extra = {
            "longest_voiced_s": longest,
            "voiced_coverage": coverage,
            "pitch_spread_semitones": None if spread is None else float(spread),
            "hnr_db": None if hnr is None else float(hnr),
            "sustained_min_longest_voiced_s": float(exception["min_longest_voiced_s"]),
            "sustained_min_coverage": float(exception["min_coverage"]),
            "sustained_min_pitch_spread_semitones": float(exception["min_pitch_spread_semitones"]),
            "sustained_min_hnr_db": float(exception["min_hnr_db"]),
            "passed_by": passed_by,
        }

    if passed:
        fail_reason = None
    elif level < c["no_voice_max_level_dbfs"]:
        fail_reason = "no_voice"
    else:
        fail_reason = "low_snr"
    return {
        "speech_band_contrast_db": contrast,
        "level_dbfs": level,
        "min_speech_band_contrast_db": float(c["min_speech_band_contrast_db"]),
        "no_voice_max_level_dbfs": float(c["no_voice_max_level_dbfs"]),
        "passed": bool(passed),
        "fail_reason": fail_reason,
        **extra,
    }
