"""Dual-mode local OpenAI + Anthropic wire proxy and telemetry recorder."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .anthropic_bridge import (
    anthropic_to_openai_request,
    openai_to_anthropic_response,
)
from .contracts import (
    ModelContract,
    compute_prompt_head_hash,
    normalize_openai_chat_request,
)

MAX_REQUEST_BYTES = 32 * 1024 * 1024  # 32 MiB explicit ceiling (multimodal images)


@dataclass
class ProxyConfig:
    upstream_base_url: str
    upstream_model: str = "nemochonk-nano"
    contract_model_id: str = "nemochonk-nano"
    mode: str = "optimized"  # "passthrough-telemetry" | "optimized"
    upstream_api_key: str = ""
    log_jsonl_path: Path | None = None
    run_id: str = ""
    harness_label: str = ""
    upstream_timeout_sec: int = 1800


@dataclass
class TelemetryLedger:
    lock: threading.Lock = field(default_factory=threading.Lock)
    requests_total: int = 0
    errors_total: int = 0
    prompt_tokens_total: int = 0
    cached_tokens_total: int = 0
    completion_tokens_total: int = 0
    reasoning_tokens_total: int = 0
    harmony_detections_total: int = 0
    prompt_head_changes_total: int = 0
    last_prompt_head_hash: str = ""
    log_path: Path | None = None

    def record(self, event: dict[str, Any], contract: ModelContract) -> None:
        head_hash = str(event.get("prompt_head_hash") or "")
        with self.lock:
            self.requests_total += 1
            if event.get("error"):
                self.errors_total += 1
            self.prompt_tokens_total += int(event.get("prompt_tokens") or 0)
            self.cached_tokens_total += int(event.get("cached_tokens") or 0)
            self.completion_tokens_total += int(event.get("completion_tokens") or 0)
            self.reasoning_tokens_total += int(event.get("reasoning_tokens") or 0)
            if event.get("response_has_harmony"):
                self.harmony_detections_total += 1
            head_changed = bool(
                self.last_prompt_head_hash
                and head_hash
                and head_hash != self.last_prompt_head_hash
            )
            if head_changed:
                self.prompt_head_changes_total += 1
            if head_hash:
                self.last_prompt_head_hash = head_hash
            event["prompt_head_changed"] = head_changed
            event["turn_seq"] = self.requests_total

            if self.log_path is not None:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                with self.log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(event, ensure_ascii=False) + "\n")

    def summary(self) -> dict[str, Any]:
        with self.lock:
            cache_ratio = (
                round(self.cached_tokens_total / self.prompt_tokens_total, 4)
                if self.prompt_tokens_total > 0
                else 0.0
            )
            return {
                "requests_total": self.requests_total,
                "errors_total": self.errors_total,
                "prompt_tokens_total": self.prompt_tokens_total,
                "cached_tokens_total": self.cached_tokens_total,
                "kv_cache_hit_ratio": cache_ratio,
                "completion_tokens_total": self.completion_tokens_total,
                "reasoning_tokens_total": self.reasoning_tokens_total,
                "harmony_detections_total": self.harmony_detections_total,
                "prompt_head_changes_total": self.prompt_head_changes_total,
            }


class NemoChonkProxyServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        config: ProxyConfig,
        contract: ModelContract | None = None,
    ):
        self.proxy_config = config
        self.contract = contract or ModelContract.load(config.contract_model_id)
        self.ledger = TelemetryLedger(log_path=config.log_jsonl_path)
        super().__init__(server_address, _ProxyHandler)

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class _ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Suppress noisy per-line stderr access logs during headless eval runs
        return

    @property
    def srv(self) -> NemoChonkProxyServer:
        return self.server  # type: ignore[return-value]

    def _send_json(self, status: int, obj: dict[str, Any]) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_bounded_json(self) -> dict[str, Any] | None:
        raw_len = self.headers.get("Content-Length")
        if not raw_len:
            self._send_json(400, {"error": {"message": "Missing Content-Length", "type": "invalid_request"}})
            return None
        length = int(raw_len)
        if length > MAX_REQUEST_BYTES:
            self._send_json(
                413,
                {
                    "error": {
                        "message": f"Request body ({length} bytes) exceeds {MAX_REQUEST_BYTES} byte limit",
                        "type": "payload_too_large",
                    }
                },
            )
            return None
        body_bytes = self.rfile.read(length)
        try:
            parsed = json.loads(body_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": {"message": f"Invalid JSON: {exc}", "type": "invalid_request"}})
            return None
        if not isinstance(parsed, dict):
            self._send_json(400, {"error": {"message": "JSON root must be an object", "type": "invalid_request"}})
            return None
        return parsed

    def _upstream_headers(self, accept: str = "application/json") -> dict[str, str]:
        cfg = self.srv.proxy_config
        auth = (cfg.upstream_api_key or os.environ.get("UPSTREAM_OPENAI_API_KEY") or "").strip()
        inbound_auth = (self.headers.get("Authorization") or "").strip()
        hdrs = {
            "Content-Type": "application/json",
            "Accept": accept,
        }
        placeholders = {"", "local", "dummy", "local-nemochonk", "Bearer", "Bearer local", "Bearer dummy", "Bearer local-nemochonk"}
        if auth and auth not in placeholders:
            hdrs["Authorization"] = f"Bearer {auth}"
        elif inbound_auth and inbound_auth not in placeholders:
            hdrs["Authorization"] = inbound_auth
        return hdrs

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        cfg = self.srv.proxy_config
        contract = self.srv.contract

        if path == "/healthz":
            self._send_json(
                200,
                {
                    "ok": True,
                    "mode": cfg.mode,
                    "contract_model_id": contract.model_id,
                    "upstream_model": cfg.upstream_model,
                },
            )
            return

        if path == "/v1/telemetry/summary":
            self._send_json(200, {"mode": cfg.mode, **self.srv.ledger.summary()})
            return

        if path == "/v1/models":
            models = [
                {"id": cfg.upstream_model, "object": "model", "owned_by": "local"},
            ]
            for vid, vmeta in contract.virtual_targets.items():
                models.append(
                    {
                        "id": vid,
                        "object": "model",
                        "owned_by": "nemochonk-proxy",
                        "description": vmeta.get("description", ""),
                    }
                )
            self._send_json(200, {"object": "list", "data": models})
            return

        self._send_json(404, {"error": {"message": f"Unknown route {path}", "type": "not_found"}})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/v1/chat/completions":
            self._handle_openai_chat()
        elif path == "/v1/messages":
            self._handle_anthropic_messages()
        else:
            self._send_json(404, {"error": {"message": f"Unsupported POST route {path}", "type": "not_found"}})

    def _forward_chat_non_streaming(
        self, payload: dict[str, Any]
    ) -> tuple[int, dict[str, Any] | None, str | None, float]:
        cfg = self.srv.proxy_config
        url = cfg.upstream_base_url.rstrip("/") + "/chat/completions"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=self._upstream_headers("application/json"),
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=cfg.upstream_timeout_sec) as resp:
                raw_bytes = resp.read()
                dt = time.perf_counter() - t0
                return resp.status, json.loads(raw_bytes.decode("utf-8")), None, dt
        except urllib.error.HTTPError as exc:
            err_text = exc.read().decode("utf-8", errors="replace")
            return exc.code, None, err_text, time.perf_counter() - t0
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            return 502, None, f"{type(exc).__name__}: {exc}", time.perf_counter() - t0

    def _handle_openai_chat(self) -> None:
        body = self._read_bounded_json()
        if body is None:
            return
        cfg = self.srv.proxy_config
        contract = self.srv.contract
        requested_model = str(body.get("model") or "")

        norm_body, action = normalize_openai_chat_request(
            body, contract, cfg.upstream_model, mode=cfg.mode
        )
        head_hash = compute_prompt_head_hash(norm_body)
        is_stream = bool(norm_body.get("stream", False))

        if is_stream:
            stream_opts = dict(norm_body.get("stream_options") or {})
            stream_opts["include_usage"] = True
            norm_body = {**norm_body, "stream_options": stream_opts}
            self._stream_openai_chat(requested_model, norm_body, action.applied, head_hash)
            return

        status, resp_obj, err_text, dt = self._forward_chat_non_streaming(norm_body)
        if resp_obj is None:
            self.srv.ledger.record(
                {
                    "ts": time.time(),
                    "run_id": cfg.run_id,
                    "harness": cfg.harness_label,
                    "endpoint": "/v1/chat/completions",
                    "mode": cfg.mode,
                    "requested_model": requested_model,
                    "sent_model": norm_body.get("model"),
                    "applied": action.applied,
                    "prompt_head_hash": head_hash,
                    "status": status,
                    "error": (err_text or "")[:600],
                    "total_ms": round(dt * 1000, 2),
                },
                contract,
            )
            err_json: Any = None
            if err_text and err_text.lstrip().startswith("{"):
                try:
                    err_json = json.loads(err_text)
                except json.JSONDecodeError:
                    err_json = None
            if isinstance(err_json, dict):
                self._send_json(status, err_json)
                return
            self._send_json(status, {"error": {"message": err_text or "Upstream error", "type": "upstream_error"}})
            return

        choice = (resp_obj.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        usage = resp_obj.get("usage") or {}
        reasoning_text = str(msg.get("reasoning_content") or msg.get("reasoning") or "")
        content_text = str(msg.get("content") or "")
        has_harmony = contract.contains_harmony(reasoning_text) or contract.contains_harmony(content_text)
        comp_tok = int(usage.get("completion_tokens") or 0)
        reas_tok = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)

        self.srv.ledger.record(
            {
                "ts": time.time(),
                "run_id": cfg.run_id,
                "harness": cfg.harness_label,
                "endpoint": "/v1/chat/completions",
                "mode": cfg.mode,
                "stream": False,
                "requested_model": requested_model,
                "sent_model": norm_body.get("model"),
                "sent_reasoning_effort": norm_body.get("reasoning_effort"),
                "sent_reasoning_budget_tokens": norm_body.get("reasoning_budget_tokens"),
                "sent_min_p": norm_body.get("min_p"),
                "applied": action.applied,
                "prompt_head_hash": head_hash,
                "status": status,
                "finish_reason": choice.get("finish_reason"),
                "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                "cached_tokens": int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0),
                "completion_tokens": comp_tok,
                "reasoning_tokens": reas_tok,
                "tool_calls_count": len(msg.get("tool_calls") or []),
                "response_has_harmony": has_harmony,
                "total_ms": round(dt * 1000, 2),
                "decode_tok_s": round(comp_tok / max(0.001, dt), 2) if comp_tok else 0.0,
            },
            contract,
        )
        self._send_json(status, resp_obj)

    def _stream_openai_chat(
        self,
        requested_model: str,
        norm_body: dict[str, Any],
        applied: list[str],
        head_hash: str,
    ) -> None:
        cfg = self.srv.proxy_config
        contract = self.srv.contract
        url = cfg.upstream_base_url.rstrip("/") + "/chat/completions"
        req = urllib.request.Request(
            url,
            data=json.dumps(norm_body, ensure_ascii=False).encode("utf-8"),
            headers=self._upstream_headers("text/event-stream"),
            method="POST",
        )
        t0 = time.perf_counter()
        ttft: float | None = None
        usage: dict[str, Any] = {}
        finish_reason: str | None = None
        reasoning_buf: list[str] = []
        content_buf: list[str] = []
        tool_indices: set[int] = set()

        try:
            resp = urllib.request.urlopen(req, timeout=cfg.upstream_timeout_sec)
        except urllib.error.HTTPError as exc:
            err_text = exc.read().decode("utf-8", errors="replace")
            self.srv.ledger.record(
                {
                    "ts": time.time(),
                    "run_id": cfg.run_id,
                    "harness": cfg.harness_label,
                    "endpoint": "/v1/chat/completions",
                    "mode": cfg.mode,
                    "stream": True,
                    "requested_model": requested_model,
                    "applied": applied,
                    "prompt_head_hash": head_hash,
                    "status": exc.code,
                    "error": err_text[:600],
                    "total_ms": round((time.perf_counter() - t0) * 1000, 2),
                },
                contract,
            )
            self._send_json(exc.code, {"error": {"message": err_text, "type": "upstream_error"}})
            return
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            err_text = f"{type(exc).__name__}: {exc}"
            self.srv.ledger.record(
                {
                    "ts": time.time(),
                    "run_id": cfg.run_id,
                    "harness": cfg.harness_label,
                    "endpoint": "/v1/chat/completions",
                    "mode": cfg.mode,
                    "stream": True,
                    "requested_model": requested_model,
                    "applied": applied,
                    "prompt_head_hash": head_hash,
                    "status": 502,
                    "error": err_text[:600],
                    "total_ms": round((time.perf_counter() - t0) * 1000, 2),
                },
                contract,
            )
            self._send_json(502, {"error": {"message": err_text, "type": "upstream_error"}})
            return

        with resp:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

            for raw_line in resp:
                try:
                    self.wfile.write(raw_line)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    break
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    continue
                try:
                    ev = json.loads(data_str)
                except json.JSONDecodeError:
                    ev = None
                if not isinstance(ev, dict):
                    continue
                if isinstance(ev.get("usage"), dict) and ev["usage"]:
                    usage = ev["usage"]
                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    r = d.get("reasoning_content") or d.get("reasoning") or ""
                    c = d.get("content") or ""
                    tcs = d.get("tool_calls") or []
                    if (r or c or tcs) and ttft is None:
                        ttft = time.perf_counter() - t0
                    if r:
                        reasoning_buf.append(r)
                    if c:
                        content_buf.append(c)
                    for tc in tcs:
                        if isinstance(tc, dict):
                            tool_indices.add(int(tc.get("index", 0)))
                    if ch.get("finish_reason"):
                        finish_reason = ch["finish_reason"]

        total_dt = time.perf_counter() - t0
        comp_tok = int(usage.get("completion_tokens") or 0)
        reas_tok = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        decode_dt = max(0.001, total_dt - (ttft or 0.0))
        has_harmony = contract.contains_harmony("".join(reasoning_buf)) or contract.contains_harmony(
            "".join(content_buf)
        )
        self.srv.ledger.record(
            {
                "ts": time.time(),
                "run_id": cfg.run_id,
                "harness": cfg.harness_label,
                "endpoint": "/v1/chat/completions",
                "mode": cfg.mode,
                "stream": True,
                "requested_model": requested_model,
                "sent_model": norm_body.get("model"),
                "sent_reasoning_effort": norm_body.get("reasoning_effort"),
                "sent_reasoning_budget_tokens": norm_body.get("reasoning_budget_tokens"),
                "sent_min_p": norm_body.get("min_p"),
                "applied": applied,
                "prompt_head_hash": head_hash,
                "status": 200,
                "finish_reason": finish_reason,
                "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                "cached_tokens": int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0),
                "completion_tokens": comp_tok,
                "reasoning_tokens": reas_tok,
                "tool_calls_count": len(tool_indices),
                "response_has_harmony": has_harmony,
                "ttft_ms": round((ttft or total_dt) * 1000, 2),
                "total_ms": round(total_dt * 1000, 2),
                "decode_tok_s": round(max(0, comp_tok - 1) / decode_dt, 2) if comp_tok > 1 else 0.0,
            },
            contract,
        )

    def _handle_anthropic_messages(self) -> None:
        anth_body = self._read_bounded_json()
        if anth_body is None:
            return
        cfg = self.srv.proxy_config
        contract = self.srv.contract
        requested_model = str(anth_body.get("model") or "claude-sonnet")
        wants_stream = bool(anth_body.get("stream", False))

        try:
            oa_req = anthropic_to_openai_request(
                anth_body, contract, cfg.upstream_model, mode=cfg.mode
            )
        except ValueError as exc:
            self._send_json(400, {"type": "error", "error": {"type": "invalid_request_error", "message": str(exc)}})
            return

        oa_req["stream"] = wants_stream
        norm_body, action = normalize_openai_chat_request(
            oa_req, contract, cfg.upstream_model, mode=cfg.mode
        )
        head_hash = compute_prompt_head_hash(norm_body)

        if wants_stream:
            stream_opts = dict(norm_body.get("stream_options") or {})
            stream_opts["include_usage"] = True
            norm_body = {**norm_body, "stream_options": stream_opts}
            self._stream_anthropic_messages(requested_model, norm_body, action.applied, head_hash)
            return

        status, resp_obj, err_text, dt = self._forward_chat_non_streaming(norm_body)

        if resp_obj is None:
            self.srv.ledger.record(
                {
                    "ts": time.time(),
                    "run_id": cfg.run_id,
                    "harness": cfg.harness_label,
                    "endpoint": "/v1/messages",
                    "mode": cfg.mode,
                    "requested_model": requested_model,
                    "applied": action.applied,
                    "prompt_head_hash": head_hash,
                    "status": status,
                    "error": (err_text or "")[:600],
                    "total_ms": round(dt * 1000, 2),
                },
                contract,
            )
            self._send_json(
                status,
                {"type": "error", "error": {"type": "api_error", "message": err_text or "Upstream error"}},
            )
            return

        choice = (resp_obj.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        usage = resp_obj.get("usage") or {}
        reasoning_text = str(msg.get("reasoning_content") or msg.get("reasoning") or "")
        content_text = str(msg.get("content") or "")
        has_harmony = contract.contains_harmony(reasoning_text) or contract.contains_harmony(content_text)
        comp_tok = int(usage.get("completion_tokens") or 0)
        reas_tok = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)

        self.srv.ledger.record(
            {
                "ts": time.time(),
                "run_id": cfg.run_id,
                "harness": cfg.harness_label,
                "endpoint": "/v1/messages",
                "mode": cfg.mode,
                "stream": wants_stream,
                "requested_model": requested_model,
                "sent_model": norm_body.get("model"),
                "sent_reasoning_effort": norm_body.get("reasoning_effort"),
                "sent_reasoning_budget_tokens": norm_body.get("reasoning_budget_tokens"),
                "sent_min_p": norm_body.get("min_p"),
                "applied": action.applied,
                "prompt_head_hash": head_hash,
                "status": status,
                "finish_reason": choice.get("finish_reason"),
                "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                "cached_tokens": int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0),
                "completion_tokens": comp_tok,
                "reasoning_tokens": reas_tok,
                "tool_calls_count": len(msg.get("tool_calls") or []),
                "response_has_harmony": has_harmony,
                "total_ms": round(dt * 1000, 2),
                "decode_tok_s": round(comp_tok / max(0.001, dt), 2) if comp_tok else 0.0,
            },
            contract,
        )

        anth_msg = openai_to_anthropic_response(resp_obj, requested_model)
        self._send_json(200, anth_msg)

    def _stream_anthropic_messages(
        self,
        requested_model: str,
        norm_body: dict[str, Any],
        applied: list[str],
        head_hash: str,
    ) -> None:
        cfg = self.srv.proxy_config
        contract = self.srv.contract
        url = cfg.upstream_base_url.rstrip("/") + "/chat/completions"
        req = urllib.request.Request(
            url,
            data=json.dumps(norm_body, ensure_ascii=False).encode("utf-8"),
            headers=self._upstream_headers("text/event-stream"),
            method="POST",
        )
        t0 = time.perf_counter()
        ttft: float | None = None
        usage: dict[str, Any] = {}
        finish_reason: str | None = None
        reasoning_buf: list[str] = []
        content_buf: list[str] = []
        client_disconnected = False

        try:
            resp = urllib.request.urlopen(req, timeout=cfg.upstream_timeout_sec)
        except urllib.error.HTTPError as exc:
            err_text = exc.read().decode("utf-8", errors="replace")
            self.srv.ledger.record(
                {
                    "ts": time.time(),
                    "run_id": cfg.run_id,
                    "harness": cfg.harness_label,
                    "endpoint": "/v1/messages",
                    "mode": cfg.mode,
                    "stream": True,
                    "requested_model": requested_model,
                    "applied": applied,
                    "prompt_head_hash": head_hash,
                    "status": exc.code,
                    "error": err_text[:600],
                    "total_ms": round((time.perf_counter() - t0) * 1000, 2),
                },
                contract,
            )
            self._send_json(exc.code, {"type": "error", "error": {"type": "api_error", "message": err_text}})
            return
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            err_text = f"{type(exc).__name__}: {exc}"
            self.srv.ledger.record(
                {
                    "ts": time.time(),
                    "run_id": cfg.run_id,
                    "harness": cfg.harness_label,
                    "endpoint": "/v1/messages",
                    "mode": cfg.mode,
                    "stream": True,
                    "requested_model": requested_model,
                    "applied": applied,
                    "prompt_head_hash": head_hash,
                    "status": 502,
                    "error": err_text[:600],
                    "total_ms": round((time.perf_counter() - t0) * 1000, 2),
                },
                contract,
            )
            self._send_json(502, {"type": "error", "error": {"type": "api_error", "message": err_text}})
            return

        def send_sse(event_name: str, payload: dict[str, Any]) -> bool:
            nonlocal client_disconnected
            if client_disconnected:
                return False
            chunk = f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
                return True
            except (BrokenPipeError, ConnectionResetError):
                client_disconnected = True
                return False

        msg_id = f"msg_{uuid.uuid4().hex[:20]}"
        next_block_idx = 0
        open_idx: int | None = None
        open_kind: str | None = None
        open_tool_oa_idx: int | None = None
        open_tool_emitted_json = False
        tool_seen: set[int] = set()

        def close_open_block() -> None:
            nonlocal open_idx, open_kind, open_tool_oa_idx, open_tool_emitted_json
            if open_idx is None:
                return
            if open_kind == "thinking":
                send_sse(
                    "content_block_delta",
                    {
                        "type": "content_block_delta",
                        "index": open_idx,
                        "delta": {"type": "signature_delta", "signature": "nemochonk-reasoning"},
                    },
                )
            elif open_kind == "tool_use" and not open_tool_emitted_json:
                send_sse(
                    "content_block_delta",
                    {
                        "type": "content_block_delta",
                        "index": open_idx,
                        "delta": {"type": "input_json_delta", "partial_json": "{}"},
                    },
                )
            send_sse("content_block_stop", {"type": "content_block_stop", "index": open_idx})
            open_idx = None
            open_kind = None
            open_tool_oa_idx = None
            open_tool_emitted_json = False

        with resp:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

            send_sse(
                "message_start",
                {
                    "type": "message_start",
                    "message": {
                        "id": msg_id,
                        "type": "message",
                        "role": "assistant",
                        "model": requested_model,
                        "content": [],
                        "stop_reason": None,
                        "stop_sequence": None,
                        "usage": {
                            "input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "cache_creation_input_tokens": 0,
                            "output_tokens": 0,
                        },
                    },
                },
            )

            for raw_line in resp:
                if client_disconnected:
                    break
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    continue
                try:
                    ev = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                if not isinstance(ev, dict):
                    continue
                if isinstance(ev.get("usage"), dict) and ev["usage"]:
                    usage = ev["usage"]

                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    r = d.get("reasoning_content") or d.get("reasoning") or ""
                    c = d.get("content") or ""
                    tcs = d.get("tool_calls") or []
                    if (r or c or tcs) and ttft is None:
                        ttft = time.perf_counter() - t0

                    if r:
                        reasoning_buf.append(r)
                        if open_kind != "thinking":
                            close_open_block()
                            open_idx = next_block_idx
                            next_block_idx += 1
                            open_kind = "thinking"
                            send_sse(
                                "content_block_start",
                                {
                                    "type": "content_block_start",
                                    "index": open_idx,
                                    "content_block": {"type": "thinking", "thinking": ""},
                                },
                            )
                        send_sse(
                            "content_block_delta",
                            {
                                "type": "content_block_delta",
                                "index": open_idx,
                                "delta": {"type": "thinking_delta", "thinking": r},
                            },
                        )

                    if c:
                        content_buf.append(c)
                        if open_kind != "text":
                            close_open_block()
                            open_idx = next_block_idx
                            next_block_idx += 1
                            open_kind = "text"
                            send_sse(
                                "content_block_start",
                                {
                                    "type": "content_block_start",
                                    "index": open_idx,
                                    "content_block": {"type": "text", "text": ""},
                                },
                            )
                        send_sse(
                            "content_block_delta",
                            {
                                "type": "content_block_delta",
                                "index": open_idx,
                                "delta": {"type": "text_delta", "text": c},
                            },
                        )

                    for tc in tcs:
                        if not isinstance(tc, dict):
                            continue
                        oa_idx = int(tc.get("index", 0))
                        tool_seen.add(oa_idx)
                        fn = tc.get("function") or {}
                        fn_name = fn.get("name")
                        fn_args = fn.get("arguments")
                        if open_kind != "tool_use" or open_tool_oa_idx != oa_idx:
                            close_open_block()
                            open_idx = next_block_idx
                            next_block_idx += 1
                            open_kind = "tool_use"
                            open_tool_oa_idx = oa_idx
                            open_tool_emitted_json = False
                            send_sse(
                                "content_block_start",
                                {
                                    "type": "content_block_start",
                                    "index": open_idx,
                                    "content_block": {
                                        "type": "tool_use",
                                        "id": tc.get("id") or f"toolu_{uuid.uuid4().hex[:16]}",
                                        "name": fn_name or "",
                                        "input": {},
                                    },
                                },
                            )
                        if isinstance(fn_args, str) and fn_args:
                            open_tool_emitted_json = True
                            send_sse(
                                "content_block_delta",
                                {
                                    "type": "content_block_delta",
                                    "index": open_idx,
                                    "delta": {"type": "input_json_delta", "partial_json": fn_args},
                                },
                            )

                    if ch.get("finish_reason"):
                        finish_reason = ch["finish_reason"]

            if next_block_idx == 0 and not client_disconnected:
                send_sse(
                    "content_block_start",
                    {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
                )
                send_sse("content_block_stop", {"type": "content_block_stop", "index": 0})
            else:
                close_open_block()

            stop_map = {"stop": "end_turn", "length": "max_tokens", "tool_calls": "tool_use"}
            stop_reason = stop_map.get(str(finish_reason or ""), "tool_use" if tool_seen else "end_turn")
            comp_tok = int(usage.get("completion_tokens") or 0)
            prompt_tok = int(usage.get("prompt_tokens") or 0)
            cached_tok = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)

            send_sse(
                "message_delta",
                {
                    "type": "message_delta",
                    "delta": {"stop_reason": stop_reason, "stop_sequence": None},
                    "usage": {
                        "input_tokens": max(0, prompt_tok - cached_tok),
                        "cache_read_input_tokens": cached_tok,
                        "output_tokens": comp_tok,
                    },
                },
            )
            send_sse("message_stop", {"type": "message_stop"})

        total_dt = time.perf_counter() - t0
        reas_tok = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        decode_dt = max(0.001, total_dt - (ttft or 0.0))
        has_harmony = contract.contains_harmony("".join(reasoning_buf)) or contract.contains_harmony(
            "".join(content_buf)
        )
        self.srv.ledger.record(
            {
                "ts": time.time(),
                "run_id": cfg.run_id,
                "harness": cfg.harness_label,
                "endpoint": "/v1/messages",
                "mode": cfg.mode,
                "stream": True,
                "requested_model": requested_model,
                "sent_model": norm_body.get("model"),
                "sent_reasoning_effort": norm_body.get("reasoning_effort"),
                "sent_reasoning_budget_tokens": norm_body.get("reasoning_budget_tokens"),
                "sent_min_p": norm_body.get("min_p"),
                "applied": applied,
                "prompt_head_hash": head_hash,
                "status": 499 if client_disconnected else 200,
                "finish_reason": finish_reason,
                "prompt_tokens": prompt_tok,
                "cached_tokens": cached_tok,
                "completion_tokens": comp_tok,
                "reasoning_tokens": reas_tok,
                "tool_calls_count": len(tool_seen),
                "response_has_harmony": has_harmony,
                "ttft_ms": round((ttft or total_dt) * 1000, 2),
                "total_ms": round(total_dt * 1000, 2),
                "decode_tok_s": round(max(0, comp_tok - 1) / decode_dt, 2) if comp_tok > 1 else 0.0,
            },
            contract,
        )
