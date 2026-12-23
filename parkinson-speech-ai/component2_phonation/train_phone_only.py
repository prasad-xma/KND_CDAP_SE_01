"""
Usage:
    python -m component2_phonation.train_phone_only              # raw recordings (original baseline)
    python -m component2_phonation.train_phone_only --preprocess # preprocessing.preprocess_vowel first

--preprocess runs every recording through preprocessing.preprocess_vowel
(16 kHz, DC removal, held-vowel crop, peak normalisation) before feature
extraction - the same function the API uses at prediction time - and saves
its outputs under a "_preprocessed" name so the raw baseline is kept for
comparison. Search space, CV splits and seed are identical in both modes.
"""

import glob
import os
import sys
import json

import joblib
import pandas as pd

from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.svm import SVC
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.model_selection import StratifiedGroupKFold, RandomizedSearchCV, cross_val_predict
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
)

from .train_vowel_combined import _load_phone_recorded_pd, _load_phone_recorded_healthy
from .phone_recorded_healthy_italian_dataset import build_phone_recorded_healthy_italian_features
from .phone_recorded_pd_italian_dataset import build_phone_recorded_pd_italian_features
from .phone_recorded_local_healthy_training_dataset import build_phone_recorded_local_healthy_training_features
from .features import FEATURE_NAMES
from .preprocessing import (
    ANALYSIS_WINDOW_SECONDS,
    PREPROCESSING_VERSION,
    VowelTooShortError,
    extract_preprocessed_features,
)
from . import (
    phone_recorded_pd_dataset,
    phone_recorded_pd_italian_dataset,
    phone_recorded_healthy_dataset,
    phone_recorded_healthy_italian_dataset,
    phone_recorded_local_healthy_training_dataset,
)
from common.model_evaluation import REPO_ROOT, MODELS_DIR, RANDOM_STATE

RESULTS_DIR = os.path.join(REPO_ROOT, "results", "component2_phonation")
PHONE_RECORDED_HEALTHY_ITALIAN_FEATURES_CSV = os.path.join(
    RESULTS_DIR, "phone_recorded_healthy_italian_features.csv"
)
PHONE_RECORDED_PD_ITALIAN_FEATURES_CSV = os.path.join(
    RESULTS_DIR, "phone_recorded_pd_italian_features.csv"
)
PHONE_RECORDED_LOCAL_HEALTHY_TRAINING_FEATURES_CSV = os.path.join(
    RESULTS_DIR, "phone_recorded_local_healthy_training_features.csv"
)
N_SPLITS = 5
# Was False until 2026-12: every Italian PD phone file got its own participant
# ID although several are the same speaker (or the same original recording),
# which leaks speakers across CV folds. Setting True now uses only the files in
# phone_recorded_pd_italian_mapping.csv, with speaker IDs.
# Kept False (2026-12-12): with the 18 mapped files, CV accuracy fell from
# 77.4% to 69.4% and the model got only 50% of Italian PD right. A classifier
# can tell Italian PD from AH PD recordings 72% of the time (recording
# conditions, not disease). Re-test when a second PD source is available.
INCLUDE_PD_ITALIAN = False
INCLUDE_HEALTHY_ITALIAN = True
INCLUDE_LOCAL_HEALTHY_TRAINING = True


def _load_phone_recorded_healthy_italian():
    if os.path.exists(PHONE_RECORDED_HEALTHY_ITALIAN_FEATURES_CSV):
        print(f"Loading cached phone-recorded-healthy-italian features from {PHONE_RECORDED_HEALTHY_ITALIAN_FEATURES_CSV}")
        return pd.read_csv(PHONE_RECORDED_HEALTHY_ITALIAN_FEATURES_CSV)
    df = build_phone_recorded_healthy_italian_features()
    df.to_csv(PHONE_RECORDED_HEALTHY_ITALIAN_FEATURES_CSV, index=False)
    return df


def _load_phone_recorded_pd_italian():
    if os.path.exists(PHONE_RECORDED_PD_ITALIAN_FEATURES_CSV):
        print(f"Loading cached phone-recorded-pd-italian features from {PHONE_RECORDED_PD_ITALIAN_FEATURES_CSV}")
        # The cache may predate the speaker mapping: re-apply it so only kept
        # recordings, with their speaker IDs, are used.
        return phone_recorded_pd_italian_dataset.apply_participant_map(
            pd.read_csv(PHONE_RECORDED_PD_ITALIAN_FEATURES_CSV)
        )
    df = build_phone_recorded_pd_italian_features()
    df.to_csv(PHONE_RECORDED_PD_ITALIAN_FEATURES_CSV, index=False)
    return df


def _load_phone_recorded_local_healthy_training():
    if os.path.exists(PHONE_RECORDED_LOCAL_HEALTHY_TRAINING_FEATURES_CSV):
        print(f"Loading cached local-healthy-training features from {PHONE_RECORDED_LOCAL_HEALTHY_TRAINING_FEATURES_CSV}")
        return pd.read_csv(PHONE_RECORDED_LOCAL_HEALTHY_TRAINING_FEATURES_CSV)
    df = build_phone_recorded_local_healthy_training_features()
    df.to_csv(PHONE_RECORDED_LOCAL_HEALTHY_TRAINING_FEATURES_CSV, index=False)
    return df


_AUDIO_EXTENSIONS = (".wav", ".m4a", ".mp4", ".ogg", ".mp3")

# Same folders, participant-ID scheme and labels as the raw loaders, so the
# preprocessed run uses exactly the same recordings and CV groups.
# (raw_dir, participant prefix, label, source name, included, participant map)
# A participant map ({file name: participant ID}) restricts the source to
# those files and overrides the per-file "{prefix}_NN" IDs.
_PREPROCESSED_SOURCES = [
    (phone_recorded_pd_dataset.RAW_DIR, "PHONE_PD", 1, "Phone_Recorded_PD", True, None),
    (phone_recorded_healthy_dataset.RAW_DIR, "PHONE_HC", 0, "Phone_Recorded_Healthy", True, None),
    (phone_recorded_pd_italian_dataset.RAW_DIR, "PHONE_PD_ITALIAN", 1,
     "Phone_Recorded_PD_Italian", INCLUDE_PD_ITALIAN, phone_recorded_pd_italian_dataset.load_participant_map),
    (phone_recorded_healthy_italian_dataset.RAW_DIR, "PHONE_HC_ITALIAN", 0,
     "Phone_Recorded_Healthy_Italian", INCLUDE_HEALTHY_ITALIAN, None),
    (phone_recorded_local_healthy_training_dataset.RAW_DIR, "LOCAL_TRAIN_HC", 0,
     "Local_Healthy_Training", INCLUDE_LOCAL_HEALTHY_TRAINING, None),
]


def _build_preprocessed_source(raw_dir, prefix, label, source, participant_map=None):
    files = sorted(
        f for f in glob.glob(os.path.join(raw_dir, "*"))
        if os.path.splitext(f)[1].lower() in _AUDIO_EXTENSIONS
        and (participant_map is None or os.path.basename(f) in participant_map)
    )
    rows = []
    for i, filepath in enumerate(files):
        print(f"[{source} {i + 1}/{len(files)}] {os.path.basename(filepath)}")
        try:
            feats, info = extract_preprocessed_features(filepath)
        except VowelTooShortError as exc:
            print(f"  Skipped (vowel shorter than {ANALYSIS_WINDOW_SECONDS} s window): {exc}")
            continue
        except Exception as exc:
            print(f"  ERROR preprocessing {filepath}: {exc}")
            continue
        if feats is None:
            print(f"  Skipped (no held vowel / voiced frames): {filepath}")
            continue
        feats.update(info)
        feats["filename"] = os.path.basename(filepath)
        feats["participant_id"] = (
            participant_map[os.path.basename(filepath)] if participant_map else f"{prefix}_{i + 1:02d}"
        )
        feats["label"] = label
        feats["source"] = source
        rows.append(feats)
    return pd.DataFrame(rows)


def _load_preprocessed_frames():
    frames = []
    for raw_dir, prefix, label, source, included, map_loader in _PREPROCESSED_SOURCES:
        if not included:
            continue
        participant_map = map_loader() if map_loader else None
        # Version in the name so a preprocessing change never reuses a stale cache.
        version = PREPROCESSING_VERSION.split("-")[0]
        csv_path = os.path.join(RESULTS_DIR, f"{source.lower()}_preprocessed_{version}_features.csv")
        if os.path.exists(csv_path):
            print(f"Loading cached preprocessed features from {csv_path}")
            df = pd.read_csv(csv_path)
            if participant_map is not None:
                # Re-apply in case the mapping changed after the cache was written.
                df = df[df["filename"].isin(participant_map)].copy()
                df["participant_id"] = df["filename"].map(participant_map)
        else:
            df = _build_preprocessed_source(raw_dir, prefix, label, source, participant_map)
            df.to_csv(csv_path, index=False)
        frames.append(df)
    return frames


def _load_raw_frames():
    phone_pd_df = _load_phone_recorded_pd()
    phone_pd_df["source"] = "Phone_Recorded_PD"
    phone_healthy_df = _load_phone_recorded_healthy()
    phone_healthy_df["source"] = "Phone_Recorded_Healthy"

    frames = [phone_pd_df, phone_healthy_df]

    if INCLUDE_PD_ITALIAN:
        phone_pd_italian_df = _load_phone_recorded_pd_italian()
        phone_pd_italian_df["source"] = "Phone_Recorded_PD_Italian"
        frames.append(phone_pd_italian_df)

    if INCLUDE_HEALTHY_ITALIAN:
        phone_healthy_italian_df = _load_phone_recorded_healthy_italian()
        phone_healthy_italian_df["source"] = "Phone_Recorded_Healthy_Italian"
        frames.append(phone_healthy_italian_df)

    if INCLUDE_LOCAL_HEALTHY_TRAINING:
        local_healthy_training_df = _load_phone_recorded_local_healthy_training()
        local_healthy_training_df["source"] = "Local_Healthy_Training"
        frames.append(local_healthy_training_df)

    return frames


def main():
    preprocess = "--preprocess" in sys.argv[1:]
    tag = "phone_only_preprocessed" if preprocess else "phone_only"
    print(f"Mode: {'preprocessed (' + PREPROCESSING_VERSION + ')' if preprocess else 'raw recordings'}")

    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)

    frames = _load_preprocessed_frames() if preprocess else _load_raw_frames()
    df = pd.concat(frames, ignore_index=True)

    X = df[FEATURE_NAMES].values
    y = df["label"].values
    groups = df["participant_id"].values

    print(f"Total recordings: {len(df)}, participants: {df['participant_id'].nunique()}")
    print(f"PD: {sum(y == 1)}  HC: {sum(y == 0)}")

    cv = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE)

    pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("select", SelectKBest(f_classif)),
        ("clf", SVC(kernel="rbf", class_weight="balanced", random_state=RANDOM_STATE, probability=True)),
    ])

    k_options = [3, 5, 7, 10, len(FEATURE_NAMES)]

    param_distributions = [
        {
            "select__k": k_options,
            "clf": [SVC(kernel="rbf", class_weight="balanced", random_state=RANDOM_STATE, probability=True)],
            "clf__C": [0.1, 1, 10, 50, 100],
            "clf__gamma": ["scale", "auto", 0.001, 0.01],
        },
        {
            "select__k": k_options,
            "clf": [RandomForestClassifier(class_weight="balanced", random_state=RANDOM_STATE)],
            "clf__n_estimators": [200, 500],
            "clf__max_depth": [None, 5, 10, 20],
        },
        {
            "select__k": k_options,
            "clf": [HistGradientBoostingClassifier(class_weight="balanced", random_state=RANDOM_STATE)],
            "clf__max_iter": [100, 200],
            "clf__learning_rate": [0.05, 0.1, 0.2],
        },
    ]

    search = RandomizedSearchCV(
        pipe,
        param_distributions=param_distributions,
        n_iter=30,
        scoring="balanced_accuracy",
        cv=cv,
        random_state=RANDOM_STATE,
        n_jobs=1,
        verbose=1,
    )
    search.fit(X, y, groups=groups)

    print("\nBest params:", search.best_params_)
    print("Best CV balanced accuracy (from search):", round(search.best_score_, 4))

    cv_results = pd.DataFrame(search.cv_results_)
    cv_results["algorithm"] = cv_results["param_clf"].apply(lambda c: type(c).__name__)
    cv_results_path = os.path.join(RESULTS_DIR, f"{tag}_cv_results.csv")
    cv_results.sort_values("rank_test_score").to_csv(cv_results_path, index=False)
    print(f"Saved full RandomizedSearchCV comparison ({len(cv_results)} combinations) to {cv_results_path}")

    best_model = search.best_estimator_
    y_pred_cv = cross_val_predict(best_model, X, y, groups=groups, cv=cv)

    acc = accuracy_score(y, y_pred_cv)
    bal_acc = balanced_accuracy_score(y, y_pred_cv)
    report = classification_report(y, y_pred_cv, target_names=["HC", "PD"], digits=4, output_dict=True)
    cm = confusion_matrix(y, y_pred_cv)

    print(f"\nCV accuracy: {acc:.4f}   CV balanced accuracy: {bal_acc:.4f}")
    print(classification_report(y, y_pred_cv, target_names=["HC", "PD"], digits=4))
    print("Confusion matrix:\n", cm)

    best_model.fit(X, y)
    model_path = os.path.join(MODELS_DIR, f"component2_phonation_{tag}.joblib")
    # training_pd_prior: predict.py uses it to balance P(PD) to a 50/50 mix.
    bundle = {"model": best_model, "feature_names": FEATURE_NAMES,
              "training_pd_prior": float(y.mean())}
    if preprocess:
        # The API checks this to know the model expects preprocess_vowel input.
        bundle["preprocessing"] = PREPROCESSING_VERSION
    joblib.dump(bundle, model_path)
    print(f"\nSaved {tag} model to {model_path}")

    metrics = {
        "preprocessing": PREPROCESSING_VERSION if preprocess else None,
        "note": f"Trained on {len(df)} phone-mic recordings across sources: "
                f"{df['source'].value_counts().to_dict()}. "
                f"INCLUDE_PD_ITALIAN={INCLUDE_PD_ITALIAN}, "
                f"INCLUDE_HEALTHY_ITALIAN={INCLUDE_HEALTHY_ITALIAN}, "
                f"INCLUDE_LOCAL_HEALTHY_TRAINING={INCLUDE_LOCAL_HEALTHY_TRAINING}.",
        "best_params": {k: str(v) for k, v in search.best_params_.items()},
        "cv_accuracy": float(acc),
        "cv_balanced_accuracy": float(bal_acc),
        "classification_report": report,
        "confusion_matrix": cm.tolist(),
    }
    metrics_path = os.path.join(RESULTS_DIR, f"{tag}_metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"Saved metrics to {metrics_path}")


if __name__ == "__main__":
    main()
