"""Training-data augmentation experiment for the phone-only vowel model.

Usage:
    python -m component2_phonation.augment_experiment
    python -m component2_phonation.augment_experiment --with-italian-pd

Question: does adding changed copies of our own recordings to the TRAINING
data improve accuracy on real, unseen speakers?

Step 1 (cached): for every recording train_phone_only --preprocess uses,
make these copies, each run through the same window + peak normalisation +
extract_phonation_features as the real clip:
  crop_early / crop_late  another 2 s window from the same held vowel
                          (only when the vowel is long enough that the
                          windows differ by >= 0.25 s): real voice, not made up
  noise30 / noise20       centred window + white noise at 30 / 20 dB SNR
  tel                     centred window band-limited to 4 kHz (8 kHz phone line)
A gain change is not used: peak normalisation would undo it.

Step 2: repeated grouped 5-fold CV over the REAL recordings only. In each
fold, copies are added only for speakers in the training part (a copy keeps
its original's participant_id, so it can never sit on the other side of the
split from its original). Test folds are real recordings only, so every
number is directly comparable with phone_only_preprocessed_metrics.json.
"""

import hashlib
import os
import sys
import json

import librosa
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.metrics import accuracy_score, balanced_accuracy_score, recall_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from .features import FEATURE_NAMES, extract_phonation_features
from .preprocessing import (
    ANALYSIS_WINDOW_SECONDS,
    PEAK_TARGET,
    PREPROCESSING_VERSION,
    TARGET_SR,
    _write_temp_wav,
    find_held_vowel,
)
from .train_phone_only import RESULTS_DIR, _PREPROCESSED_SOURCES
from common.model_evaluation import RANDOM_STATE

AUG_TYPES = ["crop_early", "crop_late", "noise30", "noise20", "tel"]
CONFIGS = {
    "none": [],
    "crops": ["crop_early", "crop_late"],
    "noise": ["noise30", "noise20"],
    "tel": ["tel"],
    "all": AUG_TYPES,
}
SEEDS = [RANDOM_STATE] + list(range(1, 10))
MIN_WINDOW_SHIFT_S = 0.25
VERSION = PREPROCESSING_VERSION.split("-")[0]
AUG_CSV = os.path.join(RESULTS_DIR, f"augmented_{VERSION}_features.csv")

MODELS = {
    # v2's selected model (k=10 is all 10 features). probability=False:
    # predict() uses the decision function either way, and it is faster.
    "svc_C100_g0.01 (v2 model)": Pipeline([
        ("scaler", StandardScaler()), ("select", SelectKBest(f_classif, k=10)),
        ("clf", SVC(C=100, gamma=0.01, class_weight="balanced", random_state=RANDOM_STATE))]),
    "svc_C1_scale": Pipeline([
        ("scaler", StandardScaler()), ("select", SelectKBest(f_classif, k=10)),
        ("clf", SVC(C=1, gamma="scale", class_weight="balanced", random_state=RANDOM_STATE))]),
    "rf_500": Pipeline([
        ("scaler", StandardScaler()), ("select", SelectKBest(f_classif, k=10)),
        ("clf", RandomForestClassifier(n_estimators=500, class_weight="balanced",
                                       random_state=RANDOM_STATE, n_jobs=-1))]),
}


def _load_real(with_italian_pd):
    """Real preprocessed features from train_phone_only's caches, with raw_dir."""
    frames = []
    for raw_dir, _prefix, _label, source, included, map_loader in _PREPROCESSED_SOURCES:
        if not (included or (with_italian_pd and source == "Phone_Recorded_PD_Italian")):
            continue
        csv_path = os.path.join(RESULTS_DIR, f"{source.lower()}_preprocessed_{VERSION}_features.csv")
        if not os.path.exists(csv_path):
            sys.exit(f"Missing {csv_path}: run `python -m component2_phonation.train_phone_only --preprocess` first.")
        df = pd.read_csv(csv_path)
        if map_loader:
            participant_map = map_loader()
            df = df[df["filename"].isin(participant_map)].copy()
            df["participant_id"] = df["filename"].map(participant_map)
        df["raw_dir"] = raw_dir
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def _features_of(clip):
    peak = np.max(np.abs(clip))
    if peak <= 0:
        return None
    path = _write_temp_wav(clip * (PEAK_TARGET / peak), TARGET_SR)
    try:
        return extract_phonation_features(path)
    finally:
        os.remove(path)


def _augmented_clips(filepath):
    """{aug_type: clip} for one recording (un-normalised, TARGET_SR)."""
    found = find_held_vowel(filepath)
    if found is None:
        return {}
    y, vs, ve = found
    win = int(ANALYSIS_WINDOW_SECONDS * TARGET_SR)
    spare = (ve - vs) - ANALYSIS_WINDOW_SECONDS

    def clip_at(start_s):
        i = int(round(start_s * TARGET_SR))
        return y[i:i + win]

    centre = clip_at((vs + ve) / 2 - ANALYSIS_WINDOW_SECONDS / 2)
    if spare < 0 or centre.size < win:
        return {}
    clips = {}
    # Fractions 0.15 / 0.85 of the spare time: away from the unstable onset/offset.
    if 0.35 * spare >= MIN_WINDOW_SHIFT_S:
        clips["crop_early"] = clip_at(vs + 0.15 * spare)
        clips["crop_late"] = clip_at(vs + 0.85 * spare)

    seed = int(hashlib.sha1(os.path.basename(filepath).encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    rms = np.sqrt(np.mean(centre ** 2))
    for snr in (30, 20):
        clips[f"noise{snr}"] = centre + rng.normal(0, rms / (10 ** (snr / 20)), centre.size)
    narrow = librosa.resample(centre, orig_sr=TARGET_SR, target_sr=8000)
    clips["tel"] = librosa.resample(narrow, orig_sr=8000, target_sr=TARGET_SR)[:win]
    return clips


def build_augmented(real):
    """Step 1, cached and incremental per (source, filename)."""
    cached = pd.read_csv(AUG_CSV) if os.path.exists(AUG_CSV) else pd.DataFrame(columns=["source", "filename"])
    done = set(zip(cached["source"], cached["filename"]))
    todo = real[[(s, f) not in done for s, f in zip(real["source"], real["filename"])]]
    rows = []
    for n, (_, r) in enumerate(todo.iterrows(), 1):
        print(f"[augment {n}/{len(todo)}] {r['source']} {r['filename']}", flush=True)
        try:
            clips = _augmented_clips(os.path.join(r["raw_dir"], r["filename"]))
        except Exception as exc:  # one bad file must not stop the run
            print(f"  ERROR: {exc}")
            clips = {}
        # A marker row so a file with no usable copies is not retried.
        rows.append({"source": r["source"], "filename": r["filename"], "aug": "_done"})
        for aug, clip in clips.items():
            feats = _features_of(clip)
            if feats is not None:
                rows.append({**feats, "source": r["source"], "filename": r["filename"], "aug": aug})
    if rows:
        cached = pd.concat([cached, pd.DataFrame(rows)], ignore_index=True)
        cached.to_csv(AUG_CSV, index=False)
    return cached


def evaluate(real, aug):
    """Step 2: repeated grouped CV, copies of training speakers in training only."""
    aug = aug[aug["aug"].isin(AUG_TYPES)].merge(
        real[["source", "filename", "participant_id", "label"]], on=["source", "filename"])
    aug = aug.dropna(subset=FEATURE_NAMES)
    X, y, groups = real[FEATURE_NAMES].values, real["label"].values, real["participant_id"].values

    rows, per_source = [], []
    for seed in SEEDS:
        folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed).split(X, y, groups))
        for model_name, model in MODELS.items():
            for config, types in CONFIGS.items():
                pred = np.empty_like(y)
                n_train = []
                for train_idx, test_idx in folds:
                    extra = aug[aug["aug"].isin(types) & aug["participant_id"].isin(set(groups[train_idx]))]
                    X_tr = np.vstack([X[train_idx], extra[FEATURE_NAMES].values])
                    y_tr = np.concatenate([y[train_idx], extra["label"].values])
                    n_train.append(len(y_tr))
                    pred[test_idx] = clone(model).fit(X_tr, y_tr).predict(X[test_idx])
                rows.append({
                    "seed": seed, "model": model_name, "config": config,
                    "mean_train_size": float(np.mean(n_train)),
                    "accuracy": accuracy_score(y, pred),
                    "balanced_accuracy": balanced_accuracy_score(y, pred),
                    "pd_recall": recall_score(y, pred, pos_label=1),
                    "hc_recall": recall_score(y, pred, pos_label=0),
                })
                if seed == RANDOM_STATE:
                    ok = pd.Series(pred == y).groupby(real["source"].values).mean()
                    per_source.append({"model": model_name, "config": config, **ok.round(3).to_dict()})
    return pd.DataFrame(rows), pd.DataFrame(per_source)


def main():
    with_italian_pd = "--with-italian-pd" in sys.argv[1:]
    tag = "augmentation_experiment" + ("_with_italian_pd" if with_italian_pd else "")
    real = _load_real(with_italian_pd)
    print(f"Real recordings: {len(real)} ({real['participant_id'].nunique()} participants), "
          f"PD {int((real.label == 1).sum())} / HC {int((real.label == 0).sum())}")

    aug = build_augmented(real)
    usable = aug[aug["aug"].isin(AUG_TYPES)].merge(real[["source", "filename"]], on=["source", "filename"])
    print("Augmented copies per type:", usable["aug"].value_counts().to_dict())

    results, per_source = evaluate(real, aug)
    results.to_csv(os.path.join(RESULTS_DIR, f"{tag}_runs.csv"), index=False)

    metrics = ["accuracy", "balanced_accuracy", "pd_recall", "hc_recall"]
    summary = results.groupby(["model", "config"], sort=False)[metrics + ["mean_train_size"]].agg(["mean", "std"])
    seed42 = results[results.seed == RANDOM_STATE].set_index(["model", "config"])[metrics]

    pd.set_option("display.width", 200)
    print(f"\nMean ± std over {len(SEEDS)} different CV splits (test folds = real recordings only):")
    for (model, config), r in summary.iterrows():
        print(f"  {model:28s} {config:6s} train≈{r[('mean_train_size', 'mean')]:5.0f}  "
              + "  ".join(f"{m}={r[(m, 'mean')]:.3f}±{r[(m, 'std')]:.3f}" for m in metrics))
    print(f"\nSplit seed {RANDOM_STATE} only (same split as phone_only_preprocessed_metrics.json):")
    print(seed42.round(3).to_string())
    print("\nPer-source accuracy, split seed 42:")
    print(per_source.to_string(index=False))

    out = {
        "preprocessing": PREPROCESSING_VERSION,
        "with_italian_pd": with_italian_pd,
        "n_real": int(len(real)),
        "augmented_copies": usable["aug"].value_counts().to_dict(),
        "seeds": SEEDS,
        "summary": {f"{m} | {c}": {k: float(summary.loc[(m, c), (k, "mean")]) for k in metrics}
                    for m, c in summary.index},
        "summary_std": {f"{m} | {c}": {k: float(summary.loc[(m, c), (k, "std")]) for k in metrics}
                        for m, c in summary.index},
        "seed42": {f"{m} | {c}": seed42.loc[(m, c)].to_dict() for m, c in seed42.index},
        "per_source_seed42": per_source.to_dict(orient="records"),
    }
    with open(os.path.join(RESULTS_DIR, f"{tag}.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved {tag}.json and {tag}_runs.csv to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
