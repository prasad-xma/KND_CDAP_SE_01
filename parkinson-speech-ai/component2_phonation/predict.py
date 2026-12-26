"""Run a trained Component 2 phonation model on a single .wav file.

Usage:
    python -m src.component2_phonation.predict path/to/recording.wav [readtext|vowel]
"""

import os
import sys

import joblib
import pandas as pd

from .features import extract_phonation_features

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MODELS_DIR = os.path.join(REPO_ROOT, "models")


def model_path_for(task="readtext"):
    return os.path.join(MODELS_DIR, f"component2_phonation_{task}_rf.joblib")


def balance_probability(p_pd, training_pd_prior):
    """Re-weight P(PD) from the training class mix to a 50/50 mix (Bayes prior
    shift). The SVC's Platt probabilities follow the training data (35% PD),
    so a PD voice often scores below 0.5 although the class-balanced decision
    says PD. After this, P(PD) >= 0.5 is the decision, and the value means the
    same thing as the DDK model's probability when the app averages them.
    """
    a = p_pd / training_pd_prior
    b = (1 - p_pd) / (1 - training_pd_prior)
    return a / (a + b)


def predict(audio_path, model_path=None, task="readtext"):
    model_path = model_path or model_path_for(task)
    bundle = joblib.load(model_path)
    model = bundle["model"]
    feature_names = bundle["feature_names"]

    features = extract_phonation_features(audio_path)
    if features is None:
        raise ValueError(f"No voiced frames detected in {audio_path}")

    X = pd.DataFrame([features])[feature_names]
    probability_pd = float(model.predict_proba(X)[0][1])
    prior = bundle.get("training_pd_prior")
    if prior is not None:
        # Label from the balanced probability, so label and probability agree.
        probability_pd = balance_probability(probability_pd, prior)
        is_pd = probability_pd >= 0.5
    else:
        is_pd = int(model.predict(X)[0]) == 1

    return {
        "audio_path": audio_path,
        "model_path": model_path,
        "prediction": "PD" if is_pd else "HC",
        "probability_hc": 1 - probability_pd,
        "probability_pd": probability_pd,
        "features": features,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m src.component2_phonation.predict <audio_path> [readtext|vowel]")
        sys.exit(1)

    audio_arg = sys.argv[1]
    task_arg = sys.argv[2] if len(sys.argv) > 2 else "readtext"

    result = predict(audio_arg, task=task_arg)
    print(f"Model: {result['model_path']}")
    print(f"Audio: {result['audio_path']}")
    print(f"Prediction: {result['prediction']}")
    print(f"P(HC) = {result['probability_hc']:.4f}   P(PD) = {result['probability_pd']:.4f}")
