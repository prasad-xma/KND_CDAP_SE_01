"""FastAPI inference API for Component 3 DDK recordings.

Run from parkinson-speech-ai:
    python -m uvicorn component3_ddk.api:app --host 127.0.0.1 --port 8002

Set DDK_MODEL_CONFIG to A, B, C, or D before starting. The default is A.

(8000 = Component 2 phonation, 8001 = Component 1 quality gate.)
"""

import logging
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile

from .predict import CONFIGURATIONS, load_artifact, predict_configured
from .standardized_audio import RATE

ALLOWED_EXTENSIONS = {".wav", ".m4a", ".mp3"}
CONFIG_ID = os.environ.get("DDK_MODEL_CONFIG", "A").strip().upper()
if CONFIG_ID not in CONFIGURATIONS:
    raise ValueError("DDK_MODEL_CONFIG must be A, B, C, or D.")
CONFIG = CONFIGURATIONS[CONFIG_ID]
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app):
    load_artifact(CONFIG.artifact)
    logger.info(
        "DDK configuration %s: %s, %s preprocessing",
        CONFIG_ID, CONFIG.artifact.path.name, CONFIG.preprocessing,
    )
    yield


app = FastAPI(title="Component 3 - DDK Speech-Motor API", lifespan=lifespan)


def _extension(upload: UploadFile) -> str:
    extension = Path(upload.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type {extension!r}. Use WAV, M4A, or MP3.",
        )
    return extension


def _score_upload(upload: UploadFile, directory: Path, task: str) -> dict:
    extension = _extension(upload)
    temporary_path = directory / f"{task}{extension}"
    try:
        with temporary_path.open("wb") as target:
            shutil.copyfileobj(upload.file, target)
    except OSError as exc:
        logger.exception("Could not stage the DDK upload")
        raise HTTPException(status_code=500, detail="Could not prepare the uploaded recording.") from exc
    try:
        result = predict_configured(temporary_path, CONFIG)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{task.upper()}: {exc}") from exc
    except (OSError, RuntimeError) as exc:
        logger.warning("Could not decode %s DDK recording", task, exc_info=True)
        raise HTTPException(status_code=422, detail=f"{task.upper()}: could not read the recording.") from exc
    return {
        "filename": upload.filename or temporary_path.name,
        "task": "D1/pa" if task == "pa" else "D2/ta",
        **result,
    }


@app.get("/health")
def health():
    artifact = CONFIG.artifact
    return {
        "status": "ok",
        "component": "ddk",
        "model": artifact.path.name,
        "model_found": artifact.path.is_file(),
        "configuration": CONFIG_ID,
        "algorithm": artifact.algorithm,
        "model_sha256": artifact.sha256,
        "feature_names": list(artifact.features),
        "class_mapping": {"0": "HC", "1": "PD"},
        "preprocessing": CONFIG.preprocessing,
        "analysis_sample_rate_hz": RATE if CONFIG.preprocessing == "standardized" else None,
    }


@app.post("/ddk/screen_dual")
def screen_dual(
    pa_audio: UploadFile = File(...),
    ta_audio: UploadFile = File(...),
):
    with tempfile.TemporaryDirectory(prefix="ddk-screen-") as work:
        pa_result = _score_upload(pa_audio, Path(work), "pa")
        ta_result = _score_upload(ta_audio, Path(work), "ta")
    mean_probability = (
        pa_result["pd_probability"] + ta_result["pd_probability"]
    ) / 2
    return {
        "pa_result": pa_result,
        "ta_result": ta_result,
        "mean_pd_probability": mean_probability,
        "combined_prediction": "PD" if mean_probability >= 0.5 else "HC",
        "interpretation_note": (
            "Experimental model output; not a medical diagnosis. "
            "The mean is descriptive and is not a validated participant-level score."
        ),
    }
