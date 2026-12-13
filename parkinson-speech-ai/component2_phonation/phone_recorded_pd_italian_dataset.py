"""Phone re-recordings of Italian PVS PD sustained vowels.

Only files listed as "kept" in phone_recorded_pd_italian_mapping.csv are
used, with the speaker's participant ID from that file (see
match_phone_pd_italian.py for why: the file names are timestamps, and several
files are the same speaker or even the same original recording).
"""

import os
import glob

import pandas as pd

from .features import extract_phonation_features, FEATURE_NAMES

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW_DIR = os.path.join(REPO_ROOT, "data", "vowel_task", "raw", "phone_recorded_PD_italian")
MAPPING_CSV = os.path.join(os.path.dirname(__file__), "phone_recorded_pd_italian_mapping.csv")

_AUDIO_EXTENSIONS = (".wav", ".m4a", ".mp4", ".ogg", ".mp3")


def load_participant_map():
    """{phone file name: speaker participant ID} for the kept recordings."""
    if not os.path.exists(MAPPING_CSV):
        raise FileNotFoundError(
            f"{MAPPING_CSV} is missing. Run: python -m component2_phonation.match_phone_pd_italian"
        )
    m = pd.read_csv(MAPPING_CSV)
    kept = m[m["status"] == "kept"]
    return dict(zip(kept["phone_file"], kept["participant_id"]))


def apply_participant_map(df):
    """Keep only mapped recordings of a features frame and set their speaker IDs."""
    id_map = load_participant_map()
    df = df[df["filename"].isin(id_map)].copy()
    df["participant_id"] = df["filename"].map(id_map)
    return df


def build_phone_recorded_pd_italian_features(verbose=True):
    id_map = load_participant_map()
    files = sorted(
        f for f in glob.glob(os.path.join(RAW_DIR, "*"))
        if os.path.splitext(f)[1].lower() in _AUDIO_EXTENSIONS and os.path.basename(f) in id_map
    )

    rows = []
    for i, filepath in enumerate(files):
        filename = os.path.basename(filepath)

        if verbose:
            print(f"[{i + 1}/{len(files)}] {filename}")

        try:
            feats = extract_phonation_features(filepath)
        except Exception as exc:
            print(f"  ERROR extracting {filepath}: {exc}")
            continue
        if feats is None:
            print(f"  Skipped (no voiced frames): {filepath}")
            continue

        feats["filename"] = filename
        feats["participant_id"] = id_map[filename]
        feats["task"] = "SustainedVowelA"
        feats["label"] = 1
        feats["label_name"] = "PD"
        rows.append(feats)

    df = pd.DataFrame(rows)
    ordered_cols = ["filename", "participant_id", "task"] + FEATURE_NAMES + ["label", "label_name"]
    return df[ordered_cols]
