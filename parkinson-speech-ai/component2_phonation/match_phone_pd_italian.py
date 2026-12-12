"""Map each phone re-recording of an Italian PVS PD vowel back to its speaker.

The files in data/vowel_task/raw/phone_recorded_PD_italian/ were made by
playing original Italian PVS vowel files (VA1/VA2) through a speaker and
recording them on a phone, one after another, on 2026-10-28. Their names are
only timestamps, so the speaker is lost - and several speakers have more than
one file (VA1 and VA2, and some files were re-recorded twice). Giving every
file its own participant ID, as the old loader did, puts the same speaker in
both the training and the test folds of grouped CV.

This recovers the speaker by matching the length of the held vowel (the
preprocess_vowel segment, which survives playback and re-recording almost
unchanged) against every original PD vowel file:
  - kept       : closest original within MATCH_TOLERANCE_S, and the closest
                 phone file for that original (a second re-recording of the
                 same original file is a duplicate and is dropped)
  - duplicate  : another phone file matched the same original more closely
  - uncertain  : no original within MATCH_TOLERANCE_S
  - too_short  : vowel shorter than the analysis window, cannot be matched

Run from parkinson-speech-ai/ (needs data/italian_pvs/raw extracted):
    python -m component2_phonation.match_phone_pd_italian
Writes component2_phonation/phone_recorded_pd_italian_mapping.csv, which the
loaders read. Re-run only if the phone files change.
"""

import glob
import hashlib
import os
import warnings

import pandas as pd

from .italian_pvs_dataset import RAW_DIR as ITALIAN_PVS_RAW_DIR
from .phone_recorded_pd_italian_dataset import MAPPING_CSV, RAW_DIR as PHONE_RAW_DIR
from .preprocessing import VowelTooShortError, preprocess_vowel

PD_GROUP = "28 People with Parkinson's disease"
MATCH_TOLERANCE_S = 0.05


def _vowel_seconds(path):
    """Length of the held vowel preprocess_vowel finds; 0.0 if too short / none."""
    try:
        res = preprocess_vowel(path)
    except VowelTooShortError:
        return 0.0
    if res is None:
        return 0.0
    os.remove(res[0])
    return res[1]["vowel_duration_seconds"]


def _speaker_id(rel_dir):
    """Stable, anonymous participant ID from the original speaker folder path.

    The dataset's folder names hold speakers' first names, so they are hashed
    rather than written into this repo.
    """
    return "PHONE_PD_ITALIAN_" + hashlib.sha1(rel_dir.replace("\\", "/").encode("utf-8")).hexdigest()[:8]


def build_mapping():
    originals = []
    for f in sorted(glob.glob(os.path.join(ITALIAN_PVS_RAW_DIR, PD_GROUP, "**", "VA*.wav"), recursive=True)):
        rel_dir = os.path.relpath(os.path.dirname(f), os.path.join(ITALIAN_PVS_RAW_DIR, PD_GROUP))
        # Only the file name (the dataset's own coded name), not the speaker folder.
        originals.append({"original_file": os.path.basename(f),
                          "speaker_dir": rel_dir, "vowel_s": _vowel_seconds(f)})
    if not originals:
        raise SystemExit(f"No original PD vowel files under {ITALIAN_PVS_RAW_DIR} - extract italian_pvs.zip first.")
    orig = pd.DataFrame(originals)

    rows = []
    for f in sorted(glob.glob(os.path.join(PHONE_RAW_DIR, "*"))):
        name = os.path.basename(f)
        v = _vowel_seconds(f)
        if v == 0.0:
            rows.append({"phone_file": name, "phone_vowel_s": 0.0, "status": "too_short"})
            continue
        diffs = (orig["vowel_s"] - v).abs()
        best = orig.loc[diffs.idxmin()]
        rows.append({
            "phone_file": name,
            "phone_vowel_s": round(v, 3),
            "original_file": best["original_file"],
            "original_vowel_s": round(best["vowel_s"], 3),
            "diff_s": round(float(diffs.min()), 3),
            "participant_id": _speaker_id(best["speaker_dir"]),
            "status": "kept" if diffs.min() <= MATCH_TOLERANCE_S else "uncertain",
        })
    m = pd.DataFrame(rows)

    # Two phone files of the same original file: keep the closer one only.
    kept = m[m["status"] == "kept"].sort_values("diff_s")
    dup_index = kept[kept.duplicated("original_file", keep="first")].index
    m.loc[dup_index, "status"] = "duplicate"
    return m


def main():
    warnings.filterwarnings("ignore")
    m = build_mapping()
    m.to_csv(MAPPING_CSV, index=False)
    kept = m[m["status"] == "kept"]
    print(m["status"].value_counts().to_string())
    print(f"\nKept {len(kept)} recordings from {kept['participant_id'].nunique()} speakers.")
    print(f"Wrote {MAPPING_CSV}")


if __name__ == "__main__":
    main()
