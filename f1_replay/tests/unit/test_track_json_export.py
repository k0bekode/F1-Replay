import json

import pytest

from f1_replay.export import export_generated_track_json, generated_track_to_dict
from f1_replay.models import GeneratedTrackSample


def sample() -> GeneratedTrackSample:
    return GeneratedTrackSample(
        generated_sample_id="silverstone_0",
        circuit_id="silverstone",
        sample_order=0,
        centre_x=1.0,
        centre_y=2.0,
        inner_x=0.0,
        inner_y=1.0,
        outer_x=2.0,
        outer_y=3.0,
        tangent_x=1.0,
        tangent_y=0.0,
        normal_x=0.0,
        normal_y=1.0,
        cumulative_distance=0.0,
    )


def test_generated_track_to_dict_contains_verification_fields() -> None:
    payload = generated_track_to_dict([sample()])

    assert payload["format"] == "f1_replay.generated_track.v1"
    assert payload["sample_count"] == 1
    exported_sample = payload["samples"][0]
    assert exported_sample["centre_x"] == 1.0
    assert exported_sample["inner_x"] == 0.0
    assert exported_sample["outer_x"] == 2.0
    assert exported_sample["tangent_x"] == 1.0
    assert exported_sample["normal_y"] == 1.0
    assert exported_sample["cumulative_distance"] == 0.0


def test_export_generated_track_json_writes_file(tmp_path) -> None:
    output_path = tmp_path / "exports" / "track.json"

    result = export_generated_track_json([sample()], output_path)

    assert result == output_path
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["sample_count"] == 1
    assert payload["samples"][0]["generated_sample_id"] == "silverstone_0"


def test_generated_track_to_dict_rejects_non_track_samples() -> None:
    with pytest.raises(TypeError, match="GeneratedTrackSample"):
        generated_track_to_dict([object()])
