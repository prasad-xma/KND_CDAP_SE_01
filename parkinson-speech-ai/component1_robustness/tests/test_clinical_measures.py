"""Clinical voice measures, the measurement SNR and the room-clip noise reduction, on REAL
recordings only: the user's app takes, the AH studio vowels (skipped if not downloaded) and
the user's real room noise (the silent takes), mixed at set levels with the user's permission.
"""

import copy
import math
from pathlib import Path

import jsonschema
import librosa
import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from component1_robustness import api, compare_enhancement as ce, media_benchmark as mb
from component1_robustness.clinical_measures import (
    MEASURES, RESEARCH_MIN_SNR_DB, measure_errors, snr_db, steady_segment, voice_measures,
)
from component1_robustness.config import REPO_ROOT
from component1_robustness.enhancement import enhance
from component1_robustness.pipeline import REPORT_SCHEMA, run_gate
from conftest import gate_config

DATA = Path(__file__).parent / "data"
APP_VOWEL = DATA / "real_voice" / "vowel_aaaa_1.wav"
APP_PATAKA = DATA / "real_voice" / "ddk_pataka_1.wav"
SILENT = DATA / "real_no_speech" / "vowel_take_1.wav"
STUDIO = sorted((REPO_ROOT / "data" / "vowel_task" / "raw").glob("*_AH/*.wav"))
needs_studio = pytest.mark.skipif(not STUDIO, reason="AH dataset not downloaded (data/vowel_task/raw)")


def _load(path):
    return librosa.load(path, sr=None, mono=True)


def _with_room_noise(y, sr, level_db, seed=0):
    """A real take + the user's real room noise at level_db, and a separate 2.8 s room clip."""
    noise, rng = ce.room_noise(sr), np.random.default_rng(seed)
    take_noise = mb.media_segment(noise, len(y), rng)
    clip = mb.media_segment(noise, int(2.8 * sr), rng)
    gain = mb.media_gain(y, take_noise, level_db)
    return np.clip(y + gain * take_noise, -1, 1), gain * clip


# --- Measures ------------------------------------------------------------------------------

def test_real_vowel_has_a_steady_part_and_all_measures():
    y, sr = _load(APP_VOWEL)
    segment = steady_segment(y, sr)
    assert segment is not None and (segment[1] - segment[0]) / sr >= 0.5
    m = voice_measures(y, sr, segment)
    assert set(m) == set(MEASURES) and all(math.isfinite(v) for v in m.values())
    assert 70 < m["f0_hz"] < 300 and m["cpps_db"] > 0


def test_silent_take_has_no_steady_part():
    y, sr = _load(SILENT)
    assert steady_segment(y, sr) is None and voice_measures(y, sr) is None


def test_highpass_removes_the_laptop_rumble_that_inflates_shimmer():
    """Why the app takes are not used as clean references: rumble below 80 Hz inflates shimmer."""
    y, sr = _load(APP_VOWEL)
    segment = steady_segment(y, sr)
    raw = voice_measures(y, sr, segment)
    filtered = voice_measures(enhance(y, sr, "highpass", 0), sr, segment)
    assert filtered["shimmer_pct"] < raw["shimmer_pct"] - 2
    assert filtered["hnr_db"] > raw["hnr_db"] + 1


def test_errors_are_zero_against_itself_and_f0_is_in_percent():
    y, sr = _load(APP_VOWEL)
    m = voice_measures(y, sr)
    assert all(v == 0 for v in measure_errors(m, m).values())
    shifted = {**m, "f0_hz": m["f0_hz"] * 1.1}
    assert measure_errors(shifted, m)["f0_hz"] == pytest.approx(10.0)
    assert all(math.isnan(v) for v in measure_errors(None, m).values())


# --- Measurement SNR -------------------------------------------------------------------------

@needs_studio
@pytest.mark.parametrize("level", [30.0, 10.0])
def test_snr_estimate_follows_the_mixed_in_room_noise(level):
    """Median over 6 studio vowels within 3 dB of the level mixed in (single takes vary more:
    the level is set on the whole take, the estimate uses the steady part)."""
    estimates = []
    for path in STUDIO[:6]:
        y, sr = _load(path)
        mixed, room = _with_room_noise(y, sr, level)
        estimates.append(snr_db(mixed, sr, room))
    assert np.median(estimates) == pytest.approx(level, abs=3.0)


def test_snr_has_a_floor_when_the_noise_is_louder_than_the_voice():
    y, sr = _load(APP_VOWEL)
    assert snr_db(y, sr, 10 * y) == pytest.approx(-30.0)
    assert snr_db(y, sr, None) is None


# --- Pipeline: room clip, gentle noise reduction, voice_measures -------------------------------------

@needs_studio
def test_noisy_take_with_room_clip_gets_gentle_noise_reduction(tmp_path):
    y, sr = _load(STUDIO[0])
    # 0 dB full-band: the room noise is mostly rumble, so above 80 Hz (where the SNR is
    # measured since v1.12) this is about 13 dB, below the 15 dB switch (8 dB here gave 21 dB)
    mixed, room = _with_room_noise(y, sr, 0.0)
    sf.write(tmp_path / "take.wav", mixed, sr)
    sf.write(tmp_path / "room.wav", room, sr)
    report = run_gate(tmp_path / "take.wav", "vowel", gate_config(tmp_path), room_audio_path=tmp_path / "room.wav")
    jsonschema.validate(report, REPORT_SCHEMA)
    assert report["enhancement"]["method_used"] == "highpass + noisereduce_stationary (room clip)"
    vm = report["voice_measures"]
    assert vm["snr_noise_sample"] == "room_check" and vm["snr_db"] < 15
    assert vm["research_min_snr_db"] == RESEARCH_MIN_SNR_DB and vm["snr_reliable"] is False
    assert set(vm["raw"]) == set(MEASURES) and set(vm["forwarded"]) == set(MEASURES)


@needs_studio
def test_quiet_take_with_room_clip_keeps_the_highpass_only(tmp_path):
    y, sr = _load(STUDIO[0])
    mixed, room = _with_room_noise(y, sr, 30.0)
    sf.write(tmp_path / "take.wav", mixed, sr)
    sf.write(tmp_path / "room.wav", room, sr)
    report = run_gate(tmp_path / "take.wav", "vowel", gate_config(tmp_path), room_audio_path=tmp_path / "room.wav")
    assert report["enhancement"]["method_used"] == "highpass"
    assert report["voice_measures"]["snr_db"] >= 15


def test_without_room_clip_the_take_itself_is_the_noise_sample(tmp_path):
    report = run_gate(APP_VOWEL, "vowel", gate_config(tmp_path))
    jsonschema.validate(report, REPORT_SCHEMA)
    assert report["enhancement"]["method_used"] == "highpass"
    assert report["voice_measures"]["snr_noise_sample"] in ("take", None)


def test_pataka_gets_no_voice_measures_and_no_noise_reduction(tmp_path):
    y, sr = _load(APP_PATAKA)
    sf.write(tmp_path / "room.wav", y[: int(2.8 * sr)] * 0.5, sr)   # even a loud "room clip"
    report = run_gate(APP_PATAKA, "ddk", gate_config(tmp_path), room_audio_path=tmp_path / "room.wav")
    assert "voice_measures" not in report
    assert report["enhancement"]["method_used"] == "highpass"


def test_without_the_config_sections_nothing_changes(tmp_path):
    config = gate_config(tmp_path)
    config = copy.deepcopy(config)
    config.pop("voice_measures")
    config["enhancement"].pop("room_clip_noise_reduction")
    y, sr = _load(APP_VOWEL)
    sf.write(tmp_path / "room.wav", y[: int(2.8 * sr)], sr)
    report = run_gate(APP_VOWEL, "vowel", config, room_audio_path=tmp_path / "room.wav")
    assert "voice_measures" not in report and report["enhancement"]["method_used"] == "highpass"


def test_api_accepts_a_room_clip(tmp_path):
    cfg = gate_config(tmp_path)
    api.app.dependency_overrides[api.get_config] = lambda: cfg
    try:
        client = TestClient(api.app)
        response = client.post("/quality/check", data={"task": "vowel"}, files={
            "audio": (APP_VOWEL.name, APP_VOWEL.read_bytes(), "audio/wav"),
            "room_audio": ("room.wav", SILENT.read_bytes(), "audio/wav")})
        assert response.status_code == 200
        assert response.json()["voice_measures"]["snr_noise_sample"] == "room_check"
        bad = client.post("/quality/check", data={"task": "vowel"}, files={
            "audio": (APP_VOWEL.name, APP_VOWEL.read_bytes(), "audio/wav"),
            "room_audio": ("room.txt", b"x", "text/plain")})
        assert bad.status_code == 400
    finally:
        api.app.dependency_overrides.clear()


# --- Enhancement evaluation helpers -------------------------------------------------------------------

def test_room_clip_goes_through_the_same_steps_as_the_take():
    """highpass + stationary: the noise sample must be high-passed too before it is used."""
    y, sr = _load(APP_VOWEL)
    room = ce.room_noise(sr)[: int(2.5 * sr)]
    steps = dict(ce.METHODS)["highpass + stationary 0.5 (room clip)"]
    out = ce.run_method(steps, y, room, sr, 0)
    expected = enhance(enhance(y, sr, "highpass", 0), sr, "noisereduce_stationary", 0,
                       noise_ref=enhance(room, sr, "highpass", 0), prop_decrease=0.5)
    assert np.allclose(out, expected)


def test_evaluation_summary_counts_closer_and_worse():
    import pandas as pd
    base = {"task": "vowel", "noise": "room", "voice_to_noise_db": 10.0, "si_sdr_db": 1.0,
            "stoi": 0.9, "pesq_wb": 3.0, "estimated_snr_db": 10.0, "egemaps_distance": 0.5}
    rows = [{**base, "take": "a", "method": "none", **{f"{m}_error": 1.0 for m in MEASURES}}]
    for take, better in (("a", True), ("b", False)):
        rows.append({**base, "take": take, "method": "highpass",
                     **{f"{m}_error": 0.5 if better else 2.0 for m in MEASURES},
                     **{f"{m}_closer": better for m in (*MEASURES, "egemaps_distance")},
                     **{f"{m}_worse": not better for m in (*MEASURES, "egemaps_distance")}})
    summary = ce.summarise(pd.DataFrame(rows)).set_index("method")
    assert summary.loc["highpass", "jitter_pct_closer"] == 50.0
    assert summary.loc["highpass", "jitter_pct_worse"] == 50.0
    assert "| room | +10 dB | highpass |" in ce.summary_markdown(summary.reset_index())
