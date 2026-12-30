"""Task-specific duration checks for the separate six-second PA and TA takes."""

import copy

import pytest

from component1_robustness import pipeline
from component1_robustness.config import config_for_task, load_config
from component1_robustness.gate_models import get_gate_model
from conftest import gate_config, make_ddk, write_wav


def test_task_limits_preserve_the_shared_config():
    cfg = load_config()
    before = copy.deepcopy(cfg)
    assert config_for_task(cfg, "ddk")["max_duration_s"] == 6.2
    assert config_for_task(cfg, "vowel")["max_duration_s"] == 5.0
    assert cfg == before


def test_older_configs_keep_their_duration_limit():
    cfg = load_config()
    cfg.pop("task_max_duration_s", None)
    cfg["max_duration_s"] = 15.0
    assert config_for_task(cfg, "ddk")["max_duration_s"] == 15.0
    assert config_for_task(cfg, "vowel")["max_duration_s"] == 15.0


@pytest.mark.parametrize("task_name", ["pa", "ta"])
@pytest.mark.parametrize("seconds", [5.1, 6.0])
def test_ddk_duration_passes_both_prechecks(tmp_path, monkeypatch, task_name, seconds):
    cfg = gate_config(tmp_path, gate_model="comp1-A")
    gate = get_gate_model("comp1-A", cfg)
    monkeypatch.setattr(pipeline, "plot_waveforms", lambda *args, **kwargs: None)
    monkeypatch.setattr(pipeline, "plot_spectrograms", lambda *args, **kwargs: None)
    path = write_wav(tmp_path, f"ddk_{task_name}.wav", make_ddk(duration_s=seconds, sr=44100), sr=44100)
    report = pipeline.run_gate(path, "ddk", cfg, gate=gate)
    assert report["duration_s"] == pytest.approx(seconds, abs=1 / 44100)
    assert report["quality_before"] is not None
    assert report["reason"] not in {"too_short", "too_long"}
    assert report["decision"] == "PASS"
    assert report["next_component"] == "component3"
    # A reused model/config must still enforce the original vowel duration.
    assert gate.config["max_duration_s"] == cfg["max_duration_s"] == 5.0


@pytest.mark.parametrize("task_name", ["pa", "ta"])
@pytest.mark.parametrize("seconds,reason", [(1.4, "too_short"), (6.21, "too_long")])
def test_ddk_outside_limit_stops_before_quality_analysis(tmp_path, monkeypatch, task_name, seconds, reason):
    cfg = gate_config(tmp_path, gate_model="comp1-A")

    def must_not_run(*args, **kwargs):
        raise AssertionError("Wrong-duration audio must stop before quality analysis.")

    monkeypatch.setattr(pipeline, "gate_inputs", must_not_run)
    path = write_wav(tmp_path, f"ddk_{task_name}.wav", make_ddk(duration_s=seconds))
    report = pipeline.run_gate(path, "ddk", cfg)
    assert report["decision"] == "FAIL"
    assert report["reason"] == reason
    assert report["quality_before"] is None
    if reason == "too_long":
        assert "6.2 seconds" in report["user_message"]


def test_six_second_vowel_still_fails(tmp_path):
    cfg = gate_config(tmp_path, gate_model="comp1-A")
    path = write_wav(tmp_path, "vowel.wav", make_ddk(duration_s=6.0))
    report = pipeline.run_gate(path, "vowel", cfg)
    assert report["reason"] == "too_long"
    assert "5 seconds" in report["user_message"]


@pytest.mark.parametrize("reason", ["clipped", "no_voice", "low_snr", "wrong_task_ddk"])
def test_task_duration_override_keeps_other_feedback(reason):
    cfg = load_config()
    assert pipeline.user_message(reason, config_for_task(cfg, "ddk")) == pipeline.user_message(reason, cfg)
