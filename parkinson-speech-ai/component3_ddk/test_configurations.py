"""Regressions for the single-active-model endpoint using synthetic audio."""

import io
import unittest
import wave
from dataclasses import replace
from unittest.mock import patch

import numpy as np
from fastapi import HTTPException, UploadFile

from . import api
from .predict import CONFIGURATIONS, PRODUCTION, load_artifact


def synthetic_wav():
    rate = 44100
    samples = np.zeros(rate * 3, dtype="<i2")
    size = rate // 8
    burst = 10000 * np.hanning(size) * np.sin(2 * np.pi * 440 * np.arange(size) / rate)
    for start in range(rate // 4, rate * 5 // 2, rate // 4):
        samples[start:start + size] = burst.astype("<i2")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(samples.tobytes())
    return output.getvalue()


class ConfigurationTests(unittest.TestCase):
    def test_existing_endpoint_uses_only_selected_configuration(self):
        config = CONFIGURATIONS["D"]
        audio = synthetic_wav()
        staged_paths = []

        def score(path, configuration):
            self.assertIs(configuration, config)
            self.assertEqual(path.read_bytes(), audio)
            staged_paths.append(path)
            pd_score = 0.25 if path.stem == "pa" else 0.75
            return {"predicted_class": "PD" if pd_score >= 0.5 else "HC", "pd_probability": pd_score}

        with patch.object(api, "CONFIG", config), patch.object(api, "predict_configured", side_effect=score):
            result = api.screen_dual(
                UploadFile(io.BytesIO(audio), filename="recording-pa.wav"),
                UploadFile(io.BytesIO(audio), filename="recording-ta.wav"),
            )
        self.assertEqual(len(staged_paths), 2)
        self.assertTrue(all(not path.parent.exists() for path in staged_paths))
        self.assertEqual(result["pa_result"]["filename"], "recording-pa.wav")
        self.assertEqual(result["pa_result"]["task"], "D1/pa")
        self.assertEqual(result["ta_result"]["task"], "D2/ta")
        self.assertEqual(result["mean_pd_probability"], 0.5)
        self.assertEqual(result["combined_prediction"], "PD")

    def test_decode_error_cleans_request_directory(self):
        staged_paths = []

        def fail(path, config):
            staged_paths.append(path)
            raise ValueError("Cannot decode audio.")

        with patch.object(api, "predict_configured", side_effect=fail):
            with self.assertRaises(HTTPException) as error:
                api.screen_dual(
                    UploadFile(io.BytesIO(b"broken"), filename="pa.wav"),
                    UploadFile(io.BytesIO(b"unused"), filename="ta.wav"),
                )
        self.assertEqual(error.exception.status_code, 422)
        self.assertIn("Cannot decode", error.exception.detail)
        self.assertEqual(len(staged_paths), 1)
        self.assertFalse(staged_paths[0].parent.exists())

    def test_rejects_wrong_artifact_before_deserialization(self):
        wrong = replace(PRODUCTION, sha256="0" * 64)
        with patch("component3_ddk.predict.joblib.load") as deserialize:
            with self.assertRaisesRegex(ValueError, "Unexpected model SHA-256"):
                load_artifact(wrong)
        deserialize.assert_not_called()
