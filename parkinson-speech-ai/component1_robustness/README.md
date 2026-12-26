# Component 1 — Acoustic Robustness & Quality Gate

The first stage of the screening pipeline. It is a **quality gate, not a PD
classifier**: it decides whether a smartphone recording is good enough for
Components 2/3 to analyse, cleans it up if that is safe, and tells the user to
re-record if it is not.

All commands are run from `parkinson-speech-ai/`. Every seed, threshold and
path comes from `configs/component1.yaml` (fixed by the developer; the end
user only uploads audio).

## 1. Input

One recording (`.wav`, `.m4a` or `.mp3`) and its task: `vowel` (sustained
"aaaa", goes to Component 2) or `ddk` ("pa-ta-ka", goes to Component 3).
Valid length: 1.5–5.0 s (the app records for 5 s).

```
python -m component1_robustness.cli --input recording.m4a --task vowel
```

or over HTTP (same style as Component 2's API):

```
uvicorn component1_robustness.api:app --reload --host 0.0.0.0 --port 8001
# POST /quality/check  (multipart: audio=<file>, task=vowel|ddk)   GET /health
```

## 2. Process

`pipeline.run_gate()` runs these steps, in order:

| Step | Module | What it does |
|---|---|---|
| Load | `common/audio_io.py`, `pipeline.py` | any format → mono WAV at 16 kHz |
| Duration check | `quality_metrics.check_duration` | outside 1.5–5 s → FAIL now, nothing else runs |
| Quality before | `gate_models.gate_inputs` | SNR or HNR, level, clipping, voice activity, MFCC means |
| Features before | `features_check.phonation_features` / `ddk_features` | the receiving component's own features (its code, not a copy): Component 2's 10 for `vowel`, Component 3's 12 for `ddk` |
| Enhance | `pipeline.enhance_take` → `enhancement.enhance` | `highpass` (80 Hz, default since v1.8); vowel takes with a room check clip and estimated SNR < 15 dB also get gentle stationary noise reduction with the room clip as the noise sample (v1.10); other methods: `noisereduce`, `wiener`, `none`; optional skip-when-clean policy |
| Quality / features after | as above | on the enhanced audio |
| Preservation check | `features_check.compare_features` | `vowel`: jitter, shimmer, HNR, mean F0; `ddk`: DDK rate, mean IOI, CV of IOI, pause ratio — each within its relative tolerance? |
| Gate decision | `gate_models` | hard rules (duration, clipping, no voice), then the selected model |
| Voice presence | `voice_check.check_voice_presence` | flat speech band → FAIL `no_voice` (quiet) or `low_snr` (loud), unless a vowel is held for most of the take (v1.9); see below |

**Why comp1-A changed (config v1.5).** Labelled real takes from a laptop mic
through the app showed HNR cannot separate a voice from steady room hum: the
user's real "aaaa"/"pa-ta-ka" scored HNR 7.5–9.5 dB (rejected as noisy) while
silent takes scored 9.6–10.0 dB. comp1-A now judges the **speech-band
contrast**: the 90th minus 10th percentile of per-frame energy in 300–3400 Hz
(voice formants, above hum and fan rumble). A voice starts and stops, so the
band varies; room noise stays flat. On 13 labelled real takes: voice 11–15 dB,
silence 2.3–3.4 dB.

**Voice presence check.** On the raw audio, after the gate model:
- contrast ≥ 6 dB → a voice is present; the gate decision stands.
- contrast < 6 dB (flat) and level < −30 dBFS → FAIL `no_voice` (quiet room, nobody spoke).
- contrast < 6 dB (flat) and level ≥ −30 dBFS → FAIL `low_snr` (loud steady noise drowned the voice).

It replaces a PASS or a quality FAIL (`low_snr`), so a silent take is told
"no voice" rather than "too noisy"; `too_short`, `too_long` and `clipped` are
kept. All thresholds are placeholders in `configs/component1.yaml`
(`comp1a_pass_db`, `voice_check`). Earlier attempts (v1.2–v1.4: Praat voicing
and voice activity after noise reduction) failed on real takes: hum looked up
to 87% "voiced", and noise reduction also removed the real sustained vowel.

**Sustained-voice exception (v1.9, config `voice_check.sustained_voice`).** A vowel
held from the first moment to the last has no quiet part, so it looks flat. On the
81 real AH vowels, **40 (49%) were flat** (contrast 0.97–5.8 dB at −7 to −15 dBFS)
and were wrongly failed as `low_snr`. For the vowel task, a flat take now still
counts as voice when its longest unbroken voiced stretch (Praat pitch track) is
≥ 1.2 s, covers ≥ 50% of the take, **wobbles in pitch like a human voice**
(spread ≥ 0.08 semitones) and **is clear** (HNR ≥ 4 dB; 5 dB until v1.14):

| | longest stretch | coverage | pitch spread | HNR |
|---|---|---|---|---|
| 40 flat real vowels | 1.48–6.88 s | 83–99% | 0.12–6.56 st | 8.7–23.3 dB |
| user's laptop "aaaa" takes | 2.9–4.0 s | 69–84% | 0.34–0.75 st | 7.5–9.1 dB |
| 6 silent app takes | ≤ 0.94 s | ≤ 19% | – | – |
| test suite: steady hum | 3.96 s | 99% | **0.035 st** | 16.8 dB |
| test suite: vowel in 0 dB noise | 4.18 s | 84% | – | **1.7 dB** |

Without the pitch and HNR guards the first version let the test hum and the 0 dB
noisy vowel through (caught by the test suite). Jitter and speech-band energy share
were also measured and did not separate the cases. DDK is not affected (real
pa-ta-ka has gaps, so it is not flat). Without the config section nothing changes,
so the golden set is unaffected. The report's `voice_check` then adds
`longest_voiced_s`, `voiced_coverage`, `pitch_spread_semitones`, `hnr_db` and
`passed_by` (`contrast` or `sustained_voice`). PLACEHOLDERS: the hum and noise cases
are synthetic test signals; recheck with real takes of a fan or mains hum.

**Task check** (`task_check.py`, config `task_check`, since v1.7). The gate
judges *how well* a take was recorded, not *what* was said, so clear gibberish
used to pass. On the raw audio, after the voice check: a vowel take passes only
if its longest unbroken voiced stretch is ≥ 1.0 s AND that stretch is ≥ 50% of
all voicing in the take (one held "aaaa", not many short syllables). Otherwise
a PASS becomes FAIL `wrong_task` ("say one steady 'aaaa'"). Calibrated on the 81
real AH dataset vowels (longest 1.31–7.16 s, share 0.58–1.00: none rejected)
and real app takes (real vowels 1.84–3.47 s pass; a gibberish take, 0.33 s,
fails). Pitch spread is recorded but not used: it did not separate gibberish
from real vowels. Thresholds are PLACEHOLDERS until more labelled wrong-task
takes exist.

**DDK task check (v1.9, config `task_check.ddk`).** In "pa-ta-ka" each p/t/k
briefly stops the voice, so a DDK take never has one long voiced stretch; a
vowel said in the DDK step does. A DDK take FAILS `wrong_task_ddk` ("we heard
one long held sound, not 'pa-ta-ka'") when its longest voiced stretch is
≥ 1.2 s AND covers ≥ 45% of the take AND it has < 3.0 syllable beats per second
(the beat condition keeps a slurred Parkinson's "pa-ta-ka" that voices through
the consonants from being rejected). Calibration on real takes:

| Takes | Longest voiced stretch | Share of take | Rejected in the DDK step |
|---|---|---|---|
| 6 real pa-ta-ka (app) | 0.50–1.53 s | 0.06–0.30 | 0 of 6 |
| 16 real app vowels said in the DDK step | 1.76–5.16 s | 0.52–1.00 | 16 of 16 |
| 81 AH dataset vowels | 1.31–7.16 s | 0.48–1.00 | 76 of 81 (5 choppy voices missed) |

Not detected: normal talking or gibberish in the DDK step (no labelled real
examples; syllable rate alone did not separate them). No Parkinson's pa-ta-ka
recordings were available, so thresholds are PLACEHOLDERS. Without the
`task_check.ddk` section DDK is reported as not checked, as before.

**Enhancement choice: judged against the clean original, not by a component (v1.10).**
The gate sits in front of BOTH Component 2 and Component 3, so enhancement is judged
with independent measures against the clean original take (`compare_enhancement.py`;
Component 2/3 results are reported for information only):
1. clinical voice measures, Praat (`clinical_measures.py`): F0, jitter, shimmer, HNR, CPPS;
2. eGeMAPS (Eyben et al., IEEE TAC 2016; openSMILE, 88 features), scaled by each
   feature's spread across the clean takes;
3. SI-SDR, STOI, PESQ (listening quality, secondary); pa-ta-ka: syllable beats vs clean.

Clean references are 40 AH studio vowels; real noise is mixed in at 30/20/10/5 dB:
the user's room noise (the silent takes), real music, real people talking. The user's
app takes are NOT used as references: the laptop mic adds strong rumble below 80 Hz
(4–20 dB below the whole take; studio vowels 32–41 dB) that inflates shimmer
(19.8% → 15.2% once high-passed) and lowers HNR by ~2 dB.

Results with the user's room noise (share of takes moved closer to clean than doing nothing):

| Voice-to-noise | High-pass 80 Hz: HNR / CPPS / eGeMAPS closer | + gentle noise reduction (0.5, room clip): HNR / CPPS / eGeMAPS closer | eGeMAPS distance: high-pass vs + gentle |
|---|---|---|---|
| 30 dB | 98% / 53% / 73% | 70% / 45% / 55% | 0.09 vs 0.12 |
| 20 dB | 100% / 88% / 88% | 93% / 88% / 85% | 0.15 vs 0.17 |
| 10 dB | 100% / 93% / 90% | 100% / 95% / 93% | 0.29 vs **0.26** |
| 5 dB | 100% / 93% / 95% | 100% / 95% / 95% | 0.42 vs **0.36** |

- The 80 Hz high-pass stays the default: best or near-best at every level.
- Below ~15 dB, a gentle stationary noise reduction using the **room check clip** as
  the noise sample ends nearest the clean original (config
  `enhancement.room_clip_noise_reduction`: vowel takes, room clip sent, estimated SNR
  < 15 dB). Pa-ta-ka stays high-pass only while Component 3's features are unstable.
- Full-strength noise reduction, the old non-stationary default and Wiener move the
  measures further from clean (non-stationary: eGeMAPS further on 75–95% of takes).
- **RNNoise, the generic baseline the proposal names** (`enhancement.rnnoise`, optional
  `pip install pyrnnoise`): with room noise at 30 dB it moved the five clinical measures
  further from clean on 95.5% of comparisons (high-pass: 37.5%), shimmer error 1.18 vs
  0.03 % points, HNR error 2.70 vs 0.02 dB, and Component 2 kept its answer on only 59% of
  takes (high-pass 100%). At 5 dB it lowered the HNR error (1.74 vs 4.07 dB) but ended
  twice as far from clean on eGeMAPS (0.82 vs 0.42). On pa-ta-ka it added or dropped
  2–3 syllable beats even at 30 dB (high-pass: none). Not an artefact of the 8 kHz
  studio vowels: on the user's 44.1 kHz app takes with no noise added, RNNoise alone
  moved HNR by 2.9 dB, CPPS by 2.6 dB and shimmer by ~1 % point (medians, 16 takes).
  This confirms the proposal's premise that generic enhancement built for listeners
  distorts the voice micro-fluctuations PD screening relies on.
- Full results: `results/component1_robustness/enhancement_evaluation/`
  (`pip install opensmile` for eGeMAPS).

```
python -m component1_robustness.compare_enhancement   # ~25 min
```

**Known issue — the "preserved" check vetoes helpful cleanup.** "Which audio goes on"
below compares the enhanced audio with the NOISY raw take using Component 2's
tolerances, so a cleanup that moves the voice back towards clean also counts as
"changed": on 8 studio vowels with room noise at 10 dB it forwarded the noisy raw take
in 5 of 8, although the evaluation shows the cleaned audio is closer to clean. Whether
to change what is forwarded to Components 2 and 3 is a team decision (not changed).

**Clinical voice measures in report.json (`voice_measures`, vowel takes).** Praat F0,
jitter, shimmer, HNR and CPPS of the raw and the forwarded audio, and the SNR next to
the 30 dB that voice research needs for reliable jitter/shimmer (Deliyski et al., J.
Voice 2005; restated in Yousef & Hunter, Bioengineering 2024): `snr_reliable`. Noise
sample: the room check clip when the app sends one (`/quality/check` field
`room_audio`), else the take's unvoiced parts. Reported only: a before/after rule
cannot tell a correction (rumble removed) from damage. The SNR estimate's median is
within 1 dB of the level mixed in, single takes ±9 dB. CPPS uses Praat's "Robust" fit
(~300x faster than the default "Robust slow", ~0.8 dB lower on a real take).

**Echo (reverberation): not checked yet.** Shimmer is affected from ~0.5 s of room
echo (Yousef & Hunter 2024). Timing the fade after the vowel ends was tried and not
shipped: the user's app takes are held until the timer ends, so 6 of 8 have no fade
to measure, and on studio vowels the estimate flattened above 0.5 s (0.2–0.8 s read
for 0.8–1.2 s of computed echo). Proposed instead: one clap during the room check
(needs real clap recordings to calibrate).

**Real media benchmark (step 5, `media_benchmark.py`).** The main benchmark uses
generated noise. This one mixes REAL media (3 music tracks, 2 people reading
aloud; `data/component1_media/`, sources and licences in its README) under REAL
clean takes (the user's app takes in `data/component1_real_takes/` and
`tests/data/real_voice/`, plus the AH vowels) at voice-to-media levels of
+20/+10/+5/0/−5 dB, runs each mix through the full gate, and labels it with the
usual rule (vowel: Component 2 keeps its answer and confidence; DDK: Component
3's features stay within `ddk_feature_tolerances`). Only takes the gate passes
clean are used. First run (2026-12-15, 73 vowel takes, 3 pa-ta-ka takes; config
`media_benchmark`):

| Vowel takes | +20 dB | +10 dB | +5 dB | 0 dB | −5 dB |
|---|---|---|---|---|---|
| Pass (music / speech) | 100% / 100% | 97% / 97% | 82% / 88% | 34% / 48% | 16% / 14% |
| Reliable for Component 2 | 78% / 78% | 41% / 51% | 33% / 30% | 18% / 19% | 11% / 29% |
| False accept | 100% / 100% | 98% / 97% | 80% / 90% | 30% / 39% | 14% / 6% |

What it shows:
- **The gate cannot hear media under a held vowel.** Down to +5 dB it passes
  80–100% of the mixes that change Component 2's answer. Most rejections at
  0/−5 dB are `clipped`, which is partly a mixing artefact (the mix is clipped
  at full scale), not the gate noticing the media.
- **Component 2 is sensitive to media.** Music 20 dB below the voice already
  changes its answer or confidence (> 0.15) on 22% of takes.
- **Component 3's DDK features are unstable even without media**, so the DDK
  "reliable" column cannot be used yet: noise at about −80 dBFS changed
  `ddk_rate` by 12% (tolerance 5%), music 40 dB below the voice doubled it on
  one take, and one clean real take scores 1.7 syllables/s. 3 of the 6 real
  pa-ta-ka takes are longer than 5 s and fail `too_long` clean, so only 3 were
  used. The gate passed pa-ta-ka with media at almost every level.

```
python -m component1_robustness.media_benchmark   # ~7 min; results/component1_robustness/media_benchmark/
```

**Room check (`room_check.py`, `POST /quality/room_check`).** Media inside a take
could not be detected reliably: on the same mixes, no single measure caught more than 7% of
mixes at +20 dB or 19% at +10 dB without rejecting any of the clean takes, because voices differ more than media
changes them (clean HNR 7.5–23.9 dB; vowel steadiness, spectral flatness and the
sound before/after the vowel did no better). So the app should record a short clip of the room with the
user silent BEFORE the take. The endpoint reuses the voice check's limits on that
clip (after skipping the first 0.3 s, where the microphone switching on looked
like sound in 2 of the 6 silent takes):

| Room clip | Result |
|---|---|
| contrast ≥ 6 dB (something starts and stops: TV, music, talking) | FAIL `room_sound` |
| flat, level ≥ −30 dBFS (fan, air conditioner) | FAIL `room_noisy` |
| flat and quiet | PASS `quiet` |

Real 2 s windows: the 6 silent app takes measured 1.7–5.4 dB (all pass); two
people reading aloud ≥ 19.2 dB (all caught); drum & bass ≥ 13.3 dB (all caught);
jazz and orchestral music had 2% and 12% of windows below 6 dB (missed). The
0.6 dB margin under the threshold comes from one laptop mic: PLACEHOLDER. The app's
Live Mic Test screen has a "Check the room" button that calls it (3 s, stops at 2.8 s)
and sends the latest room clip with each take as its noise sample (v1.10); the guided
test does not use it yet.

**Validation on real Parkinson's patients (Italian PVS, v1.11).** The Italian
Parkinson's Voice and Speech dataset (Dimauro & Girardi, IEEE DataPort,
DOI 10.21227/aw6b-tg17; unpacked by `python -m component1_robustness.extract_datasets`)
gives 199 real takes: sustained "a" (VA) and "pa" / "ta" repetition (D1 / D2) from
28 people with PD and 22 elderly controls. The originals are 5–27 s, so every one
fails `too_long` (correct for an app take); each was cut to its first 4.8 s, what the
app's timer keeps, and run through the full gate:

| Takes | v1.10 PASS | v1.11 PASS | v1.14 PASS |
|---|---|---|---|
| "a", PD (55) | 52 | 53 | 54 |
| "a", elderly controls (44) | 43 | 44 | 44 |
| pa / ta, PD (56) | 20 | 56 | 56 |
| pa / ta, elderly controls (44) | 19 | 43 | 43 |

v1.10 rejected 60 real takes as `no_voice` through the old "voice activity ≥ 50 %"
rule: pa/ta takes are full of gaps between syllables (19.8–88.7 % "activity"), while
the user's 6 SILENT takes measured 96–98 % (room noise counts), so the rule never
caught silence. It is removed (v1.11); silence is caught by the voice check, and all
6 silent takes still fail `no_voice`. Still failing: 1 clipped control take (correct)
and 3 PD vowels. One (`low_quality`) was the gate judging high-passed audio, fixed by
`gate_judges_raw` (see "Which audio the gate model judges"). One (`low_snr`) was a very
rough voice (jitter 10.6 %, HNR 4.5 dB) just under the sustained-voice exception's
5 dB HNR guard; v1.14 lowers the guard to 4 dB, so it passes (a vowel in 0 dB noise
measures 1.7 dB, still far below). One (`wrong_task`) is a patient who stopped and restarted the vowel
(49.5 % of the voicing in one stretch, 50 % needed): the gate's request is right.

**Which audio goes on:** if enhancement preserved the biomarkers, the gate
forwards `enhanced.wav`; if not, it forwards `raw.wav` (enhancement altered the
biomarkers, so the original is safer). On FAIL nothing is forwarded.

**Which audio the gate model judges (v1.11, `gate_judges_raw`):** always the raw
take, because the trained models learned from raw recordings (`labels.py`). Until
v1.10 they judged the forwarded (high-passed) audio, whose shifted MFCCs moved the
scores: on 322 clean real takes the decision flipped for 1 (a clean Italian PD
vowel, 25.9 raw → 19.6, wrongly failed `low_quality`), and AH studio vowels lost a
median 15.5 points (down to −35). Without the key (golden-set config) the old
behaviour is kept.

**Gate models** (`gate_models.py`, all share `fit()` / `predict()`):

| Name | Model |
|---|---|
| `comp1-A` | Rule: speech-band contrast ≥ 10 dB (since v1.5; until v1.4 SNR/HNR ≥ 10 dB from the robustness study). |
| `comp1-B-rf` / `-svm` / `-logreg` | Classical ML on quality metrics + MFCC means. |

Training labels are **per clip** (`labels.py`). Since config v1.6 a degraded
clip is "reliable" when Component 2 gives the **same answer with about the same
confidence**: the PD/HC prediction is unchanged AND P(PD) moved by at most
`labels.max_pd_probability_shift` (0.15). The earlier rule also required jitter,
shimmer, HNR and mean F0 to stay within the placeholder `feature_tolerances`;
with it, every noisy clip was labelled unreliable (even at 10 dB, where
Component 2 kept its answer 80% of the time), so the gate learned to reject
recordings Component 2 handles fine. Set `labels.rule: prediction_and_features`
to go back to it. The old validation labelled every clip in a condition the same way.

**Goal: good recordings must pass.** The benchmark tunes each gate's pass
threshold on out-of-fold development scores to the highest value that still
rejects **≤ 10% of good recordings** (`benchmark.target_false_reject_rate`),
then picks the gate that lets the **fewest bad recordings through** at that
rate. The held-out test set never sets the threshold. Whether the targets
(≤ 10% good rejected, ≤ 25% bad let through, both in `configs/component1.yaml`)
were met is reported under `targets` in `selected_gate_model.json`, for
cross-validation and for the test set. The winner and its threshold
(`gate_pass_probability` or `comp1a_pass_db`) are written to the config.

```
python -m component1_robustness.labels      # build results/component1_robustness/gate_labels.csv
python -m component1_robustness.benchmark   # tune thresholds, compare gates, write the winner + threshold to the config
```

The robustness study script (it produced the evidence for the 10 dB threshold):
`python -m component1_robustness.experiment`. Enhancement is evaluated by
`compare_enhancement.py` (above).

### SNR above 80 Hz (v1.12) and "move closer" advice (v1.13)

The take's SNR (voice vs the room check clip, else the take's own pauses) is measured
**after the 80 Hz high-pass**, the same filter the gate applies. On the user's laptop
about 80% of a vowel take's energy was rumble below 80 Hz; measured full-band, a clean
"aaaa" in a quiet room read **−8.6 dB**, above 80 Hz **12–13 dB**. Vowel takes use the
steady part of the vowel; pa-ta-ka takes use their voiced stretches (the vowels).

`capture_advice` (config section of the same name) adds a tip to `report.json` when that
SNR is below **20 dB**: hold the phone a little closer or speak a little louder. It is
**advice only**: PASS/FAIL does not change. The app shows it under the decision, and the
server log prints `snr=... MOVE-CLOSER`. The Live Mic Test screen also shows a live
"Too quiet" hint while recording when the meter stays below −45 dBFS; the meter hears
rumble too, so only the server's SNR is accurate. 20 dB: the user's laptop takes measured
12–17 dB (voice about −38 dBFS above 80 Hz); the research minimum for reliable voice
measures is 30 dB.

## 3. Output

Per recording, in `outputs/component1/<clip_id>/` (`clip_id` = file name +
first 8 hex digits of its SHA-256):

| File | Content |
|---|---|
| `raw.wav` | the standardised input (24-bit PCM, 16 kHz, mono) |
| `enhanced.wav` | after enhancement |
| `waveform.png`, `spectrogram.png` | raw above enhanced, shared scales, SNR/HNR in the titles |
| `report.json` | decision, quality_score (0–100), reason, quality and features before/after, preservation result, `audio_for_next_stage`, `audio_choice`, `next_component`, `user_message`, `input_sha256`, `config_version`; optional `task_check`, `enhancement`, `voice_measures`, `capture_advice` |

No timestamps anywhere: the same input and config always give byte-identical
files. A rejected recording is a normal result (`"decision": "FAIL"` plus a
`user_message`), not an error.

Benchmark outputs in `results/component1_robustness/`: `gate_benchmark.csv`
(mean ± std over 5 participant-grouped folds, plus held-out test), 
`gate_benchmark_vs_snr.png`, `gate_benchmark_timing.csv`,
`selected_gate_model.json` (winner + the reason, step by step).

## 4. Verification

Automated and deterministic only: no manual listening.

```
pytest component1_robustness/tests          # the whole suite (~2 min)
python -m component1_robustness.demo        # 2 recordings + the suite + benchmark winner
```

| Kind | Where |
|---|---|
| Voice presence | `test_voice_check.py`: the rule, plus **real labelled takes** — 6 with nobody speaking → `no_voice`, 3 of the user's real voice → PASS (`tests/data/`); v1.9 sustained-voice exception rule, and 3 real held AH vowels (skipped if the dataset is not downloaded) |
| Task check | `test_task_check.py`: the user's real takes — vowels pass the vowel check, "pa-ta-ka" in the vowel step → `wrong_task`, "pa-ta-ka" passes the DDK check, vowels in the DDK step → `wrong_task_ddk` (with the pipeline message); ≥ 90% of AH vowels caught in the DDK step (skipped if not downloaded) |
| Known-answer synthetic signals | `test_degradation.py` (exact SNR ±0.01 dB, gain ±0.01 dB), `test_quality_metrics.py` (duration limits, 5% clipping, silence/tone voice activity, SNR ±2 dB) |
| Controlled degradation with known labels | `test_labels.py`, `test_gate_models.py` |
| Sanity rules | every gate model: clean → PASS, noise / silence / clipped / too short / too long → FAIL; score never rises with more noise |
| Preservation | `test_features_check.py`, `test_pipeline.py` (tight tolerance → raw audio forwarded) |
| Reproducibility by hash | same input twice → identical `report.json`, WAVs and PNGs; same seed → identical benchmark CSV |
| Golden regression set | `tests/golden/`: 7 seeded clips (clean, 20/5/0 dB noise, clipped, 2.9 s, 15.1 s) and their expected reports; `test_golden_set.py` re-runs them (decisions exact, floats within 1e-4 so the set passes on Windows and Linux) |
| Benchmark correctness | `test_benchmark.py`: metrics equal a 10-row hand calculation exactly; no participant in both train and test |
| RNNoise baseline | `test_rnnoise.py` (skipped without pyrnnoise): real takes at 44.1 / 16 / 8 kHz keep their length, output lines up with the input (< 0.2 ms), deterministic, a real silent room is made quieter while the voice is kept, the evaluation includes it |
| Real PD patients | `test_italian_pvs.py` (skipped without the dataset): 16 real PD pa/ta takes and 10 PD vowels pass; the removed rule would reject a real PD pa take; the config no longer has it |
| Clinical measures, room-clip noise reduction | `test_clinical_measures.py`: real takes; measures and steady part, silent take has none, high-pass removes the laptop rumble that inflates shimmer, SNR estimate follows real room noise mixed at 30 / 10 dB (median of 6 studio vowels within 3 dB), noisy take + room clip → gentle noise reduction and `snr_reliable` false, quiet take → high-pass only, pa-ta-ka never, old config unchanged, API `room_audio`; evaluation helpers |
| Room check | `test_room_check.py`: the 6 real silent takes pass; the user's real voice, real talking and real music → `room_sound`; mic-start skip; too short; flat-but-loud → `room_noisy`; API endpoint and `/health` limits |
| Real media benchmark | `test_media_benchmark.py`: real take + real music mixed at the exact requested level, same media for the same take every run, false accept/reject counts on a 4-row table, one real take end to end |

The golden set uses a frozen config (`tests/golden/config_golden.yaml`) so it
tests the code, not the current tuning. Regenerate it only for an intended
change, then review the JSON diff:
`python component1_robustness/tests/golden/generate.py`.

## Known limitations

- **Synthetic degradations.** Noise is generated white noise,
  reverb is a synthetic exponential-decay impulse response rather than a
  measured room, and "compression" is low-pass + requantisation rather than a
  real codec.
- **No expert-labelled quality corpus.** No public PD dataset ships
  per-recording quality ratings, so "reliable" is defined by what happens to
  Component 2's prediction and biomarkers, not by human listeners.
- **Absolute level is not portable across devices.** Recording level (dBFS) only
  chooses the *message* for a flat take (`no_voice` vs `low_snr`), never pass/fail: corpora recorded at different gain sit
  at different levels even when clean. Needs per-device calibration (Phase 2).
- **Thresholds come from one laptop mic.** The v1.5 contrast and level thresholds
  were set from 13 labelled takes on one device; recheck them on phones (Phase 2).
  Synthetic test clips must be shaped like real takes (quiet lead-in/tail,
  `conftest.as_take`): a perfectly steady tone with no start looks like hum.
- **Benchmark and robustness numbers predate v1.5.** They were measured with the
  SNR/HNR rule; re-run `labels` and `benchmark` (gate_labels.csv lacks the new
  `speech_band_contrast_db` column).
- **`noisereduce` removes sustained vowels.** Without a noise-only sample it
  takes the steady vowel for noise (keeps ~4–7% of its level on a synthetic
  test). The preservation check catches this and forwards the raw audio
  instead, but the default enhancement method should be chosen by the
  benchmark on real data.
- **Short dataset clips.** The AH vowel recordings are 1.7–5.5 s at 8 kHz; some
  are above the 5 s maximum. The benchmark switches the duration rule off
  (`benchmark.apply_duration_rule`) so it compares quality judgement only.
- **Sample rate for Component 2.** Audio is forwarded at 16 kHz. Component 2's
  zero-crossing features depend on sample rate; confirm the rate its model was
  trained on.
- **Placeholders still to calibrate:**
  `feature_tolerances` and `ddk_feature_tolerances` in the config. Relative tolerances also break down for
  features near zero (e.g. jitter of a perfectly periodic signal).
- **Silence-based SNR on digitally silent pauses** reads low (~5 dB): all-zero
  frames are dropped before the noise floor is taken. Real recordings always
  have some background noise, so this mainly affects synthetic clips.
