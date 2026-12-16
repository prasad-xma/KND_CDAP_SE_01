"""Check a running local comparison API against saved notebook outputs."""

import argparse
import csv
import json
import math
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener
from uuid import uuid4

from .predict import CONFIGURATIONS, load_artifact, prepare_recording

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "results/component3_ddk/audio_standardization/20261215T154845Z_9db13139"
PERSONAL = ROOT / "data/personal_ddk"
PAIRS = {
    "Original": ("DDK001-pa.wav", "DDK001-ta.wav"),
    "Physical phone": ("DDK_my_PA.m4a", "DDK_my_TA.m4a"),
}
MODEL_MAP = {
    "A": ("Production 12-feature RF", "Legacy"),
    "B": ("Production 12-feature RF", "Standardized"),
    "C": ("Enhanced 15-feature RF", "Standardized"),
    "D": ("Tuned 12-feature RBF SVM", "Standardized"),
}


def post_pair(port, files):
    boundary = uuid4().hex
    parts = []
    for task, (name, data) in zip(("pa", "ta"), files, strict=True):
        parts.extend([
            (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{task}_audio\"; "
             f"filename=\"{name}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode(),
            data, b"\r\n",
        ])
    parts.append(f"--{boundary}--\r\n".encode())
    request = Request(
        f"http://127.0.0.1:{port}/ddk/screen_dual",
        data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    # Ignore host proxy settings so test recordings can only reach loopback.
    with build_opener(ProxyHandler({})).open(request, timeout=90) as response:
        return json.load(response)


def _csv_index(filename, columns):
    with (REFERENCE / filename).open(newline="", encoding="utf8") as stream:
        return {tuple(row[key] for key in columns): row for row in csv.DictReader(stream)}


def verify(port, config_id):
    manifest = json.loads((REFERENCE / "audio_standardization_manifest.json").read_text(encoding="utf8"))
    configuration = CONFIGURATIONS[config_id]
    artifact = configuration.artifact
    load_artifact(artifact)
    model, preprocessing = MODEL_MAP[config_id]
    expected_model = manifest["model_artifacts"][model]
    assert artifact.path.relative_to(ROOT) == Path(expected_model["path"])
    assert artifact.sha256 == expected_model["sha256"]
    with build_opener(ProxyHandler({})).open(f"http://127.0.0.1:{port}/health", timeout=5) as response:
        health = json.load(response)
    assert health["configuration"] == config_id
    assert health["model_found"] and health["model_sha256"] == expected_model["sha256"]
    assert health["model"] == artifact.path.name and health["algorithm"] == artifact.algorithm
    assert health["class_mapping"] == {"0": "HC", "1": "PD"}
    assert health["feature_names"] == list(artifact.features)
    assert health["preprocessing"] == preprocessing.lower()
    assert health["analysis_sample_rate_hz"] == (44100 if config_id != "A" else None)
    feature_ref = _csv_index("personal_features_before_after.csv", ("filename", "preprocessing"))
    score_ref = _csv_index("personal_scores_long.csv", ("filename", "model", "preprocessing"))
    pair_ref = _csv_index("personal_PA_TA_pair_scores_long.csv", ("recording_pair", "model", "preprocessing"))
    tolerance = manifest["tolerances"]
    max_feature_delta = max_score_delta = 0.0
    feature_count = score_count = 0
    for pair, filenames in PAIRS.items():
        files = [(name, (PERSONAL / name).read_bytes()) for name in filenames]
        response = post_pair(port, files)
        assert set(response) == {
            "pa_result", "ta_result", "mean_pd_probability", "combined_prediction", "interpretation_note",
        }
        assert isinstance(response["interpretation_note"], str)
        for name, task, label in zip(filenames, ("pa", "ta"), ("D1/pa", "D2/ta"), strict=True):
            # The HTTP contract has no diagnostics. Test the same preparation
            # function separately with the exact bytes just posted to the server.
            local_features, rate = prepare_recording(PERSONAL / name, configuration)
            expected_features = feature_ref[name, preprocessing]
            assert rate == int(expected_features["analysis_sample_rate_hz"])
            assert tuple(local_features) == artifact.features
            assert local_features["num_pauses"] == float(expected_features["num_pauses"])
            for feature, value in local_features.items():
                expected = float(expected_features[feature])
                assert math.isclose(value, expected, abs_tol=tolerance["feature_atol"],
                                    rel_tol=tolerance["feature_rtol"]), (name, feature, value, expected)
                max_feature_delta = max(max_feature_delta, abs(value - expected))
                feature_count += 1
            result = response[f"{task}_result"]
            expected_score = score_ref[name, model, preprocessing]
            assert set(result) == {"filename", "task", "predicted_class", "pd_probability"}
            assert result["filename"] == name and result["task"] == label
            assert result["predicted_class"] == expected_score["predicted_class"]
            actual = result["pd_probability"]
            expected = float(expected_score["pd_score"])
            assert math.isclose(actual, expected, abs_tol=tolerance["score_atol"],
                                rel_tol=tolerance["score_rtol"]), (name, actual, expected)
            max_score_delta = max(max_score_delta, abs(actual - expected))
            score_count += 1
        expected_pair = pair_ref[pair, model, preprocessing]
        assert response["combined_prediction"] == expected_pair["combined_class"]
        mean = response["mean_pd_probability"]
        assert mean == (response["pa_result"]["pd_probability"] + response["ta_result"]["pd_probability"]) / 2
        expected = float(expected_pair["combined_pd_score"])
        assert math.isclose(mean, expected, abs_tol=tolerance["score_atol"], rel_tol=tolerance["score_rtol"])
        max_score_delta = max(max_score_delta, abs(mean - expected))
        score_count += 1
        print(f"{config_id} {pair}: PA, TA and mean scores/classes match the notebook.")
    print(f"{config_id}: {feature_count} features, max absolute difference {max_feature_delta:.3g}.")
    print(f"{config_id}: {score_count} scores, max absolute difference {max_score_delta:.3g}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8002)
    parser.add_argument("--configuration", choices=CONFIGURATIONS, required=True)
    args = parser.parse_args()
    verify(args.port, args.configuration)
