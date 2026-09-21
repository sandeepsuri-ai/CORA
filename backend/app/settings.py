from __future__ import annotations

import ipaddress
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


_PLUGIN_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


class Settings(BaseSettings):
    """Runtime configuration. Secrets and endpoints come from the environment only."""

    model_config = SettingsConfigDict(env_prefix="CORA_", env_file=".env", extra="ignore")

    mode: str = "mock"
    debug: bool = False
    database_url: str = "sqlite:///./cora.db"
    production_posture: bool = False
    database_tls_ca_path: str | None = None
    database_pool_size: int = Field(default=5, ge=1, le=100)
    database_max_overflow: int = Field(default=10, ge=0, le=100)
    database_pool_timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    database_pool_recycle_seconds: int = Field(default=1_800, ge=60, le=86_400)
    database_pool_pre_ping: bool = False
    request_timeout_s: float = 30.0
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allowed_hosts: str = "localhost,127.0.0.1,testserver"
    static_dir: str | None = None
    enable_live_shadow: bool = False
    require_api_key: bool = False
    bootstrap_api_key: SecretStr | None = None
    api_key_touch_interval_seconds: int = Field(default=60, ge=1, le=3_600)
    context_reference_ttl_seconds: int = 3600
    max_reference_content_bytes: int = 2_000_000
    max_restore_references: int = 20
    max_restored_bytes: int = 2_000_000
    max_json_depth: int = 40
    max_json_elements: int = 100_000
    semantic_cache_ttl_seconds: int = 3600
    semantic_cache_max_entries_per_project: int = 1_000
    semantic_cache_similarity_threshold: float = 0.95
    semantic_cache_min_confidence: float = 0.8
    semantic_cache_min_tokens: int = Field(default=1, ge=1, le=1_000)
    reference_storage_backend: str = "memory"
    encrypted_object_path: str = "/data/objects"
    encryption_master_key: SecretStr | None = None
    encryption_key_version: str = "v1"
    oidc_enabled: bool = False
    oidc_issuer: str | None = None
    oidc_audience: str | None = None
    oidc_verification_key: SecretStr | None = None
    oidc_algorithm: str = "HS256"
    deployment_region: str = "global"
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 60
    webhook_signing_key: SecretStr | None = None
    webhook_max_attempts: int = 3
    webhook_poll_interval_seconds: float = Field(default=1.0, ge=0.1, le=60)
    webhook_timeout_seconds: float = Field(default=10.0, gt=0, le=120)
    webhook_delivery_enabled: bool = False
    vaeg_enabled: bool = False
    vaeg_mode: str = Field(default="legacy", pattern="^(legacy|shadow|candidate|active)$")
    vaeg_min_evidence_confidence: float = Field(default=0.8, ge=0, le=1)
    vaeg_uncertainty_margin: float = Field(default=0.05, ge=0, le=1)
    vaeg_max_restored_characters: int = Field(default=4_000, ge=1, le=50_000)
    vaeg_planner_timeout_ms: int = Field(default=25, ge=1, le=5_000)
    vaeg_max_protected_spans: int = Field(default=512, ge=1, le=5_000)
    vaeg_max_candidate_plans: int = Field(default=64, ge=1, le=1_000)
    vaeg_max_graph_nodes: int = Field(default=512, ge=8, le=10_000)
    vaeg_promotion_artifact_sha256: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
    )

    llmlingua_enabled: bool = False
    llmlingua_timeout_seconds: float = Field(default=5.0, gt=0, le=120)
    llmlingua_max_input_characters: int = Field(default=60_000, ge=1, le=60_000)
    llmlingua_target_rate: float = Field(default=0.5, gt=0, le=1)
    llmlingua_minimum_quality_retention: float = Field(default=0.7, gt=0, le=1)
    llmlingua_max_information_risk: float = Field(default=0.3, gt=0, le=1)
    litellm_enabled: bool = False
    litellm_allowed_providers: str = ""
    litellm_allowed_hosts: str = ""
    litellm_api_base: str | None = None
    litellm_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    trulens_enabled: bool = False
    trulens_timeout_seconds: float = Field(default=5.0, gt=0, le=120)
    semantic_router_enabled: bool = False
    semantic_router_timeout_seconds: float = Field(default=0.25, gt=0, le=30)
    semantic_router_confidence_threshold: float = Field(default=0.7, ge=0, le=1)
    semantic_router_max_input_characters: int = Field(default=8_000, ge=1, le=60_000)
    otlp_enabled: bool = False
    otlp_endpoint: str | None = None
    otlp_allowed_hosts: str = ""
    otlp_queue_capacity: int = Field(default=256, ge=1, le=100_000)
    otlp_batch_size: int = Field(default=64, ge=1, le=1_000)
    otlp_timeout_seconds: float = Field(default=2.0, gt=0, le=30)

    azure_endpoint: str | None = None
    azure_api_key: str | None = None
    azure_api_version: str = "2024-10-21"
    azure_temperature: float = 0.0
    azure_deployment_small: str | None = None
    azure_deployment_medium: str | None = None
    azure_deployment_large: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str | None = None
    live_benchmark_enabled: bool = False
    live_azure_endpoint: str | None = None
    live_azure_api_key: str | None = None
    live_azure_api_version: str = "2024-10-21"
    live_azure_deployment_economical: str | None = None
    live_azure_deployment_frontier: str | None = None
    live_economical_input_price_per_million: float = 0.0
    live_economical_output_price_per_million: float = 0.0
    live_frontier_input_price_per_million: float = 0.0
    live_frontier_output_price_per_million: float = 0.0
    live_benchmark_repeats: int = 3
    live_benchmark_temperature: float = 0.2

    @model_validator(mode="after")
    def validate_plugin_configuration(self) -> "Settings":
        if self.vaeg_mode == "active":
            raise ValueError(
                "VAEG active mode is unavailable until promotion gates pass."
            )
        providers = self.litellm_provider_allowlist()
        if self.litellm_enabled:
            if not providers:
                raise ValueError("Enabled LiteLLM requires an explicit provider allowlist.")
            if any(not _PLUGIN_NAME.fullmatch(provider) for provider in providers):
                raise ValueError("LiteLLM provider allowlist contains an invalid provider name.")
            if self.litellm_api_base is not None:
                _validate_plugin_endpoint(
                    self.litellm_api_base,
                    allowed_hosts=self.litellm_host_allowlist(),
                    label="LiteLLM API base",
                    allow_private_hosts=False,
                )

        if self.otlp_enabled:
            if self.otlp_endpoint is None:
                raise ValueError("Enabled OTLP export requires an endpoint.")
            _validate_plugin_endpoint(
                self.otlp_endpoint,
                allowed_hosts=self.otlp_host_allowlist(),
                label="OTLP endpoint",
                allow_private_hosts=True,
            )
            if self.otlp_batch_size > self.otlp_queue_capacity:
                raise ValueError("OTLP batch size must not exceed queue capacity.")
        return self

    def effective_vaeg_mode(self) -> str:
        if self.vaeg_mode != "legacy":
            return self.vaeg_mode
        return "candidate" if self.vaeg_enabled else "legacy"

    def litellm_provider_allowlist(self) -> tuple[str, ...]:
        return _comma_separated(self.litellm_allowed_providers)

    def litellm_host_allowlist(self) -> tuple[str, ...]:
        return _comma_separated(self.litellm_allowed_hosts)

    def otlp_host_allowlist(self) -> tuple[str, ...]:
        return _comma_separated(self.otlp_allowed_hosts)

    def azure_configured(self) -> bool:
        return bool(
            self.azure_endpoint
            and self.azure_api_key
            and self.azure_deployment_small
            and self.azure_deployment_medium
            and self.azure_deployment_large
        )

    def deployment_for_tier(self, tier: str) -> str | None:
        return {
            "small": self.azure_deployment_small,
            "medium": self.azure_deployment_medium,
            "large": self.azure_deployment_large,
        }.get(tier)

    def cors_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def allowed_host_list(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]

    def live_benchmark_configured(self) -> bool:
        return bool(
            self.live_benchmark_enabled
            and self.live_azure_endpoint
            and self.live_azure_api_key
            and self.live_azure_deployment_economical
            and self.live_azure_deployment_frontier
            and self.live_economical_input_price_per_million > 0
            and self.live_economical_output_price_per_million > 0
            and self.live_frontier_input_price_per_million > 0
            and self.live_frontier_output_price_per_million > 0
        )

    def validate_operating_posture(self) -> None:
        if self.mode not in {"mock", "azure", "multi"}:
            raise RuntimeError(f"Unsupported CORA mode: {self.mode}")
        if self.production_posture:
            database_url = make_url(self.database_url)
            if self.debug:
                raise RuntimeError("Production posture requires CORA_DEBUG=false.")
            if not self.allowed_host_list() or "*" in self.allowed_host_list():
                raise RuntimeError("Production posture requires explicit allowed hosts.")
            if database_url.get_backend_name() != "postgresql":
                raise RuntimeError("Production posture requires PostgreSQL.")
            if database_url.query.get("sslmode") != "verify-full":
                raise RuntimeError("Production posture requires PostgreSQL sslmode=verify-full.")
            if not self.database_tls_ca_path:
                raise RuntimeError("Production posture requires CORA_DATABASE_TLS_CA_PATH.")
            if database_url.query.get("sslrootcert") != self.database_tls_ca_path:
                raise RuntimeError(
                    "PostgreSQL sslrootcert must match CORA_DATABASE_TLS_CA_PATH."
                )
            if not Path(self.database_tls_ca_path).is_file():
                raise RuntimeError("The configured PostgreSQL TLS CA file does not exist.")
        if self.mode == "azure" and not self.azure_configured():
            raise RuntimeError("Azure mode requires an endpoint, API key, and all three deployments.")
        if self.mode != "mock" and not self.require_api_key:
            raise RuntimeError("Live provider modes require CORA_REQUIRE_API_KEY=true.")
        if self.mode != "mock" and self.bootstrap_api_key is None:
            raise RuntimeError("Live provider modes require CORA_BOOTSTRAP_API_KEY.")
        if self.bootstrap_api_key and len(self.bootstrap_api_key.get_secret_value()) < 24:
            raise RuntimeError("CORA_BOOTSTRAP_API_KEY must contain at least 24 characters.")
        if self.reference_storage_backend not in {"memory", "encrypted_local"}:
            raise RuntimeError("Unsupported CORA reference storage backend.")
        if self.reference_storage_backend == "encrypted_local" and self.encryption_master_key is None:
            raise RuntimeError("Encrypted reference storage requires CORA_ENCRYPTION_MASTER_KEY.")
        if self.oidc_enabled and not (
            self.oidc_issuer and self.oidc_audience and self.oidc_verification_key
        ):
            raise RuntimeError("OIDC requires issuer, audience, and verification key settings.")
        if self.oidc_enabled and not self.oidc_issuer.startswith("https://"):
            raise RuntimeError("OIDC issuer must use HTTPS.")
        if (
            self.oidc_enabled
            and self.oidc_algorithm == "HS256"
            and len(self.oidc_verification_key.get_secret_value().encode("utf-8")) < 32
        ):
            raise RuntimeError("HS256 OIDC verification keys must contain at least 32 bytes.")
        if self.oidc_algorithm not in {"HS256", "RS256"}:
            raise RuntimeError("OIDC algorithm must be HS256 or RS256.")
        if self.rate_limit_requests < 1 or self.rate_limit_window_seconds < 1:
            raise RuntimeError("Rate limit request and window values must be positive.")
        if self.webhook_max_attempts < 1:
            raise RuntimeError("Webhook max attempts must be positive.")
        if self.webhook_delivery_enabled and (
            self.webhook_signing_key is None
            or len(self.webhook_signing_key.get_secret_value().encode("utf-8")) < 32
        ):
            raise RuntimeError("Webhook delivery requires a signing key of at least 32 bytes.")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def _comma_separated(value: str) -> tuple[str, ...]:
    return tuple(
        sorted({item.strip().casefold().rstrip(".") for item in value.split(",") if item.strip()})
    )


def _validate_plugin_endpoint(
    endpoint: str,
    *,
    allowed_hosts: tuple[str, ...],
    label: str,
    allow_private_hosts: bool,
) -> None:
    try:
        parsed = urlsplit(endpoint.strip())
        parsed.port
    except ValueError as error:
        raise ValueError(f"{label} is invalid.") from error
    host = (parsed.hostname or "").casefold().rstrip(".")
    if (
        parsed.scheme != "https"
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            f"{label} must be an HTTPS URL without credentials, query, or fragment."
        )
    if not allowed_hosts or host not in allowed_hosts:
        raise ValueError(f"{label} host must be explicitly allowlisted.")
    if allow_private_hosts:
        return
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError(f"{label} host is not permitted.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return
    if not address.is_global:
        raise ValueError(f"{label} host is not permitted.")
