from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.openai_compat import ChatCompletionRequest, to_agent_request


def client_for(tmp_path: Path) -> TestClient:
    return TestClient(create_app(f"sqlite:///{(tmp_path / 'openai.db').as_posix()}"))


def test_chat_completions_routes_and_returns_cora_extension(tmp_path: Path) -> None:
    response = client_for(tmp_path).post(
        "/v1/chat/completions",
        json={
            "model": "cora-auto",
            "messages": [{"role": "user", "content": "Classify this support ticket: Reset password"}],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["object"] == "chat.completion"
    assert body["choices"][0]["finish_reason"] == "stop"
    assert body["model"] == "mock-small"
    assert body["cora"]["quality_score"] > 0
    assert body["usage"]["total_tokens"] > 0


def test_chat_temperature_is_preserved_for_provider_dispatch() -> None:
    request = ChatCompletionRequest(
        messages=[{"role": "user", "content": "Rewrite this"}],
        temperature=0.7,
    )

    agent_request = to_agent_request(request)

    assert agent_request.constraints.temperature == 0.7


def test_assistant_tool_calls_are_preserved_as_context() -> None:
    request = ChatCompletionRequest(
        messages=[
            {"role": "user", "content": "Check the weather"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [{"id": "call_1", "function": {"name": "weather", "arguments": "{}"}}],
            },
            {"role": "tool", "tool_call_id": "call_1", "content": "sunny"},
            {"role": "user", "content": "Summarize that"},
        ]
    )

    agent_request = to_agent_request(request)

    assert "weather" in (agent_request.context or "")
    assert agent_request.context_segments[1]["role"] == "assistant"


def test_forced_model_shadow_compares_with_cora(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "large",
            "cora_shadow_mode": True,
            "messages": [{"role": "user", "content": "Classify this support ticket: Reset password shadow"}],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["model"] == "mock-large"
    assert body["cora"]["shadow"]["selected_models"] == ["mock-small"]
    assert body["cora"]["shadow"]["informational_only"] is True
    replays = client.get("/api/v1/replays")
    assert replays.status_code == 200
    assert len(replays.json()) == 1
    assert replays.json()[0]["id"] == body["cora"]["shadow"]["replay_id"]
    assert replays.json()[0]["details"]["shadow_models"] == ["mock-small"]
    assert client.get("/api/v1/dashboard/summary").json()["total_requests"] == 2


def test_shadow_quota_block_keeps_primary_and_makes_no_unmetered_call(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    client.put(
        "/api/v1/projects/demo-project/quota",
        json={
            "monthly_requests": 1,
            "monthly_tokens": 100_000,
            "monthly_cost_usd": 100,
        },
    )

    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "large",
            "cora_shadow_mode": True,
            "messages": [{"role": "user", "content": "Classify quota shadow"}],
        },
    )

    assert response.status_code == 200
    assert response.json()["cora"]["shadow"] == {
        "status": "not_run",
        "reason_code": "QUOTA_EXCEEDED",
        "informational_only": True,
    }
    assert client.get("/api/v1/dashboard/summary").json()["total_requests"] == 1
    assert client.get("/api/v1/replays").json() == []


def test_tool_call_requires_tool_capable_model(tmp_path: Path) -> None:
    response = client_for(tmp_path).post(
        "/v1/chat/completions",
        json={
            "model": "cora-auto",
            "messages": [{"role": "user", "content": "Classify this support ticket: Reset password tool"}],
            "tools": [{"type": "function", "function": {"name": "record_result", "parameters": {"type": "object"}}}],
            "tool_choice": "required",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["model"] in {"mock-medium", "mock-large"}
    assert body["choices"][0]["finish_reason"] == "tool_calls"
    assert body["choices"][0]["message"]["tool_calls"][0]["function"]["name"] == "record_result"


def test_streaming_emits_openai_chunks_and_done(tmp_path: Path) -> None:
    with client_for(tmp_path).stream(
        "POST",
        "/v1/chat/completions",
        json={
            "model": "cora-auto",
            "stream": True,
            "messages": [{"role": "user", "content": "Rewrite this status update stream"}],
        },
    ) as response:
        text = "".join(response.iter_text())

    assert response.status_code == 200
    assert "chat.completion.chunk" in text
    assert "data: [DONE]" in text
    assert '"cora"' in text
    assert '"usage"' not in text


def test_streaming_usage_is_an_empty_choices_chunk_when_requested(tmp_path: Path) -> None:
    with client_for(tmp_path).stream(
        "POST",
        "/v1/chat/completions",
        json={
            "model": "cora-auto",
            "stream": True,
            "stream_options": {"include_usage": True},
            "messages": [{"role": "user", "content": "Classify usage stream"}],
        },
    ) as response:
        events = [
            line.removeprefix("data: ")
            for line in response.iter_lines()
            if line.startswith("data: ") and line != "data: [DONE]"
        ]

    chunks = [__import__("json").loads(event) for event in events]
    assert response.status_code == 200
    assert chunks[-1]["choices"] == []
    assert chunks[-1]["usage"]["total_tokens"] > 0
    assert "usage" not in chunks[-2]


def test_chat_response_includes_modern_message_fields(tmp_path: Path) -> None:
    response = client_for(tmp_path).post(
        "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "Classify response fields"}]},
    )

    message = response.json()["choices"][0]["message"]
    assert message["refusal"] is None
    assert message["annotations"] == []


def test_responses_api_and_retrieval(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    response = client.post(
        "/v1/responses",
        json={"model": "cora-auto", "input": "Classify this support ticket: Reset password response"},
    )

    assert response.status_code == 200
    body = response.json()
    run_id = body["cora"]["run_id"]
    fetched = client.get(f"/v1/responses/{run_id}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == f"resp_{run_id}"


def test_responses_api_propagates_tools_temperature_and_format(tmp_path: Path) -> None:
    response = client_for(tmp_path).post(
        "/v1/responses",
        json={
            "model": "cora-auto",
            "input": "Return the classification as arguments",
            "instructions": "Use the provided function.",
            "temperature": 0.4,
            "text": {"type": "json_object"},
            "tools": [{"type": "function", "function": {"name": "record", "parameters": {"type": "object"}}}],
            "tool_choice": "required",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["output"][0]["type"] == "function_call"
    assert body["output"][0]["name"] == "record"


def test_responses_stream_has_typed_terminal_event(tmp_path: Path) -> None:
    with client_for(tmp_path).stream(
        "POST",
        "/v1/responses",
        json={"model": "cora-auto", "input": "Rewrite this", "stream": True},
    ) as response:
        text = "".join(response.iter_text())

    assert response.status_code == 200
    assert "event: response.created" in text
    assert "event: response.output_text.delta" in text
    assert "event: response.completed" in text
    assert "data: [DONE]" not in text


def test_openai_model_catalog(tmp_path: Path) -> None:
    response = client_for(tmp_path).get("/v1/models")

    assert response.status_code == 200
    assert len(response.json()["data"]) == 3
    assert response.json()["data"][1]["cora"]["supports_tools"] is True
