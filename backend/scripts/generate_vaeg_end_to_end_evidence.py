from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from app.configuration import REPOSITORY_ROOT, load_benchmark_dataset
from app.vaeg_experiment import run_vaeg_end_to_end_experiment


DATASET_ID = "cora-superset-v1"
DATASET_PATH = REPOSITORY_ROOT / "data" / "benchmarks" / f"{DATASET_ID}.json"
OUTPUT_PATH = REPOSITORY_ROOT / "data" / "evidence" / "vaeg-end-to-end-v1.json"


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def build_evidence() -> dict[str, Any]:
    dataset = load_benchmark_dataset(DATASET_ID)
    fixtures = [fixture for fixture in dataset.fixtures if fixture.split == "evaluation"]
    result = run_vaeg_end_to_end_experiment(fixtures)
    artifact = {
        "artifact_id": "vaeg-end-to-end-v1",
        "artifact_version": "1.0.0",
        "generated_at": dataset.frozen_at,
        "dataset": {
            "id": dataset.dataset_id,
            "version": dataset.version,
            "split": "evaluation",
            "fixture_count": len(fixtures),
            "source_sha256": _file_sha256(DATASET_PATH),
        },
        **result,
        "reproduction_command": (
            "cd backend && python -m scripts.generate_vaeg_end_to_end_evidence --check"
        ),
    }
    artifact["artifact_sha256"] = _canonical_sha256(artifact)
    return artifact


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(build_evidence(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text(encoding="utf-8") != rendered:
            raise SystemExit("VAEG end-to-end evidence artifact is stale; regenerate without --check.")
        return
    OUTPUT_PATH.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()