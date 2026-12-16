"""Checks on the Italian PD phone-recording -> speaker mapping (no audio needed)."""

import re

import pandas as pd
import pytest

from component2_phonation import phone_recorded_pd_italian_dataset as ds


@pytest.fixture(scope="module")
def mapping():
    return pd.read_csv(ds.MAPPING_CSV)


def test_statuses_are_known(mapping):
    assert set(mapping["status"]) <= {"kept", "duplicate", "uncertain", "too_short"}


def test_every_phone_file_listed_once(mapping):
    assert mapping["phone_file"].is_unique


def test_kept_rows_use_distinct_original_recordings(mapping):
    # A second re-recording of the same original file must not count twice.
    kept = mapping[mapping["status"] == "kept"]
    assert kept["original_file"].is_unique


def test_participant_ids_are_anonymous(mapping):
    # Hashed speaker folder, never the speaker's name.
    kept = mapping[mapping["status"] == "kept"]
    assert all(re.fullmatch(r"PHONE_PD_ITALIAN_[0-9a-f]{8}", pid) for pid in kept["participant_id"])
    assert not mapping["original_file"].dropna().str.contains(r"[\\/]").any()


def test_some_speakers_have_several_recordings(mapping):
    # The reason the mapping exists: files are not one-per-speaker.
    kept = mapping[mapping["status"] == "kept"]
    assert kept["participant_id"].nunique() < len(kept)


def test_apply_participant_map_filters_and_relabels(mapping):
    kept = mapping[mapping["status"] == "kept"].iloc[0]
    dropped = mapping[mapping["status"] != "kept"].iloc[0]
    frame = pd.DataFrame({
        "filename": [kept["phone_file"], dropped["phone_file"]],
        "participant_id": ["PHONE_PD_ITALIAN_01", "PHONE_PD_ITALIAN_02"],
    })
    out = ds.apply_participant_map(frame)
    assert list(out["filename"]) == [kept["phone_file"]]
    assert list(out["participant_id"]) == [kept["participant_id"]]
