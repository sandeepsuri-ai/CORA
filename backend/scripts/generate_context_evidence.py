from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from app.configuration import REPOSITORY_ROOT, load_benchmark_dataset
from app.database import RunStore
from app.engine import CoraEngine, MockProvider, PASS_MODEL
from app.optimization_benchmark import run_optimization_benchmark


DATASET_ID = "cora-context-v1"
OUTPUT_PATH = REPOSITORY_ROOT / "data" / "evidence" / "cora-context-evaluation-v1.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def build_evidence() -> dict[str, Any]:
    dataset = load_benchmark_dataset(DATASET_ID)
    fixtures = [fixture for fixture in dataset.fixtures if fixture.split == "evaluation"]
    with tempfile.TemporaryDirectory(prefix="cora-context-evidence-") as directory:
        store = RunStore(f"sqlite:///{Path(directory, 'evidence.db').as_posix()}")

        def engine_factory() -> CoraEngine:
            return CoraEngine(store, provider=MockProvider(), pass_model=PASS_MODEL)

        try:
            result = run_optimization_benchmark(
                engine_factory(), fixtures, engine_factory=engine_factory
            )
        finally:
            store.engine.dispose()
    config_paths = {
        "dataset": REPOSITORY_ROOT / "data" / "benchmarks" / f"{DATASET_ID}.json",
        "models": REPOSITORY_ROOT / "config" / "models.json",
        "routing": REPOSITORY_ROOT / "config" / "routing.json",
        "evaluators": REPOSITORY_ROOT / "config" / "evaluators.json",
    }
    return {
        "evidence_type": "simulated_demo",
        "dataset_id": dataset.dataset_id,
        "dataset_version": dataset.version,
        "dataset_frozen_at": dataset.frozen_at,
        "dataset_split": "evaluation",
        "fixture_count": len(fixtures),
        "configuration_sha256": {
            name: _sha256(path) for name, path in sorted(config_paths.items())
        },
        "results": result["results"],
        "items": result["items"],
        "metrics": result["metrics"],
        "reproduction_command": (
            "cd backend && python -m scripts.generate_context_evidence --check"
        ),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(build_evidence(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text(encoding="utf-8") != rendered:
            raise SystemExit("Context evidence artifact is stale; regenerate without --check.")
        return
    OUTPUT_PATH.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    main()