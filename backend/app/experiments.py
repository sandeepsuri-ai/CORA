from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


BUCKET_COUNT = 10_000


@dataclass(frozen=True)
class ExperimentAssignment:
    assignment_key_hash: str
    arm_name: str
    bucket: int
    hash_algorithm: str = "sha256-v1"


def assign_experiment_arm(
    experiment_id: str,
    allocation_salt: str,
    assignment_key: str,
    arms: list[dict[str, Any]],
) -> ExperimentAssignment:
    if not assignment_key:
        raise ValueError("assignment_key must not be empty.")
    if len(arms) < 2:
        raise ValueError("An experiment requires at least two arms.")
    total_weight = sum(int(arm["weight"]) for arm in arms)
    if total_weight <= 0:
        raise ValueError("Experiment arm weights must be positive.")
    assignment_key_hash = hashlib.sha256(
        f"{allocation_salt}\0{assignment_key}".encode("utf-8")
    ).hexdigest()
    digest = hashlib.sha256(
        f"{allocation_salt}\0{experiment_id}\0{assignment_key_hash}".encode("utf-8")
    ).digest()
    bucket = int.from_bytes(digest[:8], "big") % BUCKET_COUNT
    weighted_value = bucket * total_weight / BUCKET_COUNT
    cumulative = 0
    for arm in arms:
        cumulative += int(arm["weight"])
        if weighted_value < cumulative:
            return ExperimentAssignment(assignment_key_hash, str(arm["name"]), bucket)
    return ExperimentAssignment(assignment_key_hash, str(arms[-1]["name"]), bucket)