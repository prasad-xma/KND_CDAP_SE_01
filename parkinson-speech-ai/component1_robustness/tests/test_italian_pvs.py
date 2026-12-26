"""The gate on REAL Parkinson's patients and elderly controls: Italian Parkinson's Voice
and Speech (data/italian_pvs/raw, unpacked by `python -m component1_robustness.extract_datasets`;
skipped when absent). Each recording is cut to its first 4.8 s - what the app's timer keeps -
because the originals are 5-27 s long and the gate correctly rejects anything over 5 s.
"""

import copy
from pathlib import Path

import librosa
import pytest
import soundfile as sf

from component1_robustness.config import REPO_ROOT, load_config
from component1_robustness.pipeline import run_gate
from conftest import gate_config

RAW = REPO_ROOT / "data" / "italian_pvs" / "raw"
PD = "28 People with Parkinson's disease"
APP_TAKE_S = 4.8
pytestmark = pytest.mark.skipif(not RAW.is_dir(), reason="Italian PVS not unpacked (data/italian_pvs/raw)")


def _files(code: str, group: str = PD, n: int | None = None) -> list[Path]:
    files = sorted((RAW / group).rglob(f"{code}*.wav")) if RAW.is_dir() else []
    return files[:n] if n else files


def _gate(path: Path, task: str, tmp_path: Path, config=None) -> dict:
    y, sr = librosa.load(path, sr=None, mono=True)
    take = tmp_path / "take.wav"
    sf.write(take, y[: int(APP_TAKE_S * sr)], sr)
    return run_gate(take, task, config or gate_config(tmp_path))


def test_config_no_longer_has_the_voice_activity_rule():
    assert "min_voice_activity_pct" not in load_config()


@pytest.mark.parametrize("path", _files("D1", n=8) + _files("D2", n=8), ids=lambda p: p.stem[:12])
def test_patients_pa_ta_repetition_passes(path, tmp_path):
    """Before v1.11, 58 of 100 real pa/ta takes failed "no_voice" (gaps between syllables)."""
    report = _gate(path, "ddk", tmp_path)
    assert (report["decision"], report["reason"]) == ("PASS", "ok"), report["reason"]


def test_the_old_rule_would_reject_a_real_patient_pa_take(tmp_path):
    """Documents why it was removed: with the old 50 % rule this real take fails "no_voice"."""
    config = copy.deepcopy(gate_config(tmp_path))
    config["min_voice_activity_pct"] = 50.0
    path = next(p for p in _files("D1") if p.stem.startswith("D1cfaerlei"))   # 38.9 % "activity"
    assert _gate(path, "ddk", tmp_path, config)["reason"] == "no_voice"


@pytest.mark.parametrize("path", _files("VA", n=10), ids=lambda p: p.stem[:12])
def test_patients_held_vowel_passes(path, tmp_path):
    report = _gate(path, "vowel", tmp_path)
    assert report["decision"] == "PASS", report["reason"]


def test_gate_judges_the_raw_take(tmp_path):
    """VA2NSICCHOI44: a clean PD vowel that failed "low_quality" when the gate judged the
    high-passed audio (score 19.6); judged raw (as the models were trained) it passes."""
    path = next(p for p in _files("VA") if p.stem.startswith("VA2NSICCHOI44"))
    report = _gate(path, "vowel", tmp_path)
    assert report["decision"] == "PASS", report["reason"]
    old = {**gate_config(tmp_path), "gate_judges_raw": False}
    assert _gate(path, "vowel", tmp_path, old)["reason"] == "low_quality"


def test_very_rough_patient_vowel_passes_the_sustained_voice_guard(tmp_path):
    """VA2GMIAOSVI44: a very rough PD voice (HNR ~4.5 dB) failed "low_snr" under the
    5 dB sustained-voice HNR guard; v1.14 lowered it to 4 dB."""
    path = next(p for p in _files("VA") if p.stem.startswith("VA2GMIAOSVI44"))
    assert _gate(path, "vowel", tmp_path)["decision"] == "PASS"
    old = copy.deepcopy(gate_config(tmp_path))
    old["voice_check"]["sustained_voice"]["min_hnr_db"] = 5.0
    assert _gate(path, "vowel", tmp_path, old)["reason"] == "low_snr"
