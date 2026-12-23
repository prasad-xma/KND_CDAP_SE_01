"""Tests for component2_phonation.predict (real trained models, synthetic audio)."""

import os

import pytest
import soundfile as sf

from component2_phonation.predict import REPO_ROOT, model_path_for, predict

from conftest import TEST_SR, make_silence, make_vowel

VOWEL_COMBINED_TUNED_PATH = os.path.join(
    REPO_ROOT, "models", "component2_phonation_vowel_combined_tuned.joblib"
)


def _write_wav(tmp_path, y, name="clip.wav", sr=TEST_SR):
    path = tmp_path / name
    sf.write(path, y, sr)
    return str(path)


@pytest.fixture(autouse=True, scope="module")
def _models_exist():
    assert os.path.isfile(VOWEL_COMBINED_TUNED_PATH), "production model missing - run training first"
    assert os.path.isfile(model_path_for("readtext"))


def test_predict_on_vowel_tone_returns_valid_result(tmp_path):
    path = _write_wav(tmp_path, make_vowel())
    result = predict(path, model_path=VOWEL_COMBINED_TUNED_PATH)

    assert result["prediction"] in ("PD", "HC")
    assert result["probability_hc"] + result["probability_pd"] == pytest.approx(1.0, abs=1e-6)
    assert 0.0 <= result["probability_pd"] <= 1.0
    assert set(result["features"].keys())


def test_predict_on_silence_raises_value_error(tmp_path):
    path = _write_wav(tmp_path, make_silence())
    with pytest.raises(ValueError, match="No voiced frames detected"):
        predict(path, model_path=VOWEL_COMBINED_TUNED_PATH)


def test_balance_probability_maps_training_prior_to_half():
    from component2_phonation.predict import balance_probability

    # A probability equal to the training PD share means "no evidence either way".
    assert balance_probability(0.355, 0.355) == pytest.approx(0.5)
    assert balance_probability(0.45, 0.355) > 0.5
    assert balance_probability(0.2, 0.355) < 0.5
    assert balance_probability(0.6, 0.5) == pytest.approx(0.6)


def test_phone_model_label_matches_probability(tmp_path):
    from component2_phonation.preprocessing import preprocess_vowel

    phone_model = os.path.join(REPO_ROOT, "models", "component2_phonation_phone_only_preprocessed.joblib")
    clip, _ = preprocess_vowel(_write_wav(tmp_path, make_vowel(duration_s=3.0)))
    try:
        result = predict(clip, model_path=phone_model)
    finally:
        os.remove(clip)
    assert (result["prediction"] == "PD") == (result["probability_pd"] >= 0.5)


def test_model_path_for_readtext_matches_the_file_api_uses():
    assert model_path_for("readtext") == os.path.join(
        REPO_ROOT, "models", "component2_phonation_readtext_rf.joblib"
    )
