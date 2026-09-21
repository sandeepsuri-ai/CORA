from __future__ import annotations

from dataclasses import dataclass
import ipaddress
from typing import Literal
from urllib.parse import urlsplit

import jwt
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from .database import RunStore
from .settings import Settings


ALLOWED_ROLES = {"user", "admin", "billing_reader", "reviewer"}


@dataclass(frozen=True)
class RequestContext:
    tenant_id: str
    project_id: str
    key_id: str
    roles: frozenset[str]
    retention_mode: str

    def require(self, *roles: str) -> None:
        if not self.roles.intersection(roles):
            raise HTTPException(
                status_code=403,
                detail={"code": "FORBIDDEN", "message": "This API key lacks the required role.", "retryable": False},
            )


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    roles: list[str] = Field(default_factory=lambda: ["user"])


class QuotaUpdate(BaseModel):
    monthly_requests: int = Field(ge=1, le=100_000_000)
    monthly_tokens: int = Field(ge=1, le=10_000_000_000)
    monthly_cost_usd: float = Field(gt=0, le=10_000_000)


class RetentionUpdate(BaseModel):
    mode: Literal["metadata_only", "pii_redacted", "full"]


class ComplianceUpdate(BaseModel):
    residency_region: str = Field(min_length=2, max_length=64)
    auto_delete_days: int = Field(ge=1, le=3650)
    legal_hold: bool = False
    data_classification: Literal["public", "internal", "confidential", "restricted"] = "internal"


class PolicyUpdate(BaseModel):
    min_quality: float = Field(ge=0, le=1)
    max_cost_usd: float = Field(gt=0, le=10_000)
    max_latency_ms: int = Field(gt=0, le=300_000)
    allowed_tiers: list[Literal["small", "medium", "large"]] = Field(min_length=1)
    allowed_providers: list[str] = Field(default_factory=list)


class ReplayRequest(BaseModel):
    original_run_id: str
    mode: Literal["trace-only", "shadow"] = "trace-only"


class WebhookCreate(BaseModel):
    url: str
    event_types: list[Literal["run.completed", "run.failed", "benchmark.completed", "quota.exceeded"]] = Field(min_length=1)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        local_development = hostname in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme != "https" and not (parsed.scheme == "http" and local_development):
            raise ValueError("Webhook URLs must use HTTPS outside local development.")
        if parsed.username or parsed.password or parsed.query or parsed.fragment or not hostname:
            raise ValueError("Webhook URLs cannot contain credentials, query, or fragment.")
        try:
            address = ipaddress.ip_address(hostname)
        except ValueError:
            address = None
        if address is not None and not address.is_global and not local_development:
            raise ValueError("Webhook URLs cannot target private or reserved IP addresses.")
        return value


class ReviewClaim(BaseModel):
    reviewer: str = Field(min_length=1, max_length=120)


class ReviewResolution(BaseModel):
    reviewer: str = Field(min_length=1, max_length=120)
    resolution: Literal["approved", "rejected", "needs_more_info"]
    notes: str = Field(default="", max_length=2000)


class ProviderInvoiceItem(BaseModel):
    run_id: str = Field(min_length=1, max_length=80)
    amount_usd: float = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class ProviderInvoiceImport(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    invoice_id: str = Field(min_length=1, max_length=120)
    currency: Literal["USD"] = "USD"
    period_start: str = Field(min_length=1, max_length=32)
    period_end: str = Field(min_length=1, max_length=32)
    items: list[ProviderInvoiceItem] = Field(min_length=1, max_length=100_000)


class RoutingPolicyProposal(BaseModel):
    experiment_id: str
    candidate_arm: str
    minimum_samples_per_arm: int = Field(default=10, ge=1, le=1_000_000)
    max_quality_regression: float = Field(default=0.02, ge=0, le=1)
    max_cost_increase_percent: float = Field(default=0, ge=-100, le=10_000)


class RoutingPolicyTransition(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


def _api_key(request: Request) -> str | None:
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return request.headers.get("X-API-Key")


def resolve_context(request: Request, store: RunStore, settings: Settings) -> RequestContext:
    secret = _api_key(request)
    if secret:
        record = store.authenticate(
            secret,
            touch_interval_seconds=settings.api_key_touch_interval_seconds,
        )
        if record is not None:
            return RequestContext(
                tenant_id=record["tenant_id"],
                project_id=record["project_id"],
                key_id=record["key_id"],
                roles=frozenset(record["roles"]),
                retention_mode=record["retention_mode"],
            )
        if settings.oidc_enabled and request.headers.get("Authorization", "").lower().startswith("bearer "):
            try:
                claims = jwt.decode(
                    secret,
                    settings.oidc_verification_key.get_secret_value(),
                    algorithms=[settings.oidc_algorithm],
                    audience=settings.oidc_audience,
                    issuer=settings.oidc_issuer,
                    options={"require": ["exp", "iss", "aud", "sub", "tenant_id", "project_id", "roles"]},
                )
            except jwt.PyJWTError as error:
                raise HTTPException(
                    status_code=401,
                    detail={"code": "INVALID_TOKEN", "message": "OIDC token validation failed.", "retryable": False},
                ) from error
            roles = claims.get("roles")
            if not isinstance(roles, list) or not set(roles).issubset(ALLOWED_ROLES):
                raise HTTPException(status_code=403, detail={"code": "INVALID_ROLES", "message": "OIDC roles are invalid.", "retryable": False})
            project = store.get_project(str(claims["tenant_id"]), str(claims["project_id"]))
            if project is None:
                raise HTTPException(status_code=403, detail={"code": "INVALID_SCOPE", "message": "OIDC project scope is invalid.", "retryable": False})
            tenant_context = store.context_for_project(str(claims["tenant_id"]), str(claims["project_id"]))
            return RequestContext(
                tenant_id=str(claims["tenant_id"]),
                project_id=str(claims["project_id"]),
                key_id=f"oidc:{claims['sub']}",
                roles=frozenset(roles),
                retention_mode=tenant_context["retention_mode"],
            )
        if record is None:
            raise HTTPException(
                status_code=401,
                detail={"code": "INVALID_API_KEY", "message": "Authentication failed.", "retryable": False},
            )
    if settings.require_api_key:
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHORIZED", "message": "An API key is required.", "retryable": False},
        )
    default = store.default_context()
    return RequestContext(
        tenant_id=default["tenant_id"],
        project_id=default["project_id"],
        key_id="local-development",
        roles=frozenset(ALLOWED_ROLES),
        retention_mode=default["retention_mode"],
    )
