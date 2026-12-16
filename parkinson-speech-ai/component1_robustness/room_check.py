"""Room check: is the room quiet enough BEFORE the user records a take?

Why (step 5, media_benchmark.py): music or someone talking under a held vowel
changes Component 2's answer even when it is 20 dB below the voice, and inside
the take it cannot be told apart from natural differences between voices (no
single measure caught more than 7% of them at +20 dB or 19% at +10 dB without
rejecting a good take).
So the app records a short clip of the room with the user SILENT first, and
this check looks for sound there, where no voice is expected.

It reuses the voice check's speech-band measures (config voice_check) on that clip:
    contrast >= min_speech_band_contrast_db (6 dB)  -> FAIL "room_sound"
        (something that starts and stops is playing: TV, music, a video, people talking)
    else level >= no_voice_max_level_dbfs (-30 dBFS) -> FAIL "room_noisy"
        (steady loud noise: fan, air conditioner, traffic)
    else                                              -> PASS "quiet"
The first room_check.skip_start_s (0.3 s) are ignored: when the microphone switches
on, 2 of the 6 real silent takes had a jump there that measured 16-17 dB.

Calibration on 2 s windows (2026-12-15):
    6 real silent app takes (after the skip):  contrast 1.7-5.4 dB, level -40.0 to -36.2 dBFS -> all PASS
    real people talking (2 LibriSpeech clips): contrast >= 19.2 dB in every window -> all caught
    real music (3 tracks):                     drum & bass >= 13.3 dB (all caught); jazz 2% and
                                               orchestral 12% of windows below 6 dB (missed)
The margin between the quietest room (5.4 dB) and the threshold (6 dB) is small and
comes from one laptop mic: PLACEHOLDER until room clips from phones are collected.
"""

from __future__ import annotations

import numpy as np

from component1_robustness.quality_metrics import duration_s, mean_level_dbfs, speech_band_contrast_db
from component1_robustness.voice_check import voice_check_config

DEFAULT_ROOM_CHECK = {
    "skip_start_s": 0.3,
    "min_duration_s": 1.5,
}

ROOM_MESSAGES = {
    "quiet": "The room is quiet. You can start recording.",
    "room_sound": "We can hear something playing or someone talking. Please turn off the TV, music or "
                  "video, ask others to stay quiet, and check again.",
    "room_noisy": "The room is noisy (for example a fan or air conditioner). Please move somewhere "
                  "quieter, and check again.",
    "too_short": "The room check was too short. Please stay silent for the whole room check.",
}


def room_check_config(config: dict) -> dict:
    """config["room_check"] with defaults, plus the voice check thresholds it reuses."""
    voice = voice_check_config(config)
    return {**DEFAULT_ROOM_CHECK, **(config.get("room_check") or {}),
            "min_speech_band_contrast_db": float(voice["min_speech_band_contrast_db"]),
            "max_level_dbfs": float(voice["no_voice_max_level_dbfs"])}


def check_room(y: np.ndarray, sr: int, config: dict) -> dict:
    """Judge a clip of the room recorded while the user stays silent."""
    c = room_check_config(config)
    clip = np.asarray(y, dtype=np.float32)[int(c["skip_start_s"] * sr):]
    seconds = duration_s(clip, sr)
    result = {
        "duration_s": seconds,
        "skip_start_s": float(c["skip_start_s"]),
        "min_duration_s": float(c["min_duration_s"]),
        "min_speech_band_contrast_db": c["min_speech_band_contrast_db"],
        "max_level_dbfs": c["max_level_dbfs"],
    }
    if seconds < c["min_duration_s"]:
        reason, contrast, level = "too_short", None, None
    else:
        contrast = speech_band_contrast_db(clip, sr)
        level = mean_level_dbfs(clip)
        if contrast >= c["min_speech_band_contrast_db"]:
            reason = "room_sound"
        elif level >= c["max_level_dbfs"]:
            reason = "room_noisy"
        else:
            reason = "quiet"
    return {
        "decision": "PASS" if reason == "quiet" else "FAIL",
        "reason": reason,
        "user_message": ROOM_MESSAGES[reason],
        "speech_band_contrast_db": contrast,
        "level_dbfs": level,
        **result,
    }
