"""Step 5 media benchmark: does the gate still decide well when real media plays in the room?

The other benchmark (benchmark.py) uses generated degradations (white noise, a
fake reverb, clipping). Here REAL recordings are used on both sides:

    takes  - real clean takes per task (config media_benchmark.takes): the user's
             app takes and the AH dataset vowels for "vowel", the user's
             "pa-ta-ka" takes for "ddk". Only takes the gate PASSES clean are used
             (a take that already fails cannot show what media does to it).
    media  - real music and real people talking (config media_benchmark.media_dir,
             sub-folders music/ and speech/): what a TV, YouTube or radio adds.

Each take is mixed with one music clip and one speech clip (picked and offset by
a seeded random generator, so every run is identical) at each voice-to-media
level in media_benchmark.levels_db (+20 dB = media far below the voice, 0 dB =
as loud as the voice, -5 dB = louder than the voice). The mix is clipped to
[-1, 1] like a real microphone input. Each mix goes through the full gate
(pipeline.run_gate) and is labelled the same way as the rest of Component 1:

    vowel: reliable = Component 2 gives the same answer, with about the same
           confidence, as on the clean take (labels.label_clip, config labels)
    ddk:   reliable = Component 3's features stay within ddk_feature_tolerances
           of the clean take (Component 3 has no trained model to ask yet)

Then, per task x media kind x level:
    pass rate, reliable rate,
    false accept rate = PASSED but unreliable / all unreliable  (bad audio let through)
    false reject rate = FAILED but reliable  / all reliable     (good audio thrown away)
and the gate's fail reasons.

Usage (from parkinson-speech-ai/):
    python -m component1_robustness.media_benchmark
Outputs (results/component1/media_benchmark/): media_benchmark.csv (one row per
mix), media_summary.csv and media_summary.md.
"""

from __future__ import annotations

import copy
import glob
import math
import shutil
import tempfile
import zlib
from pathlib import Path

import librosa
import numpy as np
import pandas as pd
import soundfile as sf

from component1_robustness.config import REPO_ROOT, load_config, resolve_path
from component1_robustness.features_check import (
    compare_features, ddk_features, load_component2_model, phonation_features, predict_component2,
)
from component1_robustness.gate_models import load_gate_model
from component1_robustness.labels import RELIABLE, label_clip, label_settings
from component1_robustness.pipeline import WAV_SUBTYPE, run_gate
from component1_robustness.quality_metrics import rms_level

MEDIA_KINDS = ("music", "speech")
MEDIA_EXTENSIONS = (".wav", ".ogg", ".flac", ".mp3")
OUT_DIR_NAME = "media_benchmark"


# --- Inputs ------------------------------------------------------------------------------

def find_takes(config: dict) -> dict[str, list[Path]]:
    """Real clean takes per task, from the glob patterns in media_benchmark.takes."""
    takes = {}
    for task, patterns in config["media_benchmark"]["takes"].items():
        files = set()
        for pattern in patterns:
            files.update(Path(p) for p in glob.glob(str(REPO_ROOT / pattern), recursive=True))
        takes[task] = sorted(files)
    return takes


def find_media(config: dict) -> dict[str, list[Path]]:
    """Real media clips: <media_dir>/music/* and <media_dir>/speech/*."""
    media_dir = REPO_ROOT / config["media_benchmark"]["media_dir"]
    return {kind: sorted(p for p in (media_dir / kind).glob("*") if p.suffix.lower() in MEDIA_EXTENSIONS)
            for kind in MEDIA_KINDS}


def mix_rng(seed: int, take_name: str, kind: str) -> np.random.Generator:
    """Same media clip and offset for the same take and media kind in every run."""
    return np.random.default_rng([seed, zlib.crc32(take_name.encode()), zlib.crc32(kind.encode())])


# --- Mixing ------------------------------------------------------------------------------

def media_segment(media: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """n samples of the media clip from a random start (looped if the clip is shorter)."""
    if len(media) >= n:
        start = int(rng.integers(0, len(media) - n + 1))
        return media[start:start + n]
    return np.tile(media, math.ceil(n / len(media)))[:n]


def media_gain(voice: np.ndarray, media: np.ndarray, voice_to_media_db: float) -> float:
    """Gain that makes rms(voice) / rms(gain * media) = voice_to_media_db (0 for silent media)."""
    if not np.any(media):
        return 0.0
    return rms_level(voice) / (10 ** (voice_to_media_db / 20)) / rms_level(media)


def mix_media(voice: np.ndarray, media: np.ndarray, voice_to_media_db: float) -> np.ndarray:
    """voice + media scaled so rms(voice) / rms(media) = voice_to_media_db; clipped to [-1, 1]."""
    return np.clip(voice + media_gain(voice, media, voice_to_media_db) * media, -1.0, 1.0)


# --- Reliability -------------------------------------------------------------------------

class ReliabilityJudge:
    """Is a mix still reliable for the component it goes to? (see the module docstring)"""

    def __init__(self, config: dict):
        self.config = config
        self.c2_model, self.c2_features = load_component2_model(config)
        self.require_features, self.max_p_shift = label_settings(config)

    def clean_reference(self, task: str, y: np.ndarray, sr: int) -> dict | None:
        """What the receiving component gets from the clean take; None if it gets nothing."""
        if task == "vowel":
            feats = phonation_features(y, sr)
            if feats is None:
                return None
            pred, p_pd = predict_component2(self.c2_model, self.c2_features, feats)
            return {"feats": feats, "pred": pred, "p_pd": p_pd}
        feats = ddk_features(y, sr)
        return None if feats is None else {"feats": feats}

    def judge(self, task: str, clean: dict, y: np.ndarray, sr: int) -> dict:
        if task == "vowel":
            feats = phonation_features(y, sr)
            pred, p_pd = predict_component2(self.c2_model, self.c2_features, feats)
            label = label_clip(clean["feats"], feats, clean["pred"], pred, self.config["feature_tolerances"],
                               clean_p_pd=clean["p_pd"], degraded_p_pd=p_pd,
                               max_p_shift=self.max_p_shift, require_features=self.require_features)
            return {"reliable": label == RELIABLE, "clean_prediction": clean["pred"], "mixed_prediction": pred,
                    "clean_p_pd": clean["p_pd"], "mixed_p_pd": p_pd}
        check = compare_features(clean["feats"], ddk_features(y, sr), self.config["ddk_feature_tolerances"])
        return {"reliable": check["preserved"],
                **{f"diff_{name}": diff for name, diff in check["per_feature"].items()}}


# --- Running -----------------------------------------------------------------------------

def _gate_once(y: np.ndarray, sr: int, task: str, config: dict, gate, work: Path) -> dict:
    """Run the full gate on audio in memory; its output folder is deleted afterwards."""
    path = work / "take.wav"
    sf.write(path, y, sr, subtype=WAV_SUBTYPE)
    report = run_gate(path, task, config, gate)
    shutil.rmtree(work / "out", ignore_errors=True)
    return report


def run_media_benchmark(config: dict, limit_per_task: int | None = None) -> pd.DataFrame:
    """One row per (take, media kind, level), plus one "clean" row per usable take."""
    section = config["media_benchmark"]
    takes, media_files = find_takes(config), find_media(config)
    for kind in MEDIA_KINDS:
        if not media_files[kind]:
            raise FileNotFoundError(f"No {kind} clips in {section['media_dir']}/{kind}/")

    work = Path(tempfile.mkdtemp(prefix="c1_media_"))
    run_config = copy.deepcopy(config)
    run_config["paths"]["outputs"] = str(work / "out")   # absolute: overrides the repo root
    gate = load_gate_model(config["gate_model"], config)
    judge = ReliabilityJudge(config)
    media_cache: dict[tuple[Path, int], np.ndarray] = {}

    rows = []
    try:
        for task, files in takes.items():
            used = 0
            for path in files:
                if limit_per_task is not None and used >= limit_per_task:
                    break
                y, sr = librosa.load(path, sr=None, mono=True)
                base = {"task": task, "take": str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)}
                clean_report = _gate_once(y, sr, task, run_config, gate, work)
                clean = judge.clean_reference(task, y, sr)
                if clean_report["decision"] != "PASS" or clean is None:
                    # a clean PASS that gives the receiving component no features cannot be labelled
                    reason = clean_report["reason"] if clean_report["decision"] != "PASS" else "no_features_clean"
                    rows.append({**base, "media_kind": "clean", "media_clip": "", "voice_to_media_db": math.nan,
                                 "decision": clean_report["decision"], "reason": reason, "used": False})
                    continue
                used += 1
                rows.append({**base, "media_kind": "clean", "media_clip": "", "voice_to_media_db": math.nan,
                             "decision": "PASS", "reason": "ok", "used": True, "reliable": True})
                for kind in MEDIA_KINDS:
                    rng = mix_rng(config["seed"], path.name, kind)
                    clip = media_files[kind][int(rng.integers(0, len(media_files[kind])))]
                    if (clip, sr) not in media_cache:
                        media_cache[(clip, sr)] = librosa.load(clip, sr=sr, mono=True)[0]
                    segment = media_segment(media_cache[(clip, sr)], len(y), rng)
                    for level in section["levels_db"]:
                        mixed = mix_media(y, segment, float(level))
                        report = _gate_once(mixed, sr, task, run_config, gate, work)
                        rows.append({**base, "media_kind": kind, "media_clip": clip.name,
                                     "voice_to_media_db": float(level), "decision": report["decision"],
                                     "reason": report["reason"], "quality_score": report["quality_score"],
                                     "used": True, **judge.judge(task, clean, mixed, sr)})
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return pd.DataFrame(rows)


# --- Summary -----------------------------------------------------------------------------

def summarise(table: pd.DataFrame) -> pd.DataFrame:
    """Per task x media kind x level: pass/reliable rates, false accept/reject, fail reasons."""
    mixes = table[(table["media_kind"] != "clean") & table["used"]]
    rows = []
    for (task, kind, level), g in mixes.groupby(["task", "media_kind", "voice_to_media_db"], sort=True):
        passed, reliable = g["decision"].eq("PASS"), g["reliable"].astype(bool)
        n_rel, n_unrel = int(reliable.sum()), int((~reliable).sum())
        reasons = g.loc[~passed, "reason"].value_counts()
        rows.append({
            "task": task, "media_kind": kind, "voice_to_media_db": level, "n": len(g),
            "pass_rate": passed.mean(), "reliable_rate": reliable.mean(),
            "false_accept_rate": (passed & ~reliable).sum() / n_unrel if n_unrel else math.nan,
            "false_reject_rate": (~passed & reliable).sum() / n_rel if n_rel else math.nan,
            "n_reliable": n_rel, "n_unreliable": n_unrel,
            "fail_reasons": ", ".join(f"{r} {c}" for r, c in reasons.items()),
        })
    summary = pd.DataFrame(rows)
    if len(summary):
        summary = summary.sort_values(["task", "media_kind", "voice_to_media_db"], ascending=[True, True, False])
    return summary


def _pct(x: float) -> str:
    return "-" if isinstance(x, float) and math.isnan(x) else f"{100 * x:.0f}%"


def summary_markdown(table: pd.DataFrame, summary: pd.DataFrame) -> str:
    clean = table[table["media_kind"] == "clean"]
    lines = ["# Component 1 - real media benchmark", ""]
    for task, g in clean.groupby("task"):
        skipped = g[~g["used"]]
        why = ", ".join(f"{r} {c}" for r, c in skipped["reason"].value_counts().items())
        lines.append(f"- {task}: {int(g['used'].sum())} clean takes used"
                     + (f"; {len(skipped)} skipped (clean take already fails: {why})" if len(skipped) else ""))
    lines += ["", "| Task | Media | Voice-to-media | n | Pass | Reliable | False accept | False reject | Fail reasons |",
              "|---|---|---|---|---|---|---|---|---|"]
    for r in summary.itertuples():
        lines.append(f"| {r.task} | {r.media_kind} | {r.voice_to_media_db:+g} dB | {r.n} | {_pct(r.pass_rate)} | "
                     f"{_pct(r.reliable_rate)} | {_pct(r.false_accept_rate)} ({r.n_unreliable}) | "
                     f"{_pct(r.false_reject_rate)} ({r.n_reliable}) | {r.fail_reasons or '-'} |")
    lines += ["", "False accept = passed but unreliable / all unreliable (count in brackets); "
              "false reject = failed but reliable / all reliable.", ""]
    return "\n".join(lines)


def main() -> None:
    config = load_config()
    table = run_media_benchmark(config)
    summary = summarise(table)
    out_dir = resolve_path(config, "results") / OUT_DIR_NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(out_dir / "media_benchmark.csv", index=False)
    summary.to_csv(out_dir / "media_summary.csv", index=False)
    text = summary_markdown(table, summary)
    (out_dir / "media_summary.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved to {out_dir}")


if __name__ == "__main__":
    main()
