"""
title: Architect Consultant (Bounded Deep Delegation)
author: hagmonk
description: Delegate focused architectural, schema, math, hardware-verification, or debugging questions to a bounded max-effort target (reasoning_budget_tokens=4096) without polluting chat KV cache.
required_open_webui_version: 0.14.0
version: 1.1.0
"""

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Optional

import anyio
from pydantic import BaseModel, Field

MAX_QUESTION_CHARS = 4000
MAX_EVIDENCE_CHARS = 24000
_workers = anyio.CapacityLimiter(2)


def _extract_choice_text(choice_msg: Any) -> str:
    if not isinstance(choice_msg, dict):
        return ""
    content = choice_msg.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [
            str(item.get("text") or "").strip()
            for item in content
            if isinstance(item, dict) and item.get("type") == "text" and str(item.get("text") or "").strip()
        ]
        return "\n".join(parts).strip()
    return ""


class Tools:
    """Selective deep-reasoning consultation backed by nemochonk-architect (4K thinking cap)."""

    class Valves(BaseModel):
        gateway_base_url: str = Field(
            default="",
            description="OpenAI-compatible /v1 base URL (defaults to OPENAI_API_BASE_URL or http://127.0.0.1:18080/v1).",
        )
        architect_model: str = Field(
            default="nemochonk-architect",
            description="Target model ID (e.g. nemochonk-architect on nemochonk-proxy, or nemochonk-nano).",
        )
        reasoning_budget_tokens: int = Field(
            default=4096,
            description="Explicit thinking token cap so max-effort consultations finish in ~15-30s.",
        )
        timeout_sec: float = Field(default=120.0, description="Request timeout in seconds.")

    def __init__(self):
        self.valves = self.Valves()

    def _consult_sync(self, question: str, evidence: str) -> str:
        base = (
            self.valves.gateway_base_url.strip()
            or (os.environ.get("OPENAI_API_BASE_URL") or "").strip()
            or "http://127.0.0.1:18080/v1"
        ).rstrip("/")
        token = (os.environ.get("OPENAI_API_KEY") or "local").strip()
        prompt = (
            "You are a senior hardware + software architect assisting a fast execution agent.\n"
            "Answer concisely, accurately, and concretely with exact field values, equations, or steps required.\n"
            "Never invent unverified hardware pinouts, specs, citations, or identifiers.\n\n"
            f"<question>\n{question}\n</question>\n\n"
            f"<evidence>\n{evidence}\n</evidence>"
        )
        payload = {
            "model": self.valves.architect_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 1.0,
            "top_p": 1.0,
            "min_p": 0.005,
            "reasoning_effort": "max",
            "reasoning_budget_tokens": self.valves.reasoning_budget_tokens,
            "max_tokens": 16384,
        }
        req = urllib.request.Request(
            f"{base}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=self.valves.timeout_sec) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            return json.dumps({"error": f"HTTP {exc.code}", "detail": detail}, ensure_ascii=False)
        except urllib.error.URLError as exc:
            return json.dumps({"error": f"Unreachable: {exc.reason}"}, ensure_ascii=False)

        dur_ms = int(round((time.monotonic() - t0) * 1000))
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return json.dumps({"error": "Non-JSON response from architect endpoint."}, ensure_ascii=False)

        choices = parsed.get("choices") if isinstance(parsed, dict) else None
        first_msg = choices[0].get("message") if isinstance(choices, list) and choices else None
        answer = _extract_choice_text(first_msg)
        if not answer:
            return json.dumps({"error": "Architect endpoint returned an empty response."}, ensure_ascii=False)
        return json.dumps(
            {
                "target": self.valves.architect_model,
                "duration_ms": dur_ms,
                "recommendation": answer,
            },
            ensure_ascii=False,
        )

    async def consult_architect(
        self,
        question: str,
        evidence: str = "",
        __event_emitter__: Optional[Callable[[dict], Any]] = None,
    ) -> str:
        """
        Delegate a focused architectural, schema-design, math/derivation, hardware-verification, or debugging question to the bounded deep-reasoning architect target (`max` effort, 4096-token thinking cap).

        :param question: Specific technical question, design trade-off, or failure mode to resolve.
        :param evidence: Concise relevant facts, measurements, schema snippets, or error messages (at most 24,000 characters).
        :return: JSON object containing the architect's concrete recommendation.
        """
        clean_q = (question or "").strip() if isinstance(question, str) else ""
        clean_ev = (evidence or "").strip() if isinstance(evidence, str) else ""
        if not clean_q:
            return json.dumps({"error": "question must not be empty."}, ensure_ascii=False)
        if len(clean_q) > MAX_QUESTION_CHARS or len(clean_ev) > MAX_EVIDENCE_CHARS:
            return json.dumps(
                {
                    "error": (
                        f"Input exceeds size budget (question={len(clean_q)}/{MAX_QUESTION_CHARS} chars, "
                        f"evidence={len(clean_ev)}/{MAX_EVIDENCE_CHARS} chars); pass concise facts rather than full files."
                    )
                },
                ensure_ascii=False,
            )

        if __event_emitter__:
            await __event_emitter__(
                {"type": "status", "data": {"description": "Consulting architect (max reasoning, 4K thinking cap)...", "done": False}}
            )

        result = await anyio.to_thread.run_sync(self._consult_sync, clean_q, clean_ev, limiter=_workers)

        if __event_emitter__:
            await __event_emitter__(
                {"type": "status", "data": {"description": "Architect consultation complete", "done": True}}
            )
        return result
