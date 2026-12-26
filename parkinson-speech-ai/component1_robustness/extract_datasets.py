"""Unpack only the recordings Component 1 needs from the two downloaded dataset zips.

    data/italian_pvs/italian_pvs.zip  (Italian Parkinson's Voice and Speech, IEEE DataPort)
        -> data/italian_pvs/raw/<group>/.../VA*.wav   sustained vowel "a" (the gate's vowel task)
        -> data/italian_pvs/raw/<group>/.../D1*.wav   "pa" repeated, D2*.wav "ta" repeated (DDK)
       Same folder and layout Component 3's italian_ddk_dataset.py extracts its D1/D2 files to,
       so it finds them already unpacked.
    data/mdvr_kcl/*.zip  (MDVR-KCL, Zenodo 2867216: smartphone recordings)
        -> data/mdvr_kcl/raw/.../ReadText/.../*.wav    read text (it has no vowel or DDK task)

Usage (from parkinson-speech-ai/):
    python -m component1_robustness.extract_datasets
Prints how many files of each kind it unpacked; files already unpacked are skipped.
"""

from __future__ import annotations

import collections
import zipfile
from pathlib import Path

from component1_robustness.config import REPO_ROOT

ITALIAN_ZIP = REPO_ROOT / "data" / "italian_pvs" / "italian_pvs.zip"
ITALIAN_CODES = ("VA", "D1", "D2")          # vowel "a"; "pa" and "ta" repetition
MDVR_DIR = REPO_ROOT / "data" / "mdvr_kcl"
MDVR_TASK = "readtext"


def _extract(zip_path: Path, out_dir: Path, wanted) -> collections.Counter:
    """Extract the .wav members for which wanted(member_path) gives a label; count per label."""
    counts = collections.Counter()
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            if not member.lower().endswith(".wav") or "__macosx" in member.lower():
                continue
            label = wanted(member)
            if label is None:
                continue
            target = out_dir / member
            if not target.resolve().is_relative_to(out_dir.resolve()):   # unsafe path in the zip
                continue
            if not target.exists():
                zf.extract(member, out_dir)
            counts[label] += 1
    return counts


def italian_label(member: str) -> str | None:
    name = Path(member).name.upper()
    code = next((c for c in ITALIAN_CODES if name.startswith(c)), None)
    return None if code is None else f"{Path(member).parts[0]} / {code}"


def mdvr_label(member: str) -> str | None:
    parts = Path(member).parts
    task = next((p for p in parts if p.lower().replace(" ", "") == MDVR_TASK), None)
    return None if task is None else " / ".join(p for p in parts[-3:-1])


def main() -> None:
    if ITALIAN_ZIP.is_file():
        counts = _extract(ITALIAN_ZIP, ITALIAN_ZIP.parent / "raw", italian_label)
        print(f"Italian PVS -> {ITALIAN_ZIP.parent / 'raw'}")
        for label, n in sorted(counts.items()):
            print(f"  {label}: {n}")
        if not counts:
            with zipfile.ZipFile(ITALIAN_ZIP) as zf:
                prefixes = collections.Counter(Path(n).name[:2].upper() for n in zf.namelist() if n.lower().endswith(".wav"))
            print(f"  nothing matched {ITALIAN_CODES}; file name starts found: {dict(prefixes.most_common(15))}")
    else:
        print(f"Not found: {ITALIAN_ZIP}")

    zips = sorted(MDVR_DIR.glob("*.zip"))
    if zips:
        counts = _extract(zips[0], MDVR_DIR / "raw", mdvr_label)
        print(f"MDVR-KCL -> {MDVR_DIR / 'raw'}")
        for label, n in sorted(counts.items()):
            print(f"  {label}: {n}")
        if not counts:
            with zipfile.ZipFile(zips[0]) as zf:
                folders = collections.Counter("/".join(Path(n).parts[:2]) for n in zf.namelist())
            print(f"  no '{MDVR_TASK}' folder found; folders: {dict(folders.most_common(10))}")
    else:
        print(f"Not found: a .zip in {MDVR_DIR}")


if __name__ == "__main__":
    main()
