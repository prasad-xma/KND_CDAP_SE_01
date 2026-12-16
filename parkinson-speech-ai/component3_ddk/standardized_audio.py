"""Component 3 audio preparation, including the verified notebook pipeline."""

import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

import imageio_ffmpeg
import librosa
import numpy as np

from .features import FEATURE_NAMES, MIN_ONSETS, MIN_PAUSE_SEC, SILENCE_TOP_DB

RATE = 44100
MAX_SECONDS = 30
FFT = 2048
HOP = 512
ENHANCED_FEATURES = [*FEATURE_NAMES, "mfcc_1_std", "mfcc_2_std", "mfcc_3_std"]


def _ffmpeg(args):
    try:
        result = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-hide_banner", *args],
            capture_output=True,
            timeout=25,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("FFmpeg timed out while decoding the recording.") from exc
    if result.returncode:
        raise ValueError("FFmpeg could not decode the audio stream.")
    return result


def load_standardized(path: Path):
    """Port of the notebook's content-based FFmpeg PCM16 decoder."""
    result = _ffmpeg([
        "-loglevel", "info", "-i", str(path), "-map", "0:a:0", "-vn",
        "-af", "aresample=resampler=swr:filter_size=32:phase_shift=10",
        "-ac", "1", "-ar", str(RATE), "-t", str(MAX_SECONDS + 1),
        "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1",
    ])
    stderr = result.stderr.decode("utf-8", errors="replace")
    container = re.search(r"Input #0, (.*?), from ", stderr)
    stream = re.search(r"Stream #0[^\r\n]*?Audio:\s*(.*?),\s*(\d+) Hz,\s*([^,\r\n]+)", stderr)
    if not container or not stream:
        raise ValueError("FFmpeg could not identify the audio container and stream.")
    duration = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    layout = stream[3].strip()
    channels = re.search(r"(\d+) channels?", layout)
    if not result.stdout or len(result.stdout) % 2:
        raise ValueError("FFmpeg returned empty or malformed PCM16.")
    samples = np.frombuffer(result.stdout, dtype="<i2").astype(np.float32) / np.float32(32768)
    return samples, RATE, {
        "container": container[1], "codec": stream[1].strip(),
        "source_sample_rate_hz": int(stream[2]),
        "source_channels": {"mono": 1, "stereo": 2}.get(
            layout, int(channels[1]) if channels else None
        ),
        "source_channel_layout": layout,
        "source_duration_s": (
            3600 * int(duration[1]) + 60 * int(duration[2]) + float(duration[3])
            if duration else None
        ),
    }


@contextmanager
def legacy_wav(path: Path):
    """Apply the production suffix rule and clean up converted WAVs."""
    if path.suffix.lower() == ".wav":
        yield path
        return
    with tempfile.TemporaryDirectory(prefix="ddk-legacy-") as directory:
        wav = Path(directory) / "audio.wav"
        # Same FFmpeg output settings as the production ensure_wav helper.
        _ffmpeg(["-y", "-i", str(path), "-ar", str(RATE), "-ac", "1", str(wav)])
        yield wav


def extract_standardized_features(waveform, sample_rate, *, include_mfcc_variability=False):
    """The notebook's verified DDK features with explicit spectral settings."""
    y = np.asarray(waveform, dtype=np.float32)
    sr = int(sample_rate)
    if y.ndim != 1 or sr <= 0 or y.size < FFT or not np.isfinite(y).all():
        raise ValueError("Expected finite mono audio at least one FFT window long.")
    duration = y.size / sr
    if duration > MAX_SECONDS:
        raise ValueError(f"Recording exceeds the {MAX_SECONDS}-second standardized audio limit.")
    onsets = librosa.onset.onset_detect(y=y, sr=sr, units="time", hop_length=HOP, backtrack=False)
    if len(onsets) < MIN_ONSETS:
        raise ValueError(f"Detected {len(onsets)} acoustic onsets. At least {MIN_ONSETS} are required.")
    intervals = np.diff(onsets)
    regions = librosa.effects.split(y, top_db=SILENCE_TOP_DB, frame_length=FFT, hop_length=HOP)
    pauses = [
        (int(right[0]) - int(left[1])) / sr
        for left, right in zip(regions[:-1], regions[1:])
        if (int(right[0]) - int(left[1])) / sr >= MIN_PAUSE_SEC
    ]
    spectral = dict(y=y, sr=sr, n_fft=FFT, hop_length=HOP, window="hann",
                    center=True, pad_mode="constant")
    centroid = librosa.feature.spectral_centroid(**spectral)[0]
    bandwidth = librosa.feature.spectral_bandwidth(**spectral, p=2, norm=True)[0]
    mfcc = librosa.feature.mfcc(
        **spectral, n_mfcc=4, dct_type=2, norm="ortho", lifter=0, mel_norm="slaney",
        win_length=None, n_mels=128, fmin=0.0, fmax=None, htk=False,
    )
    features = {
        "ddk_rate": float(len(onsets) / duration),
        "mean_ioi": float(np.mean(intervals)),
        "std_ioi": float(np.std(intervals)),
        "cv_ioi": float(np.std(intervals) / np.mean(intervals)),
        "num_pauses": float(len(pauses)),
        "pause_ratio": float(sum(pauses) / duration),
        "mean_spectral_centroid": float(np.mean(centroid)),
        "std_spectral_centroid": float(np.std(centroid)),
        "mean_spectral_bandwidth": float(np.mean(bandwidth)),
        **{f"mean_mfcc{i}": float(np.mean(mfcc[i])) for i in (1, 2, 3)},
    }
    if include_mfcc_variability:
        features.update({f"mfcc_{i}_std": float(np.std(mfcc[i], ddof=0)) for i in (1, 2, 3)})
    if not np.isfinite(list(features.values())).all():
        raise ValueError("The extracted feature values are not finite.")
    return features
