"""JSON evidence exports for generated track models."""

import json
from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path

from f1_replay.models import GeneratedTrackSample


# 
# - __init__.py ("from f1_replay.export.track_json import (")


def generated_track_to_dict(
    samples: Iterable[GeneratedTrackSample],
) -> dict[str, object]:
    """Return a serialisable evidence structure for generated track samples."""
    sample_list = list(samples)
    if not all(isinstance(sample, GeneratedTrackSample) for sample in sample_list):
        raise TypeError("samples must contain only GeneratedTrackSample records")

    return {
        "format": "f1_replay.generated_track.v1",
        "sample_count": len(sample_list),
        "samples": [asdict(sample) for sample in sample_list],
    }


def export_generated_track_json(
    samples: Iterable[GeneratedTrackSample],
    path: str | Path,
) -> Path:
    """Write generated track samples to a JSON evidence file."""
    target_path = Path(path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    payload = generated_track_to_dict(samples)
    target_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target_path
