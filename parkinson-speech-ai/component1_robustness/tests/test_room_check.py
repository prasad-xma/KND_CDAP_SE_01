"""Room check (room_check.py, POST /quality/room_check) on REAL recordings only:
the user's 6 silent app takes, the user's real voice, and real talking / music clips
(data/component1_media, skipped if missing).
"""

import copy
from pathlib import Path

import librosa
import pytest
from fastapi.testclient import TestClient

from component1_robustness import api
from component1_robustness.config import REPO_ROOT, load_config
from component1_robustness.room_check import ROOM_MESSAGES, check_room

DATA = Path(__file__).parent / "data"
SILENT = sorted((DATA / "real_no_speech").glob("*.wav"))
VOICE = sorted((DATA / "real_voice").glob("vowel_*.wav"))
MEDIA = REPO_ROOT / "data" / "component1_media"
needs_media = pytest.mark.skipif(not MEDIA.is_dir(), reason="data/component1_media not present")


def _room(path: Path, seconds: float | None = None, offset: float = 0.0):
    y, sr = librosa.load(path, sr=None, mono=True, offset=offset, duration=seconds)
    return check_room(y, sr, load_config())


@pytest.mark.parametrize("path", SILENT, ids=lambda p: p.stem)
def test_real_silent_room_passes(path):
    result = _room(path)
    assert (result["decision"], result["reason"]) == ("PASS", "quiet"), result
    assert result["user_message"] == ROOM_MESSAGES["quiet"]


def test_microphone_start_is_skipped():
    """vowel_take_4 jumps when the mic switches on; without the skip it looks like sound."""
    path = DATA / "real_no_speech" / "vowel_take_4.wav"
    y, sr = librosa.load(path, sr=None, mono=True)
    config = copy.deepcopy(load_config())
    config["room_check"] = {"skip_start_s": 0.0}
    assert check_room(y[: 2 * sr], sr, config)["reason"] == "room_sound"
    assert check_room(y[: int(2.3 * sr)], sr, load_config())["reason"] == "quiet"


@pytest.mark.parametrize("path", VOICE, ids=lambda p: p.stem)
def test_someone_speaking_is_room_sound(path):
    assert _room(path)["reason"] == "room_sound"


@needs_media
@pytest.mark.parametrize("name", ["speech/5703-47212-0000.ogg", "speech/3436-172162-0000.ogg",
                                  "music/admiralbob77_-_Choice_-_Drum-bass.ogg"])
def test_real_talking_and_music_are_room_sound(name):
    result = _room(MEDIA / name, seconds=3.0, offset=1.0)
    assert (result["decision"], result["reason"]) == ("FAIL", "room_sound"), result


def test_too_short_room_clip():
    result = _room(SILENT[0], seconds=1.5)   # 1.2 s left after the 0.3 s skip
    assert (result["decision"], result["reason"]) == ("FAIL", "too_short")
    assert result["speech_band_contrast_db"] is None


def test_flat_but_loud_room_is_room_noisy():
    """The real silent takes are flat at about -37 dBFS: with a -45 dBFS limit they count as noisy."""
    y, sr = librosa.load(SILENT[0], sr=None, mono=True)
    config = copy.deepcopy(load_config())
    config["voice_check"]["no_voice_max_level_dbfs"] = -45.0
    assert check_room(y, sr, config)["reason"] == "room_noisy"


@pytest.fixture
def client():
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def _post(client, path: Path):
    return client.post("/quality/room_check", files={"audio": (path.name, path.read_bytes(), "audio/wav")})


def test_api_room_check(client):
    quiet = _post(client, SILENT[0])
    assert quiet.status_code == 200 and quiet.json()["decision"] == "PASS"
    speaking = _post(client, VOICE[0]).json()
    assert (speaking["decision"], speaking["reason"]) == ("FAIL", "room_sound")
    assert speaking["user_message"] == ROOM_MESSAGES["room_sound"]


def test_api_room_check_rejects_unknown_file_type(client):
    response = client.post("/quality/room_check", files={"audio": ("room.txt", b"hello", "text/plain")})
    assert response.status_code == 400


def test_health_lists_room_check_limits(client):
    room = client.get("/health").json()["thresholds"]["room_check"]
    assert room["skip_start_s"] == load_config()["room_check"]["skip_start_s"]
    assert room["min_speech_band_contrast_db"] == load_config()["voice_check"]["min_speech_band_contrast_db"]
