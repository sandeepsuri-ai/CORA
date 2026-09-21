from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from .database import (
    CacheEventRecord,
    CacheRecord,
    CompressionResultRecord,
    ExecutionPlanRecord,
    ExperimentAssignmentRecord,
    HumanReviewRecord,
    ModelAttemptRecord,
    OptimizationPlanRecord,
    RecoveryActionRecord,
    ReferenceObjectRecord,
    ReplayRecord,
    RequestProfileRecord,
    RouteOutcomeRecord,
    RunEventRecord,
    RunInputRecord,
    RunRecord,
    RunStore,
    SemanticCacheRecord,
    TokenUsageRecord,
    VerificationRecord,
)
from .storage.objects import ObjectBackend


CONTENT_TABLES = (
    ModelAttemptRecord,
    VerificationRecord,
    TokenUsageRecord,
    RunEventRecord,
    OptimizationPlanRecord,
    CompressionResultRecord,
    ExecutionPlanRecord,
    RecoveryActionRecord,
    RequestProfileRecord,
)


class RetentionLifecycle:
    def __init__(
        self,
        store: RunStore,
        object_backend: ObjectBackend | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.store = store
        self.object_backend = object_backend
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def run(self, tenant_id: str, project_id: str, *, apply: bool = False) -> dict[str, Any]:
        project = self.store.get_project(tenant_id, project_id)
        compliance = self.store.get_compliance(project_id, tenant_id)
        if project is None or compliance is None:
            raise LookupError("Project compliance scope was not found.")

        now = self.clock()
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        now = now.astimezone(timezone.utc)
        cutoff = now - timedelta(days=compliance["auto_delete_days"])
        if compliance["legal_hold"]:
            result = self._result(tenant_id, project_id, apply, cutoff, "legal_hold", {})
            if apply:
                self._audit(result)
            return result

        candidates = self._candidates(tenant_id, project_id, cutoff, now.timestamp())
        counts = {name: len(values) for name, values in candidates.items()}
        if not apply:
            return self._result(tenant_id, project_id, False, cutoff, "dry_run", counts)

        references = candidates["reference_objects"]
        if references and self.object_backend is None:
            raise RuntimeError("A configured object backend is required to delete retained references.")
        for reference in references:
            assert self.object_backend is not None
            if not self.object_backend.delete(tenant_id, project_id, reference["id"]):
                raise RuntimeError(f"Failed to delete retained reference object {reference['id']}.")

        self._delete_candidates(candidates)
        result = self._result(tenant_id, project_id, True, cutoff, "applied", counts)
        self._audit(result)
        return result

    def _candidates(
        self, tenant_id: str, project_id: str, cutoff: datetime, now_epoch: float
    ) -> dict[str, list[Any]]:
        with Session(self.store.engine) as session:
            scoped_run_ids = list(
                session.scalars(
                    select(RunRecord.id).where(
                        RunRecord.tenant_id == tenant_id,
                        RunRecord.project_id == project_id,
                    )
                ).all()
            )
            expired_run_ids = list(
                session.scalars(
                    select(RunRecord.id).where(
                        RunRecord.tenant_id == tenant_id,
                        RunRecord.project_id == project_id,
                        RunRecord.created_at <= cutoff,
                    )
                ).all()
            )
            exact_cache_ids = list(
                session.scalars(
                    select(CacheRecord.key_hash).where(
                        CacheRecord.source_run_id.in_(scoped_run_ids),
                        or_(
                            CacheRecord.expires_at_epoch <= now_epoch,
                            CacheRecord.source_run_id.in_(expired_run_ids),
                        ),
                    )
                ).all()
            )
            semantic_cache_ids = list(
                session.scalars(
                    select(SemanticCacheRecord.key_hash).where(
                        SemanticCacheRecord.tenant_id == tenant_id,
                        SemanticCacheRecord.project_id == project_id,
                        or_(
                            SemanticCacheRecord.expires_at_epoch <= now_epoch,
                            SemanticCacheRecord.source_run_id.in_(expired_run_ids),
                        ),
                    )
                ).all()
            )
            reference_rows = session.scalars(
                select(ReferenceObjectRecord).where(
                    ReferenceObjectRecord.tenant_id == tenant_id,
                    ReferenceObjectRecord.project_id == project_id,
                    or_(
                        ReferenceObjectRecord.expires_at_epoch <= now_epoch,
                        ReferenceObjectRecord.run_id.in_(expired_run_ids),
                    ),
                )
            ).all()
            replay_ids = list(
                session.scalars(
                    select(ReplayRecord.id).where(
                        ReplayRecord.tenant_id == tenant_id,
                        ReplayRecord.project_id == project_id,
                        or_(
                            ReplayRecord.created_at <= cutoff,
                            ReplayRecord.original_run_id.in_(expired_run_ids),
                            ReplayRecord.replay_run_id.in_(expired_run_ids),
                        ),
                    )
                ).all()
            )
            review_ids = list(
                session.scalars(
                    select(HumanReviewRecord.id).where(
                        HumanReviewRecord.tenant_id == tenant_id,
                        HumanReviewRecord.project_id == project_id,
                        HumanReviewRecord.source_run_id.in_(expired_run_ids),
                    )
                ).all()
            )
            assignment_ids = list(
                session.scalars(
                    select(ExperimentAssignmentRecord.id).where(
                        ExperimentAssignmentRecord.tenant_id == tenant_id,
                        ExperimentAssignmentRecord.project_id == project_id,
                        ExperimentAssignmentRecord.run_id.in_(expired_run_ids),
                    )
                ).all()
            )
            route_outcome_ids = list(
                session.scalars(
                    select(RouteOutcomeRecord.id).where(
                        RouteOutcomeRecord.tenant_id == tenant_id,
                        RouteOutcomeRecord.project_id == project_id,
                        or_(
                            RouteOutcomeRecord.expires_at_epoch <= now_epoch,
                            RouteOutcomeRecord.run_id.in_(expired_run_ids),
                        ),
                    )
                ).all()
            )
        return {
            "runs": expired_run_ids,
            "run_inputs": expired_run_ids,
            "exact_cache_entries": exact_cache_ids,
            "semantic_cache_entries": semantic_cache_ids,
            "reference_objects": [
                {"id": row.id, "object_uri": row.object_uri} for row in reference_rows
            ],
            "replays": replay_ids,
            "human_reviews": review_ids,
            "experiment_assignments": assignment_ids,
            "route_outcomes": route_outcome_ids,
        }

    def _delete_candidates(self, candidates: dict[str, list[Any]]) -> None:
        run_ids = candidates["runs"]
        with Session(self.store.engine) as session:
            session.execute(delete(CacheRecord).where(CacheRecord.key_hash.in_(candidates["exact_cache_entries"])))
            session.execute(delete(SemanticCacheRecord).where(SemanticCacheRecord.key_hash.in_(candidates["semantic_cache_entries"])))
            session.execute(delete(ReferenceObjectRecord).where(ReferenceObjectRecord.id.in_([row["id"] for row in candidates["reference_objects"]])))
            session.execute(delete(ReplayRecord).where(ReplayRecord.id.in_(candidates["replays"])))
            session.execute(delete(HumanReviewRecord).where(HumanReviewRecord.id.in_(candidates["human_reviews"])))
            session.execute(delete(ExperimentAssignmentRecord).where(ExperimentAssignmentRecord.id.in_(candidates["experiment_assignments"])))
            session.execute(delete(RouteOutcomeRecord).where(RouteOutcomeRecord.id.in_(candidates["route_outcomes"])))
            session.execute(delete(RunInputRecord).where(RunInputRecord.run_id.in_(run_ids)))
            session.execute(delete(CacheEventRecord).where(CacheEventRecord.run_id.in_(run_ids)))
            for model in CONTENT_TABLES:
                session.execute(delete(model).where(model.run_id.in_(run_ids)))
            session.execute(delete(RunRecord).where(RunRecord.id.in_(run_ids)))
            session.commit()

    @staticmethod
    def _result(
        tenant_id: str,
        project_id: str,
        apply: bool,
        cutoff: datetime,
        status: str,
        counts: dict[str, int],
    ) -> dict[str, Any]:
        return {
            "tenant_id": tenant_id,
            "project_id": project_id,
            "mode": "apply" if apply else "dry_run",
            "status": status,
            "cutoff": cutoff.isoformat(),
            "counts": counts,
            "preserved": ["audit_events", "usage_meter", "provider_invoices", "provider_invoice_items"],
        }

    def _audit(self, result: dict[str, Any]) -> None:
        self.store.audit(
            result["tenant_id"],
            result["project_id"],
            "retention-lifecycle",
            "retention.cleanup",
            result["status"],
            {
                "cutoff": result["cutoff"],
                "counts": result["counts"],
                "mode": result["mode"],
                "preserved": result["preserved"],
            },
        )