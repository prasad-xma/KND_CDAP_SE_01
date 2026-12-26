# Component 2 — Phonation-Based Parkinson's Detection

Three baselines. The first two share our own feature extractor and CV/training
code; the third (Sakar et al.) is precomputed-features-only but reuses the same
CV/training code.

| Task | Data | Recordings | Participants | CV accuracy (RF) |
|---|---|---|---|---|
| ReadText (stand-in) | MDVR-KCL `ReadText` | 37 | 37 (16 PD / 21 HC) | ~78% |
| Sustained vowel /a/ (own extraction) | `data/vowel_task/` ("AH") | 80 | 80 (40 PD / 40 HC) | ~68% |
| Sustained vowel /a/ (Sakar et al. 2018) | `data/vowel_task/sakar_pd_dataset/` | 756 | 252 (188 PD / 64 HC) | ~80.5% RF / ~82% SVM |
| Sustained vowel /a/, **combined raw audio** (AH + Italian PVS) | `train_vowel_combined.py` | 179 | 126 (95 PD / 84 HC) | ~81.0%, balanced precision/recall |

The Sakar dataset is by far the strongest baseline here — much larger, and it's
a widely-used published benchmark — but read the class-imbalance caveat below
before quoting its accuracy number on its own.

- `features.py` — the ONE feature-extraction function (`extract_phonation_features`),
  used identically for training and prediction, for both tasks. Do not duplicate this
  logic elsewhere — the original Colab notebook computed jitter/shimmer/HNR differently
  at prediction time than at training time, which silently broke real-world predictions.
- `dataset.py` / `vowel_dataset.py` — dataset-specific loaders (extraction + label
  matching); both call `extract_phonation_features` and produce the same column schema.
- `../common/model_evaluation.py` — shared participant-grouped 5-fold CV (RF / SVM /
  Logistic Regression), final-model fit, plots, and `metrics.json`, used by every
  `train*.py` script in this component AND by Component 3's `train.py`.
- `train.py` — ReadText baseline. Saves `models/component2_phonation_readtext_rf.joblib`
  and `results/component2_phonation/readtext_*`.
- `train_vowel.py` — sustained-vowel /a/ baseline (own extraction). Saves
  `models/component2_phonation_vowel_rf.joblib` and `results/component2_phonation/vowel_*`.
- `sakar_dataset.py` / `train_sakar.py` (+ `train_sakar_tuned.py`) — Sakar et al. baseline
  (precomputed features, no raw audio). Saves `models/component2_phonation_sakar_rf.joblib`
  and `results/component2_phonation/sakar_*`.
- `italian_pvs_dataset.py` — loader for the Italian Parkinson's Voice and Speech dataset's
  vowel-/a/ task (raw audio, `data/italian_pvs/`), reusing `extract_phonation_features`.
- `train_vowel_combined.py` — merges the AH dataset + Italian PVS vowel recordings into
  one feature table (valid because both are raw audio through the same extractor, and the
  vowel task carries no language content) and runs the shared baseline on it. Saves
  `models/component2_phonation_vowel_combined_rf.joblib` and
  `results/component2_phonation/vowel_combined_*`.
- `predict.py` — loads a saved model and predicts on one new `.wav` file (only works
  for the `readtext`/`vowel` models — the Sakar model can't be used on raw audio since
  it was trained on a different, precomputed feature set it can't reproduce from a wav).

Run from the `parkinson-speech-ai/` directory (with `.venv` set up per
`requirements.txt`):

```
python -m component2_phonation.train
python -m component2_phonation.train_vowel
python -m component2_phonation.train_sakar
python -m component2_phonation.predict path/to/recording.wav readtext
python -m component2_phonation.predict path/to/recording.wav vowel
```

## Preprocessing (phone-only model, used by the app)

`preprocessing.py` - `preprocess_vowel()` is applied to every recording at BOTH
training (`python -m component2_phonation.train_phone_only --preprocess`) and
prediction (`api.py`, vowel mode):

1. decode to mono WAV, 2. resample to 16 kHz, 3. remove DC offset,
4. crop the held vowel (Praat voicing segments, gaps <= 250 ms joined so short
PD voice breaks stay in, longest region kept - drops leading/trailing silence),
5. **fixed 2.0 s analysis window**: the vowel must be held >= 2 s (else
`VowelTooShortError`, a 422 with a user-facing message in the API) and only
its centred 2 s is analysed, 6. peak-normalise to 0.9.

**Recording length.** The app records every "aaa" take for exactly 5 s
(countdown, auto-stop, no early stop), leaving room around the 2 s window for a
slow start and a tailing-off end.

### Why a fixed window (v2)

Without it, cropped vowels ran 1.1-7.1 s and healthy ones were longer than PD
ones (median 3.9 s vs 2.7 s), while std_f0 / max_f0 / std_rms grow with clip
length - so length itself could separate the classes. The window removes that.
17 of 110 recordings held "aaa" < 2 s and are excluded, leaving 93 (33 PD / 60 HC).
Same 93 recordings, same participant-grouped 5-fold CV:

| Setup | Accuracy | Balanced acc. | HC recall | PD recall |
|---|---|---|---|---|
| Raw recordings | 72.0% | 68.8% | 80.0% | 57.6% |
| v1: crop only | 74.2% | 72.5% | 78.3% | 66.7% |
| **v2: crop + 2 s window (current model)** | **77.4%** | **76.4%** | **80.0%** | **72.7%** |

Caveat: v2's hyperparameters were searched on these 93 recordings, the other two
rows reuse hyperparameters chosen on all 110, which favours v2 slightly. And 93
recordings from mostly non-Sri-Lankan sources is still small - treat ~76% as
indicative until checked on the Sinhala collection.

### Why preprocessing at all (v1)

The earlier model was trained on whole raw recordings but the API scored a
cropped vowel clip. Same participant-grouped 5-fold CV, 110 recordings
(40 PD / 70 HC):

| Setup | Accuracy | Balanced acc. | HC recall | PD recall |
|---|---|---|---|---|
| Train raw, test raw (old reported number) | 70.0% | 68.4% | 74.3% | 62.5% |
| Train raw, test preprocessed (approximates the old app, see note) | 61.8% | 54.5% | 81.4% | **27.5%** |
| Train v1-preprocessed, test v1-preprocessed | 70.9% | 68.6% | 77.1% | 60.0% |

Preprocessing does not raise the headline number - its value is that the
number now describes what the app really does. Note on the middle row: the old
API cropped the longest *unbroken* voiced run at the original sample rate with
no normalisation, while this row tests on `preprocess_vowel` output, so it is
an approximation of the old app's behaviour, not an exact replay - but it shows
the raw-trained model breaks down (PD recall ~28%) once silence is removed. Also note healthy recordings are longer than PD ones (median
7.5 s Italian HC vs 4.0 s PD), so on raw audio the silence proportion could act
as a non-PD shortcut; cropping removes it.

Current model: `models/component2_phonation_phone_only_preprocessed.joblib` (v2)
(metrics: `results/component2_phonation/phone_only_preprocessed_metrics.json`).
Kept for comparison: `component2_phonation_phone_only.joblib` (raw) and
`component2_phonation_phone_only_preprocessed_v1.joblib`
(`phone_only_preprocessed_v1_metrics.json`).

### Decision rule: balanced probability (2026-12-23)

The SVC's Platt probabilities follow the training mix (35% PD), so P(PD) for
PD voices was often below 0.5 while `predict()` said PD. With P(PD) >= 0.5 as
the rule, PD recall fell to 50%, and the app's fusion (which averages
probabilities) would under-call PD. `predict.balance_probability` now moves
P(PD) from the training prior (`training_pd_prior` in the model bundle) to a
50/50 prior, and the label is P(PD) >= 0.5. The prior comes from the training
fold only, nothing is tuned on test data. Grouped 5-fold CV, 10 splits:

| Rule | Accuracy | Balanced | PD recall | HC recall |
|---|---|---|---|---|
| `predict()` (old) | 78.2% | 76.9% | 72.4% | 81.3% |
| raw P(PD) >= 0.5 | 75.2% | 69.6% | 50.3% | - |
| **balanced P(PD) >= 0.5 (current)** | **77.2%** | **77.0%** | **76.4%** | **77.7%** |

Split seed 42: accuracy 77.4%, balanced 77.7%, PD recall 78.8% (26/33), HC
recall 76.7% (46/60). ROC AUC 0.82 (mean of 10 splits).

### Italian PD phone recordings (tested 2026-12-12, not used)

`match_phone_pd_italian.py` matches each phone re-recording to its original
Italian PVS file by vowel length, giving 18 usable files from 16 speakers
(`phone_recorded_pd_italian_mapping.csv`, anonymised IDs). Adding them dropped
CV accuracy from 77.4% to 69.4% (balanced 76.4% → 69.0%), and the model got
only 50% of them right. A classifier separates Italian PD from AH PD
recordings 72% of the time, so they differ by recording conditions (they are
much quieter), not only by disease. `INCLUDE_PD_ITALIAN` stays False; the
model with them is kept as `..._v3_with_italian_pd.joblib`.

### Training-data augmentation (tested 2026-12-12, not used)

`augment_experiment.py` adds changed copies of the training speakers'
recordings (other 2 s windows of the same vowel, white noise at 30/20 dB SNR,
4 kHz band-limit) to the training folds only; test folds are real recordings.
Mean over 10 grouped CV splits, v2 model settings:

| Training data | Accuracy | Balanced | PD recall |
|---|---|---|---|
| Real only (93) | 78.2% | 76.9% | 72.4% |
| + other windows | 75.8% | 74.4% | 69.7% |
| + noise | 73.3% | 69.4% | 56.1% |
| + band-limit | 77.7% | 76.2% | 70.9% |
| + all (≈413 rows) | 73.7% | 70.7% | 60.3% |

No augmentation beat real-only data; noise cut PD recall most. At 20 dB SNR the
healthy copies move into the PD range (median HNR 17.7 → 15.4 dB, PD real
14.6; ZCR 0.097 → 0.111, PD real 0.109; shimmer 0.095 → 0.102), so they
teach the model that PD-like values can be healthy. Jitter barely changed.
The extra windows went mostly to healthy speakers (52 of 72), who hold the
vowel longer, which skews the training data further towards HC. Band-limiting
changed almost nothing, which suggests the features hold up on narrow-band
phone audio. More speakers, not more copies, is what this model needs.
Full results: `results/component2_phonation/augmentation_experiment*.json`.

## Notes / caveats

- **ReadText is a stand-in, not the real task.** MDVR-KCL has no sustained-vowel
  recording; `ReadText` was used to match the project's original preliminary-experiment
  writeup. The vowel-task baseline above (`vowel_task/`) is the actual "aaaaaa"-style
  design Component 2 is meant to test.
- **Vowel-task PD/HC groups are not age-matched** (PD mean age 67.0 vs HC mean age 47.6).
  Any accuracy from this baseline may partly reflect age-related voice change rather
  than PD-specific pathology — call this out if reporting this number. Feature
  importances (jitter, std_f0, std_rms) are at least consistent with known PD phonation
  biomarkers rather than an obviously age/ZCR-driven shortcut, but this is not proof
  against the confound.
- Vowel-task audio is 8kHz mono (phone-call quality), lower than typical lab recordings
  — expect this to cap HNR/formant-based feature reliability somewhat.
- Lower vowel-task accuracy (~68%) vs ReadText (~78%) is plausible given: fewer frames
  of signal per recording, single vowel vs. continuous speech, lower sample rate, and
  the smaller/noisier telephone-quality source — not necessarily evidence that sustained
  vowels are a worse biomarker in general.
- **Sakar et al. dataset is class-imbalanced (564 PD rows vs 192 HC rows, ~3:1).** A
  trivial "always predict PD" model already scores ~74.6% accuracy, so the ~80.5%
  headline RF number is a smaller real improvement than it looks. HC recall in
  particular is weak (~51%) even with `class_weight="balanced"` — report macro-F1 or
  per-class precision/recall alongside accuracy, not accuracy alone, if this baseline
  is used in the writeup. `results/component2_phonation/sakar_metrics.json` has the
  full breakdown.
- **Combined AH + Italian PVS is the most methodologically honest vowel-task baseline so
  far, and now the best**: 126 participants, near-balanced classes (95 PD / 84 HC, vs.
  Sakar's 3:1 imbalance), and the Italian half is properly age-matched (HC mean 49.9 vs
  PD mean 50.0 — contrast with the AH dataset's own 47.6 vs 67.0 mismatch). **81.0%
  accuracy**, beating Sakar's 80.5% while keeping balanced HC/PD recall (82.1%/80.0%
  vs. Sakar's lopsided 51%/91%), and reflecting real generalization across two
  countries/devices/recording protocols — a harder, more meaningful test than a
  single-site number.
- **Real bug caught and fixed**: `italian_pvs_dataset.py` initially derived each
  recording's participant folder as `path.split(os.sep)[1]`, which is correct for the
  Elderly HC group's flat layout but wrong for the PD group, whose folder structure has
  an extra numbered subfolder (`1-5`, `6-10`, `11-16`, `17-28`) between the group and the
  person — so several different real people were silently merged into one fake
  "participant" for CV grouping (26 fake groups instead of the true ~50 people; combined
  dataset reported 106 participants instead of 126). Fixed by taking the person folder as
  `path.split(os.sep)[-2]` (always the folder directly containing the file, regardless of
  nesting depth) instead of a fixed index. Accuracy actually went up after the fix
  (77.1% → 81.0%) because CV folds are no longer artificially coarse-grained.
- Sakar et al. is precomputed-features-only (no raw audio), so it cannot be merged with
  the `vowel_task`/`ReadText` feature tables (different, incompatible feature sets) — it
  stands as an independent, much larger literature-benchmark baseline rather than more
  training data for the same model.
- **Tried to push Sakar accuracy higher via `train_sakar_tuned.py`** (SelectKBest feature
  selection + RandomizedSearchCV over RF / SVM / HistGradientBoosting, class-imbalance
  aware). Result: best CV accuracy 80.4%, balanced accuracy 71.8%, HC recall 54.2% —
  essentially the same as the untuned RF baseline. This is a genuine ceiling with proper
  participant-grouped CV, not a tuning gap: the original Sakar et al. paper itself reports
  similar mid-80s% at best with careful feature selection. Treat ~80-85% as the honest
  range for this dataset/task; a claimed 90%+ on it should be treated with suspicion
  (almost always means CV wasn't grouped by participant, so the same person's 3 recordings
  leaked across train/test).

## Verification

```
pytest component2_phonation/tests
```

All synthetic audio (a harmonic tone standing in for a clean sustained vowel, plus
digital silence) - no real dataset or recording is touched.

| Kind | Where |
|---|---|
| Known-answer synthetic signals | `test_features.py` (mean F0 within 5Hz of the known tone, jitter/shimmer near zero and HNR high for a perfectly periodic tone) |
| Segmentation correctness | `test_vowel_segmentation.py`: silence has no segments, a continuous tone is one segment spanning the clip, two separated bursts are two segments sorted longest-first, cropping matches the requested window |
| Model inference sanity | `test_predict.py`: a valid prediction + features dict for a vowel tone, `ValueError` on silence, `model_path_for()` resolves to the file the API actually loads |
| API contract | `test_api.py` (FastAPI `TestClient`): `/health`, both modes of `/phonation/screen` (vowel-segment vs. whole-recording, each picking the matching model), unsupported extension -> 400, silent recording -> 422, `.m4a` upload, temp file cleanup, `/phonation/screen_vowel_multi` averaging matches a hand recomputation, `/phonation/screen_dual` fusion matches a hand recomputation |
