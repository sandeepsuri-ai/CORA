from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, Field

from .schemas import AgentRunRequest, AgentRunResponse, RunConstraints


class ChatMessage(BaseModel):
    role: Literal["system", "developer", "user", "assistant", "tool"]
    content: str | None = None
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)


class ResponseFormat(BaseModel):
    type: Literal["text", "json_object"] = "text"


class FunctionDefinition(BaseModel):
    name: str
    description: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class ChatTool(BaseModel):
    type: Literal["function"] = "function"
    function: FunctionDefinition


class StreamOptions(BaseModel):
    include_usage: bool = False


class ChatCompletionRequest(BaseModel):
    model: str = "cora-auto"
    messages: list[ChatMessage] = Field(min_length=1)
    stream: bool = False
    stream_options: StreamOptions | None = None
    max_tokens: int | None = Field(default=None, ge=1, le=8192)
    temperature: float | None = Field(default=None, ge=0, le=2)
    response_format: ResponseFormat | None = None
    tools: list[ChatTool] = Field(default_factory=list)
    tool_choice: Literal["none", "auto", "required"] | dict[str, Any] | None = None
    cora_quality_threshold: float = Field(default=0.8, ge=0, le=1)
    cora_max_cost_usd: float = Field(default=0.05, gt=0, le=10)
    cora_max_latency_ms: int = Field(default=10_000, gt=0, le=120_000)
    cora_shadow_mode: bool = False
    cora_optimize_context: bool = True
    cora_verbosity: Literal["terse", "balanced", "detailed"] = "balanced"
    cora_reasoning_effort: Literal["low", "medium", "high", "auto"] = "auto"


class ResponsesRequest(BaseModel):
    model: str = "cora-auto"
    input: str | list[ChatMessage]
    stream: bool = False
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)
    temperature: float | None = Field(default=None, ge=0, le=2)
    instructions: str | None = Field(default=None, max_length=20_000)
    text: ResponseFormat | None = None
    tools: list[ChatTool] = Field(default_factory=list)
    tool_choice: Literal["none", "auto", "required"] | dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


def strategy_for_model(model: str) -> str:
    normalized = model.lower()
    mapping = {
        "cora": "cora",
        "cora-auto": "cora",
        "small": "small_only",
        "mock-small": "small_only",
        "medium": "medium_only",
        "mock-medium": "medium_only",
        "large": "large_only",
        "mock-large": "large_only",
    }
    if normalized not in mapping:
        raise ValueError(f"Unsupported model '{model}'. Use cora-auto, small, medium, or large.")
    return mapping[normalized]


def to_agent_request(request: ChatCompletionRequest) -> AgentRunRequest:
    user_messages = [message.content for message in request.messages if message.role == "user" and message.content]
    if not user_messages:
        raise ValueError("At least one user message with content is required.")
    context_messages = [
        _context_message(message)
        for message in request.messages[:-1]
        if message.content or message.tool_calls
    ]
    context_segments = [
        {
            "segment_id": f"message-{index}",
            "content": _context_message(message),
            "role": message.role,
            "content_type": "tool" if message.role == "tool" else "text",
            "source": message.name,
            "tool_name": message.name or ("tool" if message.role == "tool" else None),
            "cache_frozen": message.role in {"system", "developer"},
            "metadata": {"tool_call_id": message.tool_call_id} if message.tool_call_id else {},
        }
        for index, message in enumerate(request.messages[:-1])
        if message.content or message.tool_calls
    ]
    output_format = "json" if request.response_format and request.response_format.type == "json_object" else "text"
    requires_tools = bool(request.tools and request.tool_choice not in {None, "none", "auto"})
    resumed_after_tool = len(request.messages) > 1 and request.messages[-2].role == "tool"
    reasoning_effort = (
        "low" if request.cora_reasoning_effort == "auto" and resumed_after_tool
        else "medium" if request.cora_reasoning_effort == "auto"
        else request.cora_reasoning_effort
    )
    return AgentRunRequest(
        prompt=user_messages[-1],
        context="\n".join(context_messages) or None,
        context_segments=context_segments,
        route_strategy=strategy_for_model(request.model),
        optimize_context=request.cora_optimize_context,
        constraints=RunConstraints(
            quality_threshold=request.cora_quality_threshold,
            max_cost_usd=request.cora_max_cost_usd,
            max_latency_ms=request.cora_max_latency_ms,
            output_format=output_format,
            requires_tools=requires_tools,
            verbosity=request.cora_verbosity,
            reasoning_effort=reasoning_effort,
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
        ),
    )


def _context_message(message: ChatMessage) -> str:
    if message.content:
        return f"{message.role}: {message.content}"
    return f"{message.role}: {json.dumps(message.tool_calls, separators=(',', ':'))}"


def _answer_text(answer: Any) -> str:
    return answer if isinstance(answer, str) else json.dumps(answer, separators=(",", ":"))


def chat_response(
    run: AgentRunResponse,
    requested_model: str,
    tools: list[ChatTool] | None = None,
    tool_choice: str | dict[str, Any] | None = None,
    shadow: dict[str, Any] | None = None,
) -> dict[str, Any]:
    created = int(time.time())
    selected_model = run.attempts[-1].model_id if run.attempts else "cache"
    finish_reason = "stop" if run.status == "COMPLETED" else "content_filter"
    message: dict[str, Any] = {
        "role": "assistant",
        "content": _answer_text(run.answer) if run.answer is not None else None,
        "refusal": None,
        "annotations": [],
    }
    if tools and tool_choice not in {None, "none", "auto"} and run.status == "COMPLETED":
        selected_tool = tools[0]
        if isinstance(tool_choice, dict):
            requested_name = tool_choice.get("function", {}).get("name")
            selected_tool = next((tool for tool in tools if tool.function.name == requested_name), selected_tool)
        message["content"] = None
        message["tool_calls"] = [
            {
                "id": f"call_{run.run_id.replace('-', '')[:20]}",
                "type": "function",
                "function": {
                    "name": selected_tool.function.name,
                    "arguments": _answer_text(run.answer),
                },
            }
        ]
        finish_reason = "tool_calls"
    return {
        "id": f"chatcmpl-{run.run_id}",
        "object": "chat.completion",
        "created": created,
        "model": selected_model,
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
        "usage": {
            "prompt_tokens": run.total_input_tokens,
            "completion_tokens": run.total_output_tokens,
            "total_tokens": run.total_input_tokens + run.total_output_tokens,
        },
        "cora": {
            "run_id": run.run_id,
            "requested_model": requested_model,
            "status": run.status,
            "quality_score": run.quality_score,
            "estimated_cost_usd": run.estimated_cost_usd,
            "cache_hit": run.cache_hit,
            "attempts": [attempt.model_id for attempt in run.attempts],
            "baseline_comparison": run.baseline_comparison.model_dump(mode="json") if run.baseline_comparison else None,
            "trace": [event.model_dump(mode="json") for event in run.trace],
            "shadow": shadow,
            "demo_data": run.demo_data,
            "context_optimization": run.context_optimization.model_dump(mode="json") if run.context_optimization else None,
            "output_shaping": run.output_shaping.model_dump(mode="json") if run.output_shaping else None,
        },
    }


def stream_chat_response(
    response: dict[str, Any], *, include_usage: bool = False
) -> Iterator[str]:
    choice = response["choices"][0]
    message = choice["message"]
    base = {
        "id": response["id"],
        "object": "chat.completion.chunk",
        "created": response["created"],
        "model": response["model"],
    }
    yield f"data: {json.dumps(base | {'choices': [{'index': 0, 'delta': {'role': 'assistant'}, 'finish_reason': None}]})}\n\n"
    if message.get("tool_calls"):
        yield f"data: {json.dumps(base | {'choices': [{'index': 0, 'delta': {'tool_calls': message['tool_calls']}, 'finish_reason': None}]})}\n\n"
    else:
        content = message.get("content") or ""
        for part in content.splitlines(keepends=True) or [content]:
            yield f"data: {json.dumps(base | {'choices': [{'index': 0, 'delta': {'content': part}, 'finish_reason': None}]})}\n\n"
    final = base | {
        "choices": [{"index": 0, "delta": {}, "finish_reason": choice["finish_reason"]}],
        "cora": response["cora"],
    }
    yield f"data: {json.dumps(final)}\n\n"
    if include_usage:
        usage = base | {"choices": [], "usage": response["usage"]}
        yield f"data: {json.dumps(usage)}\n\n"
    yield "data: [DONE]\n\n"


def responses_api_response(
    run: AgentRunResponse,
    tools: list[ChatTool] | None = None,
    tool_choice: Literal["none", "auto", "required"] | dict[str, Any] | None = None,
) -> dict[str, Any]:
    text = _answer_text(run.answer) if run.answer is not None else ""
    output: list[dict[str, Any]]
    if tools and tool_choice not in {None, "none", "auto"} and run.status == "COMPLETED":
        selected_tool = tools[0]
        if isinstance(tool_choice, dict):
            requested_name = tool_choice.get("function", {}).get("name")
            selected_tool = next(
                (tool for tool in tools if tool.function.name == requested_name),
                selected_tool,
            )
        output = [
            {
                "id": f"fc_{run.run_id}",
                "type": "function_call",
                "status": "completed",
                "call_id": f"call_{run.run_id.replace('-', '')[:20]}",
                "name": selected_tool.function.name,
                "arguments": text,
            }
        ]
    else:
        output = [
            {
                "id": f"msg_{run.run_id}",
                "type": "message",
                "status": "completed" if run.status == "COMPLETED" else "incomplete",
                "role": "assistant",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            }
        ]
    return {
        "id": f"resp_{run.run_id}",
        "object": "response",
        "created_at": int(time.time()),
        "status": "completed" if run.status == "COMPLETED" else "failed",
        "model": run.attempts[-1].model_id if run.attempts else "cache",
        "output": output,
        "usage": {
            "input_tokens": run.total_input_tokens,
            "output_tokens": run.total_output_tokens,
            "total_tokens": run.total_input_tokens + run.total_output_tokens,
        },
        "cora": {
            "run_id": run.run_id,
            "quality_score": run.quality_score,
            "estimated_cost_usd": run.estimated_cost_usd,
            "cache_hit": run.cache_hit,
            "demo_data": run.demo_data,
            "context_optimization": run.context_optimization.model_dump(mode="json") if run.context_optimization else None,
            "output_shaping": run.output_shaping.model_dump(mode="json") if run.output_shaping else None,
        },
    }


def stream_responses_api(response: dict[str, Any]) -> Iterator[str]:
    sequence = 0

    def event(event_type: str, **payload: Any) -> str:
        nonlocal sequence
        body = {"type": event_type, "sequence_number": sequence, **payload}
        sequence += 1
        return f"event: {event_type}\ndata: {json.dumps(body)}\n\n"

    pending = {**response, "status": "in_progress", "output": []}
    yield event("response.created", response=pending)
    output = response["output"][0]
    yield event(
        "response.output_item.added",
        output_index=0,
        item={**output, "status": "in_progress"},
    )
    if output["type"] == "message":
        text = output["content"][0]["text"]
        part = {"type": "output_text", "text": "", "annotations": []}
        yield event(
            "response.content_part.added",
            item_id=output["id"],
            output_index=0,
            content_index=0,
            part=part,
        )
        for delta in text.splitlines(keepends=True) or [text]:
            yield event(
                "response.output_text.delta",
                item_id=output["id"],
                output_index=0,
                content_index=0,
                delta=delta,
            )
        yield event(
            "response.output_text.done",
            item_id=output["id"],
            output_index=0,
            content_index=0,
            text=text,
        )
        yield event(
            "response.content_part.done",
            item_id=output["id"],
            output_index=0,
            content_index=0,
            part=output["content"][0],
        )
    yield event("response.output_item.done", output_index=0, item=output)
    terminal = "response.completed" if response["status"] == "completed" else "response.failed"
    yield event(terminal, response=response)
