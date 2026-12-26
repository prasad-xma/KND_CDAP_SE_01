"""Task check (task_check.py): did the user do the task they were asked for?

Real recordings only (tests/data/real_voice: the user's own takes):
  vowel rule (since v1.7): a held "aaaa" passes; "pa-ta-ka" in the vowel step is "wrong_task"
  DDK rule (v1.9):         "pa-ta-ka" passes; a held vowel in the DDK step is "wrong_task_ddk"
The AH dataset vowels (data/vowel_task/raw) are used when present, else skipped.
"""

from pathlib import Path

import librosa
import pytest

from component1_robustness import task_check
from component1_robustness.config import load_config
from component1_robustness.pipeline import USER_MESSAGES, run_gate
from conftest import gate_config

DATA = Path(__file__).parent / "data" / "real_voice"
PATAKA = DATA / "ddk_pataka_1.wav"
VOWELS = sorted(DATA.glob("vowel_*.wav"))
AH_RAW = Path(__file__).resolve().parents[2] / "data" / "vowel_task" / "raw"


def _check(path: Path, task: str, config=None) -> dict:
    y, sr = librosa.load(path, sr=None, mono=True)
    return task_check.check_task(y, sr, task, config or load_config())


# --- Vowel step ----------------------------------------------------------------------

@pytest.mark.parametrize("path", VOWELS, ids=lambda p: p.stem)
def test_real_vowel_passes_the_vowel_check(path):
    result = _check(path, "vowel")
    assert result["checked"] and result["passed"], result


def test_pataka_in_the_vowel_step_is_wrong_task():
    result = _check(PATAKA, "vowel")
    assert (result["passed"], result["fail_reason"]) == (False, "wrong_task"), result


# --- DDK step --------------------------------------------------------------------------

def test_real_pataka_passes_the_ddk_check():
    result = _check(PATAKA, "ddk")
    assert result["checked"] and result["passed"], result
    assert result["held_coverage"] < result["min_held_coverage"]


@pytest.mark.parametrize("path", VOWELS, ids=lambda p: p.stem)
def test_held_vowel_in_the_ddk_step_is_wrong_task_ddk(path):
    result = _check(path, "ddk")
    assert (result["passed"], result["fail_reason"]) == (False, "wrong_task_ddk"), result


def test_ddk_is_not_checked_without_its_config_section():
    """Older configs: DDK reported as not checked and passing, exactly as before v1.9."""
    cfg = {"task_check": {"enabled": True}}
    result = _check(VOWELS[0], "ddk", cfg)
    assert result == {"task": "ddk", "checked": False, "passed": True, "fail_reason": None}


def test_ddk_defaults_fill_missing_keys():
    c = task_check.task_check_config({"task_check": {"enabled": True, "ddk": {"enabled": True, "min_held_coverage": 0.6}}})
    assert c["ddk"]["min_held_coverage"] == 0.6
    assert c["ddk"]["min_held_voiced_s"] == task_check.DEFAULT_DDK_CHECK["min_held_voiced_s"]


def test_pipeline_tells_the_user_to_say_pataka(tmp_path):
    report = run_gate(str(VOWELS[-1]), "ddk", gate_config(tmp_path))
    assert (report["decision"], report["reason"]) == ("FAIL", "wrong_task_ddk"), report["task_check"]
    assert report["user_message"] == USER_MESSAGES["wrong_task_ddk"]
    assert report["audio_for_next_stage"] is None


@pytest.mark.skipif(not AH_RAW.is_dir(), reason="AH dataset not downloaded (data/vowel_task/raw)")
def test_most_dataset_vowels_are_caught_in_the_ddk_step():
    """Calibration: 76 of 81 were caught (the rest have choppy voices). Guard against drift."""
    files = sorted(AH_RAW.glob("*_AH/*.wav"))
    caught = sum(not _check(f, "ddk")["passed"] for f in files)
    assert caught >= 0.9 * len(files), f"{caught}/{len(files)}"
