from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

import httpx
import uvicorn

from .context_optimization import ContextOptimizer


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cora", description="CORA context and inference control plane")
    commands = parser.add_subparsers(dest="command", required=True)
    compress = commands.add_parser("compress", help="Optimize text, JSON, logs, or Python source locally")
    compress.add_argument("value", nargs="?", help="Literal content; stdin is used when omitted")
    compress.add_argument("--file", help="Read content from a local file")
    proxy = commands.add_parser("proxy", help="Run the OpenAI-compatible CORA proxy")
    proxy.add_argument("--host", default="127.0.0.1")
    proxy.add_argument("--port", default=8000, type=int)
    commands.add_parser("doctor", help="Check API health and optimizer behavior")
    commands.add_parser("stats", help="Show API optimizer statistics")
    learn = commands.add_parser("learn", help="Preview or export recommendations from failed runs")
    learn.add_argument("--apply", action="store_true")
    learn.add_argument("--target", choices=["AGENTS.md", "CLAUDE.md", "GEMINI.md"], default="AGENTS.md")
    wrap = commands.add_parser("wrap", help="Launch any OpenAI-compatible command through CORA")
    wrap.add_argument("wrapped_command", nargs=argparse.REMAINDER)
    return parser


def main() -> None:
    args = _parser().parse_args()
    api_base = os.getenv("CORA_API_URL", "http://127.0.0.1:8000/api/v1")
    if args.command == "compress":
        content = (
            open(args.file, encoding="utf-8").read()
            if args.file
            else args.value if args.value is not None
            else sys.stdin.read()
        )
        result = ContextOptimizer().optimize(content, reversible=False)
        print(result.optimized_content)
        print(json.dumps(result.metrics(), indent=2), file=sys.stderr)
        return
    if args.command == "proxy":
        uvicorn.run("app.main:create_app", factory=True, host=args.host, port=args.port)
        return
    if args.command in {"doctor", "stats", "learn"}:
        path = {"doctor": "/health", "stats": "/context/stats", "learn": "/learn"}[args.command]
        response = httpx.get(f"{api_base}{path}", timeout=10)
        response.raise_for_status()
        payload = response.json()
        print(json.dumps(payload, indent=2))
        if args.command == "learn" and args.apply:
            rules = [item["rule"] for item in payload["recommendations"]]
            with open(args.target, "a", encoding="utf-8") as target:
                target.write("\n# CORA learned recommendations\n")
                target.writelines(f"- {rule}\n" for rule in rules)
        return
    if not args.wrapped_command:
        raise SystemExit("cora wrap requires a command after --")
    environment = os.environ.copy()
    environment["OPENAI_BASE_URL"] = api_base.removesuffix("/api/v1") + "/v1"
    raise SystemExit(subprocess.run(args.wrapped_command, env=environment, check=False).returncode)