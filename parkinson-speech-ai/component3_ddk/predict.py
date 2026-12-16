"""Run the saved Component 3 DDK model for inference-only predictions.

The default command predicts the two personal recordings:

    python -m component3_ddk.predict

Specific WAV files may be supplied instead:

    python -m component3_ddk.predict path/to/recording.wav

These outputs are experimental model predictions, not medical diagnoses.
"""

import argparse
import hashlib
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import joblib
import librosa
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC

from .features import FEATURE_NAMES, extract_ddk_features
from .standardized_audio import (
    ENHANCED_FEATURES, extract_standardized_features, legacy_wav, load_standardized,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = (
    REPO_ROOT
    / "models"
    / "component3_ddk_final_mobile_experiment"
    / "component3_ddk_filtered_mobile.joblib"
)
PERSONAL_DDK_DIR = REPO_ROOT / "data" / "personal_ddk"
DEFAULT_AUDIO_PATHS = (
    PERSONAL_DDK_DIR / "DDK001-pa.wav",
    PERSONAL_DDK_DIR / "DDK001-ta.wav",
)


@dataclass(frozen=True)
class Artifact:
    path: Path
    sha256: str
    features: tuple[str, ...]
    algorithm: str


@dataclass(frozen=True)
class Configuration:
    artifact: Artifact
    preprocessing: str


# These identities are pinned to the saved audio standardization manifest.
PRODUCTION = Artifact(
    MODEL_PATH,
    "04fa3450112e555422f837c410dfae6c396b3c9484bf59dc095670f296ac0e1b",
    tuple(FEATURE_NAMES),
    "Random Forest",
)
ENHANCED = Artifact(
    REPO_ROOT / "models/component3_ddk_enhanced_syllabic/20261215T142751Z_f08b414f/group_C_random_forest.joblib",
    "07ce012a662df59e7fdb39cfd5c6a6bed5f3ea23629bd0aec3d1516266ba4226",
    tuple(ENHANCED_FEATURES),
    "Random Forest",
)
TUNED = Artifact(
    REPO_ROOT / "models/component3_ddk_syllabic_tuning/20261215T145053Z_791125d0/A_SVM_tuned.joblib",
    "6111bffbc52df57ef5b5f21bc86eaecf35fa7491a3abeb2a4d633110404abe62",
    tuple(FEATURE_NAMES),
    "RBF SVM (sigmoid calibrated)",
)
CONFIGURATIONS = {
    "A": Configuration(PRODUCTION, "legacy"),
    "B": Configuration(PRODUCTION, "standardized"),
    "C": Configuration(ENHANCED, "standardized"),
    "D": Configuration(TUNED, "standardized"),
}


@lru_cache(maxsize=len(CONFIGURATIONS))
def load_artifact(artifact: Artifact):
    blob = artifact.path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != artifact.sha256:
        raise ValueError(f"Unexpected model SHA-256 for {artifact.path.name}.")
    bundle = joblib.load(BytesIO(blob))
    model = bundle["model"]
    if (tuple(bundle["feature_names"]) != artifact.features
            or tuple(model.feature_names_in_) != artifact.features):
        raise ValueError(f"Unexpected feature order for {artifact.path.name}.")
    if list(model.classes_) != [0, 1]:
        raise ValueError("Expected model classes 0=HC and 1=PD in that order.")
    if artifact == TUNED:
        if not isinstance(model, CalibratedClassifierCV) or model.method != "sigmoid":
            raise ValueError("Expected the sigmoid calibrated SVM bundle.")
        classifier = model.estimator.steps[-1][1]
        if not isinstance(classifier, SVC) or classifier.kernel != "rbf":
            raise ValueError("Expected an RBF SVM classifier.")
    elif not isinstance(model, Pipeline) or not isinstance(model.steps[-1][1], RandomForestClassifier):
        raise ValueError("Expected a Random Forest pipeline.")
    return model


def prepare_recording(audio_path: Path, configuration: Configuration):
    """Return the exact model inputs and effective analysis rate."""
    if configuration.preprocessing == "legacy":
        with legacy_wav(audio_path) as wav:
            features = extract_ddk_features(str(wav))
            if features is None:
                raise ValueError("Too few syllable onsets detected in the recording.")
            return features, int(librosa.get_samplerate(str(wav)))
    samples, rate, _ = load_standardized(audio_path)
    features = extract_standardized_features(
        samples, rate, include_mfcc_variability=configuration.artifact == ENHANCED,
    )
    return features, rate


def predict_configured(audio_path: Path, configuration: Configuration):
    """Score one recording with the server's selected configuration."""
    model = load_artifact(configuration.artifact)
    features, _ = prepare_recording(audio_path, configuration)
    # Preserve the original classifier's decision in A, including exact ties.
    return _score_features(
        model, configuration.artifact.features, features,
        legacy_decision=configuration.preprocessing == "legacy",
    )


def _pd_class_index(classes):
    """Return the probability-column index for the PD class."""
    for index, class_value in enumerate(classes):
        normalized = str(class_value).strip().lower()
        if normalized == "pd" or class_value == 1:
            return index
    raise ValueError(
        "The saved model classes_ do not contain a recognizable PD class. "
        f"Found classes: {list(classes)!r}"
    )


def _class_name(class_value):
    normalized = str(class_value).strip().lower()
    if normalized == "pd" or class_value == 1:
        return "PD"
    if normalized == "hc" or class_value == 0:
        return "HC"
    return str(class_value)


def _task_name(audio_path):
    stem = audio_path.stem.lower()
    if stem.endswith("-pa"):
        return "D1/pa"
    if stem.endswith("-ta"):
        return "D2/ta"
    return "unknown"


def _score_features(model, feature_names, features, *, legacy_decision):
    x = pd.DataFrame([features], columns=list(feature_names))
    pd_index = _pd_class_index(model.classes_)
    score = float(model.predict_proba(x)[0, pd_index])
    if not 0 <= score <= 1:
        raise ValueError("The model returned an invalid PD screening score.")
    prediction = (
        _class_name(model.predict(x)[0]) if legacy_decision
        else ("PD" if score >= 0.5 else "HC")
    )
    return {"predicted_class": prediction, "pd_probability": score}


def predict(audio_path, model_path=MODEL_PATH):
    """Predict one recording without fitting or modifying any artifacts."""
    model_path = Path(model_path)
    if not model_path.is_file():
        raise FileNotFoundError(f"Model bundle not found: {model_path}")

    bundle = joblib.load(model_path)
    if "model" not in bundle or "feature_names" not in bundle:
        raise KeyError("Model bundle must contain 'model' and 'feature_names'.")

    model = bundle["model"]
    feature_names = list(bundle["feature_names"])
    if feature_names != list(FEATURE_NAMES):
        raise ValueError(
            "Saved model feature order does not match component3_ddk.features.FEATURE_NAMES."
        )
    if not hasattr(model, "classes_"):
        raise AttributeError("Saved model does not expose classes_.")

    audio_path = Path(audio_path)
    if not audio_path.is_file():
        raise FileNotFoundError(f"Recording not found: {audio_path}")

    features, _ = prepare_recording(audio_path, CONFIGURATIONS["A"])
    return {
        "filename": audio_path.name,
        "task": _task_name(audio_path),
        **_score_features(model, feature_names, features, legacy_decision=True),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Run inference-only Component 3 DDK predictions."
    )
    parser.add_argument(
        "audio_paths",
        nargs="*",
        type=Path,
        help="WAV recordings; defaults to the two files in data/personal_ddk.",
    )
    args = parser.parse_args()
    audio_paths = tuple(args.audio_paths) or DEFAULT_AUDIO_PATHS

    results = [predict(path) for path in audio_paths]
    print("Experimental model outputs only; not a medical diagnosis.")
    for result in results:
        print(
            f"{result['filename']} | task={result['task']} | "
            f"prediction={result['predicted_class']} | "
            f"PD probability={result['pd_probability']:.4f}"
        )
    if len(results) > 1:
        mean_probability = sum(item["pd_probability"] for item in results) / len(results)
        print(
            f"Mean available PD probability across {len(results)} recordings: "
            f"{mean_probability:.4f} (descriptive summary only)"
        )


if __name__ == "__main__":
    main()
