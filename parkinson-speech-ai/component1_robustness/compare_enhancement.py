"""Which enhancement brings a noisy take back CLOSER TO ITS CLEAN ORIGINAL?

The reference is always the clean original take, never a component's model: the gate
sits in front of both Component 2 and Component 3, so enhancement is judged with
measures from voice research and an independent standard feature set.

Takes and noise are real (config enhancement_evaluation):
    vowel takes  reference_takes: AH dataset vowels (studio recordings, up to max_takes).
                 NOT the user's app takes: the laptop recordings carry strong rumble below
                 80 Hz (4-20 dB below the whole take; the studio vowels 32-41 dB), which
                 inflates shimmer (19.8% -> 15.2% once high-passed) and lowers HNR by ~2 dB,
                 so they are not a clean reference - any method that removes the rumble
                 would be scored as moving AWAY from "clean".
    ddk takes    the user's "pa-ta-ka" takes (media_benchmark.takes.ddk); their syllable
                 beats are measured at 300-3400 Hz, so the rumble does not affect them
    noise        room   - the user's 6 silent takes (real room noise), first 0.3 s skipped
                 music  - data/component1_media/music
                 speech - data/component1_media/speech (people talking)
Each take is mixed with each noise at every voice-to-noise level (levels_db; 30 dB is
the level voice research needs for reliable jitter/shimmer). A second, separate stretch
of the same noise, scaled the same way, plays the room check clip (ROOM_CLIP_S) for
methods that need a noise sample.

Judged per method, against the clean take (vowel takes, over the clean take's steady part):
    1. clinical voice measures (clinical_measures.py, Praat): F0, jitter, shimmer, HNR,
       CPPS - error vs clean, and whether the method moved each one closer to or
       further from clean than doing nothing
    2. eGeMAPS (Eyben et al., IEEE TAC 2016; openSMILE, 88 features): mean distance to
       clean, each feature scaled by its spread across the clean takes
    3. SI-SDR, STOI, PESQ (wide-band, 16 kHz) vs clean: listening quality, secondary
Methods include RNNoise, the generic baseline the proposal names (needs `pip install pyrnnoise`).
    4. pa-ta-ka: syllable beats (task_check.syllable_beats) - rate and count vs clean
    5. Component 2 (vowel: same answer and confidence) and Component 3 (ddk: features
       within tolerance): reported for information only, they do not decide
Also: the SNR estimate (clinical_measures.snr_db with the room clip) next to the level
that was mixed in, to check the estimator the gate reports.

Usage (from parkinson-speech-ai/; needs `pip install opensmile` for eGeMAPS):
    python -m component1_robustness.compare_enhancement
Outputs (results/component1_robustness/enhancement_evaluation/):
    enhancement_evaluation_raw.csv, enhancement_evaluation_summary.csv, enhancement_evaluation_summary.md
"""

from __future__ import annotations

import math
import multiprocessing
from functools import partial
from pathlib import Path

import librosa
import numpy as np
import pandas as pd

from component1_robustness import media_benchmark as mb
from component1_robustness.clinical_measures import (
    MEASURES, measure_errors, snr_db, steady_segment, voice_measures,
)
from component1_robustness.config import REPO_ROOT, load_config, resolve_path
from component1_robustness.enhancement import enhance, method_available
from component1_robustness.room_check import DEFAULT_ROOM_CHECK
from component1_robustness.task_check import syllable_beats

ROOM_NOISE_GLOB = "component1_robustness/tests/data/real_no_speech/*.wav"
ROOM_CLIP_S = 2.5          # the room check clip after its skip
NOISE_KINDS = ("room", "music", "speech")
OUT_DIR_NAME = "enhancement_evaluation"
PESQ_SR = 16000

# (label, steps). Each step is (enhancement method, options); "room" = the room check clip.
METHODS = [
    ("none", []),
    ("highpass 80 Hz (current)", [("highpass", {})]),
    ("highpass + stationary (room clip)", [("highpass", {}), ("noisereduce_stationary", {"noise_ref": "room"})]),
    ("highpass + stationary 0.5 (room clip)",
     [("highpass", {}), ("noisereduce_stationary", {"noise_ref": "room", "prop_decrease": 0.5})]),
    ("nonstationary", [("noisereduce_nonstationary", {})]),
    ("wiener", [("wiener", {})]),
    ("rnnoise (proposal baseline)", [("rnnoise", {})]),
]


# --- Noise -------------------------------------------------------------------------------

def room_noise(sr: int) -> np.ndarray:
    """The user's silent takes, each without the room check's skip (mic switching on), joined end to end."""
    parts = []
    for path in sorted(REPO_ROOT.glob(ROOM_NOISE_GLOB)):
        y = librosa.load(path, sr=sr, mono=True)[0]
        parts.append(y[int(DEFAULT_ROOM_CHECK["skip_start_s"] * sr):])
    return np.concatenate(parts)


def noise_sources(config: dict, sr: int) -> dict[str, list[np.ndarray]]:
    media = mb.find_media(config)
    return {"room": [room_noise(sr)],
            **{kind: [librosa.load(p, sr=sr, mono=True)[0] for p in media[kind]] for kind in mb.MEDIA_KINDS}}


# --- Methods and scores --------------------------------------------------------------------

def available_methods() -> list:
    """METHODS whose packages are installed (RNNoise needs `pip install pyrnnoise`)."""
    return [(label, steps) for label, steps in METHODS if all(method_available(m) for m, _ in steps)]


def run_method(steps, y: np.ndarray, room: np.ndarray, sr: int, seed: int) -> np.ndarray:
    """Apply each step; the room clip goes through the same steps, so a noise sample
    always matches the audio it is used on."""
    out, ref = y, room
    for method, options in steps:
        opts = dict(options)
        if opts.get("noise_ref") == "room":
            opts["noise_ref"] = ref
        out = enhance(out, sr, method, seed, **opts)
        if method != "noisereduce_stationary":
            ref = enhance(ref, sr, method, seed)
    return out


def si_sdr(reference: np.ndarray, estimate: np.ndarray) -> float:
    """Scale-invariant signal-to-distortion ratio (dB) of estimate vs reference."""
    reference = reference - reference.mean()
    estimate = estimate - estimate.mean()
    target = (estimate @ reference) / (reference @ reference + 1e-12) * reference
    return float(10 * np.log10((target @ target) / ((estimate - target) @ (estimate - target) + 1e-12)))


def listening_scores(clean16: np.ndarray, y: np.ndarray, sr: int) -> dict:
    from pesq import pesq
    from pystoi import stoi
    out16 = librosa.resample(np.asarray(y, dtype=np.float32), orig_sr=sr, target_sr=PESQ_SR)
    try:
        pesq_wb = float(pesq(PESQ_SR, clean16, out16, "wb"))
    except Exception:   # e.g. no utterance detected in a very noisy mix
        pesq_wb = math.nan
    return {"stoi": float(stoi(clean16, out16, PESQ_SR)), "pesq_wb": pesq_wb}


class EGeMAPS:
    """openSMILE eGeMAPSv02 functionals (88 features); None if opensmile is not installed."""

    def __init__(self):
        try:
            import opensmile
        except ImportError:
            self.smile = None
            return
        self.smile = opensmile.Smile(feature_set=opensmile.FeatureSet.eGeMAPSv02,
                                     feature_level=opensmile.FeatureLevel.Functionals)

    def __call__(self, y: np.ndarray, sr: int) -> np.ndarray | None:
        if self.smile is None:
            return None
        return self.smile.process_signal(np.asarray(y, dtype=np.float32), sr).to_numpy()[0]


def egemaps_distance(features: np.ndarray | None, clean: np.ndarray | None, scale: np.ndarray | None) -> float:
    """Mean |feature - clean| / spread of that feature across the clean takes."""
    if features is None or clean is None or scale is None:
        return math.nan
    keep = scale > 0
    return float(np.nanmean(np.abs(features[keep] - clean[keep]) / scale[keep]))


# --- One take ------------------------------------------------------------------------------

def evaluate_take(item: tuple[str, str], config: dict, scale: np.ndarray | None) -> list[dict]:
    task, path_str = item
    path = Path(path_str)
    y, sr = librosa.load(path, sr=None, mono=True)
    section = config["enhancement_evaluation"]
    seed = config["seed"]
    take = str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)

    segment = steady_segment(y, sr) if task == "vowel" else None
    clean = voice_measures(y, sr, segment) if segment else None
    if task == "vowel" and clean is None:
        return []
    egemaps = EGeMAPS()
    clean_egemaps = egemaps(y[segment[0]:segment[1]], sr) if segment else None
    clean_beats = syllable_beats(y, sr)
    clean16 = librosa.resample(y, orig_sr=sr, target_sr=PESQ_SR)
    judge = mb.ReliabilityJudge(config)
    clean_ref = judge.clean_reference(task, y, sr)
    sources = noise_sources(config, sr)

    rows = []
    for kind in NOISE_KINDS:
        rng = mb.mix_rng(seed, path.name, kind)
        source = sources[kind][int(rng.integers(0, len(sources[kind])))]
        take_noise = mb.media_segment(source, len(y), rng)
        room_clip = mb.media_segment(source, int(ROOM_CLIP_S * sr), rng)
        for level in section["levels_db"]:
            gain = mb.media_gain(y, take_noise, float(level))
            mixed = np.clip(y + gain * take_noise, -1.0, 1.0)
            room = gain * room_clip
            base = {"task": task, "take": take, "noise": kind, "voice_to_noise_db": float(level),
                    "estimated_snr_db": snr_db(mixed, sr, room, segment) if segment else math.nan}
            none_errors = None
            for label, steps in available_methods():
                out = run_method(steps, mixed, room, sr, seed)
                row = {**base, "method": label, "si_sdr_db": si_sdr(y, out), **listening_scores(clean16, out, sr)}
                beats, rate = syllable_beats(out, sr)
                row["beat_count_error"] = abs(beats - clean_beats[0])
                row["beat_rate_error"] = abs(rate - clean_beats[1])
                if task == "vowel":
                    errors = measure_errors(voice_measures(out, sr, segment), clean)
                    row.update({f"{m}_error": errors[m] for m in MEASURES})
                    row["egemaps_distance"] = egemaps_distance(egemaps(out[segment[0]:segment[1]], sr),
                                                               clean_egemaps, scale)
                    if none_errors is None:
                        none_errors = {**errors, "egemaps_distance": row["egemaps_distance"]}
                    for m in (*MEASURES, "egemaps_distance"):
                        value = row[m if m == "egemaps_distance" else f"{m}_error"]
                        row[f"{m}_closer"] = value < none_errors[m] - 1e-9 if label != "none" else math.nan
                        row[f"{m}_worse"] = value > none_errors[m] + 1e-9 if label != "none" else math.nan
                if clean_ref is not None:
                    row["downstream_reliable"] = judge.judge(task, clean_ref, out, sr)["reliable"]
                rows.append(row)
    return rows


# --- Run and summarise -----------------------------------------------------------------------

def evaluation_takes(config: dict) -> list[tuple[str, str]]:
    """Clean vowel references (up to max_takes) and the ddk takes."""
    section = config["enhancement_evaluation"]
    vowel = sorted({Path(p) for pattern in section["reference_takes"]
                    for p in REPO_ROOT.glob(pattern)})[: section.get("max_takes") or None]
    return [("vowel", str(p)) for p in vowel] + [("ddk", str(p)) for p in mb.find_takes(config).get("ddk", [])]


def clean_egemaps_scale(items: list[tuple[str, str]]) -> np.ndarray | None:
    """Spread (std) of each eGeMAPS feature across the clean vowel takes' steady parts."""
    egemaps = EGeMAPS()
    if egemaps.smile is None:
        return None
    vectors = []
    for task, path in items:
        if task != "vowel":
            continue
        y, sr = librosa.load(path, sr=None, mono=True)
        segment = steady_segment(y, sr)
        if segment:
            vectors.append(egemaps(y[segment[0]:segment[1]], sr))
    return np.nanstd(np.array(vectors), axis=0) if len(vectors) > 1 else None


def run_evaluation(config: dict, processes: int = 2) -> pd.DataFrame:
    available = {label for label, _ in available_methods()}
    skipped = [label for label, _ in METHODS if label not in available]
    if skipped:
        print(f"Not installed, skipped: {', '.join(skipped)} (pip install pyrnnoise)")
    items = evaluation_takes(config)
    scale = clean_egemaps_scale(items)
    work = partial(evaluate_take, config=config, scale=scale)
    if processes > 1:
        with multiprocessing.get_context("spawn").Pool(processes) as pool:
            parts = pool.map(work, items, chunksize=1)
    else:
        parts = [work(item) for item in items]
    return pd.DataFrame([row for part in parts for row in part])


def summarise(raw: pd.DataFrame) -> pd.DataFrame:
    """Per task x noise x level x method: median errors and scores, % closer / worse than doing nothing."""
    keys = ["task", "noise", "voice_to_noise_db", "method"]
    columns = [c for c in raw.columns if c not in keys and c != "take"]
    shares = [c for c in columns if c.endswith(("_closer", "_worse")) or c == "downstream_reliable"]
    medians = [c for c in columns if c not in shares]
    data = raw.copy()
    for c in shares:   # True/False with blanks (the "none" rows) -> 1.0/0.0/NaN
        data[c] = data[c].map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0}).astype(float)
    summary = data.groupby(keys, sort=False)[medians].median().join(
        data.groupby(keys, sort=False)[shares].mean() * 100)
    summary.insert(0, "n", data.groupby(keys, sort=False).size())
    return summary.round(3).reset_index()


def summary_markdown(summary: pd.DataFrame) -> str:
    lines = ["# Component 1 - enhancement vs the clean original (independent measures)", ""]
    vowel = summary[summary["task"] == "vowel"]
    measure_cols = [f"{m}_error" for m in MEASURES]
    lines += ["## Vowel: median error vs clean (F0 in %, jitter/shimmer in % points, HNR/CPPS in dB)", "",
              "| Noise | Voice-to-noise | Method | n | " + " | ".join(m.replace("_error", "") for m in measure_cols)
              + " | eGeMAPS dist | closer / worse (all 5 measures avg) | SI-SDR | STOI | PESQ | C2 same |",
              "|" + "---|" * (10 + len(measure_cols))]
    for r in vowel.itertuples(index=False):
        d = r._asdict()
        share = "-"
        if r.method != "none":
            closer = np.mean([d[f"{m}_closer"] for m in MEASURES])
            worse = np.mean([d[f"{m}_worse"] for m in MEASURES])
            share = f"{closer:.0f}% / {worse:.0f}%"
        lines.append(f"| {r.noise} | {r.voice_to_noise_db:+g} dB | {r.method} | {r.n} | "
                     + " | ".join(f"{d[c]:.2f}" for c in measure_cols)
                     + f" | {d.get('egemaps_distance', math.nan):.2f} | {share} | {r.si_sdr_db:.1f} | "
                     f"{r.stoi:.2f} | {r.pesq_wb:.2f} | {d.get('downstream_reliable', math.nan):.0f}% |")
    ddk = summary[summary["task"] == "ddk"]
    if len(ddk):
        lines += ["", "## Pa-ta-ka: syllable beats vs clean", "",
                  "| Noise | Voice-to-noise | Method | n | beat count error | beat rate error (/s) | SI-SDR | STOI | C3 within tolerance |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for r in ddk.itertuples(index=False):
            d = r._asdict()
            lines.append(f"| {r.noise} | {r.voice_to_noise_db:+g} dB | {r.method} | {r.n} | {r.beat_count_error:.1f} | "
                         f"{r.beat_rate_error:.2f} | {r.si_sdr_db:.1f} | {r.stoi:.2f} | "
                         f"{d.get('downstream_reliable', math.nan):.0f}% |")
    return "\n".join(lines) + "\n"


def main() -> None:
    config = load_config()
    raw = run_evaluation(config)
    summary = summarise(raw)
    out_dir = resolve_path(config, "results") / OUT_DIR_NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    raw.to_csv(out_dir / "enhancement_evaluation_raw.csv", index=False)
    summary.to_csv(out_dir / "enhancement_evaluation_summary.csv", index=False)
    text = summary_markdown(summary)
    (out_dir / "enhancement_evaluation_summary.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved to {out_dir}")


if __name__ == "__main__":
    main()
