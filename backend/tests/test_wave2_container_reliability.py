from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_frontend_health_uses_ipv4_and_backend_readiness() -> None:
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    nginx = (ROOT / "frontend/nginx/default.conf.template").read_text(encoding="utf-8")

    assert "http://127.0.0.1:8080/_health" in compose
    assert "location = /_health" in nginx
    assert "${BACKEND_URL}/api/v1/ready" in nginx
    assert "proxy_set_header Host 127.0.0.1;" in nginx
    assert "http://localhost:8080" not in compose
    assert "${CORA_BACKEND_PORT:-8000}:8000" in compose
    assert "${CORA_FRONTEND_PORT:-5173}:8080" in compose


def test_nginx_has_vite_compatible_security_headers() -> None:
    nginx = (ROOT / "frontend/nginx/default.conf.template").read_text(encoding="utf-8")

    assert "Content-Security-Policy" in nginx
    assert "script-src 'self'" in nginx
    assert "connect-src 'self'" in nginx
    assert "X-Content-Type-Options \"nosniff\"" in nginx
    assert "X-Frame-Options \"DENY\"" in nginx
    assert "frame-ancestors 'none'" in nginx


def test_production_compose_stages_tls_key_with_postgres_permissions() -> None:
    production = (ROOT / "compose.production.yaml").read_text(encoding="utf-8")

    assert "postgres-tls-init:" in production
    assert "${CORA_POSTGRES_TLS_DIR:" in production
    assert ":/source:ro" in production
    assert "CORA_POSTGRES_TLS_CERT_PATH" not in production
    assert "CORA_POSTGRES_TLS_KEY_PATH" not in production
    assert "chmod 0600 /tls/server.key" in production
    assert "condition: service_completed_successfully" in production
    assert "cora-postgres-tls:/run/secrets/postgres:ro" in production
    assert "ssl=on" in production


def test_production_compose_runs_locked_down_webhook_worker() -> None:
    production = (ROOT / "compose.production.yaml").read_text(encoding="utf-8")

    assert "webhook-worker:" in production
    assert '["python", "-m", "scripts.deliver_webhooks", "--forever"]' in production
    assert 'CORA_WEBHOOK_DELIVERY_ENABLED: "false"' in production
    assert production.count('CORA_WEBHOOK_DELIVERY_ENABLED: "true"') == 1
    assert "CORA_WEBHOOK_SIGNING_KEY:" in production
    assert "backend:" in production
    assert "condition: service_healthy" in production
    assert "no-new-privileges:true" in production
    assert "CORA_WEBHOOK_HEALTH_PATH: /tmp/cora-webhook-worker.ready" in production
    assert "time.time()-os.path.getmtime(p)<30" in production


def test_production_compose_bounds_resources_and_logs() -> None:
    production = (ROOT / "compose.production.yaml").read_text(encoding="utf-8")

    assert production.count("pids_limit:") == 5
    assert production.count("max-size:") == 4
    assert "CORA_BACKEND_MEMORY_LIMIT" in production
    assert "CORA_POSTGRES_MEMORY_LIMIT" in production
    assert "CORA_WEBHOOK_MEMORY_LIMIT" in production
    assert "CORA_FRONTEND_MEMORY_LIMIT" in production


def test_production_compose_forces_legacy_vaeg_mode() -> None:
    production = (ROOT / "compose.production.yaml").read_text(encoding="utf-8")

    assert 'CORA_VAEG_ENABLED: "false"' in production
    assert "CORA_VAEG_MODE: legacy" in production
    assert "CORA_ALLOWED_HOSTS:?set the production API host allowlist" in production
    assert "CORA_CORS_ORIGINS:?set the production browser origin allowlist" in production


def test_backend_image_installs_matching_postgres_client() -> None:
    dockerfile = (ROOT / "backend/Dockerfile").read_text(encoding="utf-8")

    assert "postgresql-client-17" in dockerfile
    assert 'grep --quiet " 17\\."' in dockerfile


def test_azure_script_fails_closed_before_cli_for_provider_mode() -> None:
    script = (ROOT / "deploy/deploy-azure.ps1").read_text(encoding="utf-8")

    fail_closed = script.index("if ($Mode -eq 'azure')")
    first_cli_call = script.index("az version")
    assert fail_closed < first_cli_call
    assert "AZURE_OPENAI_KEY" not in script
    assert "CORA_AZURE_API_KEY=" not in script


def test_appservice_deployment_requires_verified_readiness() -> None:
    script = (ROOT / "deploy/deploy-appservice.ps1").read_text(encoding="utf-8")

    assert "function Wait-ForCoraReady" in script
    assert "Wait-ForCoraReady $appUrl" in script
    assert "Deployment verified:" in script
    assert "CORA_VAEG_ENABLED=false" in script
    assert "CORA_VAEG_MODE=legacy" in script


def test_azure_mock_topology_is_labeled_demo_and_keeps_backend_internal() -> None:
    script = (ROOT / "deploy/deploy-azure.ps1").read_text(encoding="utf-8")

    assert "CORA_DEPLOYMENT_CLASS=demo" in script
    assert "simulated demo data; ephemeral storage" in script
    assert "--ingress internal" in script