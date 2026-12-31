"""Unit and loopback HTTP tests for ModelContract, wire normalization, and Anthropic bridge."""

from __future__ import annotations

import base64
import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from typing import Any, ClassVar

from PIL import Image
from pypdf import PdfWriter

from nemochonk_harness.contracts import (
    ModelContract,
    compute_prompt_head_hash,
    normalize_openai_chat_request,
)
from nemochonk_harness.proxy import NemoChonkProxyServer, ProxyConfig


def test_contract_loads_nemochonk_nano() -> None:
    contract = ModelContract.load("nemochonk-nano")
    assert contract.model_id == "nemochonk-nano"
    assert contract.sampling["temperature"] == 1.0
    assert contract.sampling["top_p"] == 1.0
    assert contract.sampling["min_p"] == 0.005
    assert "nemochonk-paced" in contract.virtual_targets
    assert "nemochonk-compact" in contract.virtual_targets


def test_prompt_head_hash_stability_and_invalidation() -> None:
    base = {
        "system": None,
        "messages": [
            {"role": "system", "content": "You are a helpful coding agent."},
            {"role": "user", "content": "Inspect main.py"},
        ],
        "tools": [{"type": "function", "function": {"name": "read_file"}}],
        "reasoning_effort": "low",
    }
    h1 = compute_prompt_head_hash(base)

    # Appending assistant + tool + user turns preserves Tekken v15 prompt head
    extended = {
        **base,
        "messages": [
            *base["messages"],
            {"role": "assistant", "content": "Reading."},
            {"role": "user", "content": "Now run pytest."},
        ],
    }
    assert compute_prompt_head_hash(extended) == h1

    # Mutating reasoning_effort, tools[], or system message invalidates token 0
    assert compute_prompt_head_hash({**base, "reasoning_effort": "max"}) != h1
    assert compute_prompt_head_hash({**base, "tools": []}) != h1
    mutated_sys = {
        **base,
        "messages": [
            {"role": "system", "content": "You are a helpful coding agent (t=12:01)."},
            {"role": "user", "content": "Inspect main.py"},
        ],
    }
    assert compute_prompt_head_hash(mutated_sys) != h1


def test_passthrough_telemetry_makes_zero_parameter_mutations() -> None:
    contract = ModelContract.load("nemochonk-nano")
    raw = {
        "model": "nemochonk-nano",
        "temperature": 0.2,
        "top_p": 0.9,
        "max_tokens": 128,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": "hi"}],
    }
    out, action = normalize_openai_chat_request(
        raw, contract, upstream_model="nemochonk-nano", mode="passthrough-telemetry"
    )
    assert out == raw
    assert action.applied == []


def test_optimized_sampling_effort_and_floor_normalization() -> None:
    contract = ModelContract.load("nemochonk-nano")
    raw = {
        "model": "nemochonk-compact",
        "temperature": 0.1,
        "top_k": 40,
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_effort": "medium",
        "max_tokens": 256,
        "messages": [{"role": "user", "content": "Summarize this transcript."}],
    }
    out, action = normalize_openai_chat_request(
        raw, contract, upstream_model="nemochonk-nano", mode="optimized"
    )
    assert out["model"] == "nemochonk-nano"
    assert "top_k" not in out
    assert "chat_template_kwargs" not in out
    assert out["temperature"] == 1.0
    assert out["top_p"] == 1.0
    assert out["min_p"] == 0.005
    assert out["reasoning_effort"] == "low"
    assert out["reasoning_budget_tokens"] == 1024
    assert out["max_tokens"] >= 4096
    assert action.virtual_target == "nemochonk-compact"

    # Claude Code 1M-context max_tokens=128000 is clamped to <=32768 in optimized mode
    capped, cap_act = normalize_openai_chat_request(
        {"model": "nemochonk-paced", "max_tokens": 128000, "messages": [{"role": "user", "content": "x"}]},
        contract,
        upstream_model="nemochonk-nano",
        mode="optimized",
    )
    assert capped["max_tokens"] == 32768
    assert any(a.startswith("cap_max_tokens:128000->32768") for a in cap_act.applied)


def test_paced_recoverable_error_step_up_and_harmony_circuit_breaker() -> None:
    contract = ModelContract.load("nemochonk-nano")

    # Recoverable tool error triggers step-up to max (4096 budget, >=16384 max_tokens)
    paced_req = {
        "model": "nemochonk-paced",
        "messages": [
            {"role": "user", "content": "Run the test suite."},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1"}]},
            {"role": "tool", "tool_call_id": "c1", "content": "Error: pytest exited with code 1"},
        ],
    }
    out1, act1 = normalize_openai_chat_request(paced_req, contract, "nemochonk-nano", mode="optimized")
    assert act1.error_step_up is True
    assert out1["reasoning_effort"] == "max"
    assert out1["reasoning_budget_tokens"] == 4096
    assert out1["max_tokens"] >= 16384

    # Unrecoverable unknown-tool error does NOT waste a max thinking turn
    unrec_req = {
        "model": "nemochonk-paced",
        "messages": [
            {"role": "user", "content": "Search the web."},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1"}]},
            {"role": "tool", "tool_call_id": "c1", "content": "Error: unknown tool 'web_search'"},
        ],
    }
    out_unrec, act_unrec = normalize_openai_chat_request(unrec_req, contract, "nemochonk-nano", mode="optimized")
    assert act_unrec.error_step_up is False
    assert out_unrec["reasoning_effort"] == "low"

    # Two Harmony strikes force tool_choice="none" and inject recovery note
    harmony_req = {
        "model": "nemochonk-paced",
        "messages": [
            {"role": "user", "content": "Find docs"},
            {"role": "assistant", "reasoning_content": "Let's call to=functions.web_search", "content": ""},
            {"role": "tool", "tool_call_id": "t1", "content": "ok"},
            {"role": "assistant", "reasoning_content": "Try multi_tool_use.parallel", "content": ""},
            {"role": "tool", "tool_call_id": "t2", "content": "failed"},
        ],
    }
    out_h, act_h = normalize_openai_chat_request(harmony_req, contract, "nemochonk-nano", mode="optimized")
    assert act_h.harmony_strikes == 2
    assert out_h["tool_choice"] == "none"
    assert "[Tool guardrail:" in out_h["messages"][-1]["content"]


def test_exif_transpose_and_pixel_header_injection() -> None:
    contract = ModelContract.load("nemochonk-nano")
    img = Image.new("RGB", (2000, 1000), color=(40, 80, 120))
    exif = img.getexif()
    exif[274] = 6  # Rotate 90 CW -> upright is 1000x2000
    buf = BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    data_url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    req = {
        "model": "nemochonk-paced",
        "tools": [{"type": "function", "function": {"name": "inspect_image"}}],
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": "Read the silkscreen."},
                ],
            }
        ],
    }
    out, act = normalize_openai_chat_request(req, contract, "nemochonk-nano", mode="optimized")
    assert act.vision_upgraded is True
    assert out["reasoning_effort"] == "high"
    text_parts = [p["text"] for p in out["messages"][0]["content"] if p.get("type") == "text"]
    assert any("[Image 0: 1000x2000 px" in t for t in text_parts)


class _MockUpstreamHandler(BaseHTTPRequestHandler):
    received: ClassVar[list[dict[str, Any]]] = []

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        self.__class__.received.append(body)

        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            chunks = [
                {
                    "id": "chatcmpl-stream-1",
                    "choices": [{"index": 0, "delta": {"reasoning_content": "Thinking step."}, "finish_reason": None}],
                },
                {
                    "id": "chatcmpl-stream-1",
                    "choices": [{"index": 0, "delta": {"content": "Streamed answer."}, "finish_reason": "stop"}],
                },
                {
                    "id": "chatcmpl-stream-1",
                    "choices": [],
                    "usage": {
                        "prompt_tokens": 500,
                        "prompt_tokens_details": {"cached_tokens": 400},
                        "completion_tokens": 30,
                        "completion_tokens_details": {"reasoning_tokens": 18},
                    },
                },
            ]
            for ch in chunks:
                self.wfile.write(f"data: {json.dumps(ch)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return

        resp = {
            "id": "chatcmpl-mock-1",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "reasoning_content": " succinct reasoning ",
                        "content": "Verified ok.",
                    },
                }
            ],
            "usage": {
                "prompt_tokens": 400,
                "prompt_tokens_details": {"cached_tokens": 300},
                "completion_tokens": 24,
                "completion_tokens_details": {"reasoning_tokens": 14},
            },
        }
        raw = json.dumps(resp).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def _blank_pdf_b64() -> str:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_proxy_openai_and_anthropic_loopback(tmp_path: Path) -> None:
    _MockUpstreamHandler.received = []
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), _MockUpstreamHandler)
    up_thread = threading.Thread(target=upstream.serve_forever, daemon=True)
    up_thread.start()
    up_host, up_port = upstream.server_address[:2]

    wire_log = tmp_path / "wire.jsonl"
    proxy = NemoChonkProxyServer(
        ("127.0.0.1", 0),
        ProxyConfig(
            upstream_base_url=f"http://{up_host}:{up_port}/v1",
            upstream_model="nemochonk-nano",
            mode="optimized",
            log_jsonl_path=wire_log,
            run_id="pytest-proxy",
            harness_label="pytest",
        ),
    )
    px_thread = threading.Thread(target=proxy.serve_forever, daemon=True)
    px_thread.start()
    px_host, px_port = proxy.server_address[:2]
    base = f"http://{px_host}:{px_port}"

    try:
        # 1. Health & models
        with urllib.request.urlopen(f"{base}/healthz", timeout=5) as r:
            assert json.loads(r.read())["ok"] is True
        with urllib.request.urlopen(f"{base}/v1/models", timeout=5) as r:
            ids = {m["id"] for m in json.loads(r.read())["data"]}
            assert "nemochonk-paced" in ids

        # 2. Streaming OpenAI chat
        oa_stream_req = urllib.request.Request(
            f"{base}/v1/chat/completions",
            data=json.dumps(
                {
                    "model": "nemochonk-paced",
                    "stream": True,
                    "messages": [{"role": "user", "content": "Hello stream"}],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(oa_stream_req, timeout=10) as r:
            sse_text = r.read().decode("utf-8")
            assert "Streamed answer." in sse_text
        assert _MockUpstreamHandler.received[-1]["min_p"] == 0.005
        assert _MockUpstreamHandler.received[-1]["stream_options"]["include_usage"] is True

        # 3. Anthropic /v1/messages with Opus tier mapping + inline PDF extraction
        anth_req = urllib.request.Request(
            f"{base}/v1/messages",
            data=json.dumps(
                {
                    "model": "claude-opus-4-6",
                    "max_tokens": 1024,
                    "system": "System instructions",
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "document",
                                    "source": {
                                        "type": "base64",
                                        "media_type": "application/pdf",
                                        "data": _blank_pdf_b64(),
                                    },
                                },
                                {"type": "text", "text": "Inspect attached datasheet."},
                            ],
                        }
                    ],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(anth_req, timeout=10) as r:
            anth_resp = json.loads(r.read())
            assert anth_resp["type"] == "message"
            assert anth_resp["usage"]["cache_read_input_tokens"] == 300
            block_types = [b["type"] for b in anth_resp["content"]]
            assert "thinking" in block_types and "text" in block_types

        sent_opus = _MockUpstreamHandler.received[-1]
        assert sent_opus["reasoning_effort"] == "max"
        assert sent_opus["reasoning_budget_tokens"] == 8192
        assert sent_opus["max_tokens"] >= 32768

        # 4. Streaming Anthropic /v1/messages (live token-by-token SSE translation)
        anth_stream_req = urllib.request.Request(
            f"{base}/v1/messages",
            data=json.dumps(
                {
                    "model": "claude-sonnet-4-6",
                    "max_tokens": 1024,
                    "stream": True,
                    "messages": [{"role": "user", "content": "Stream Anthropic"}],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(anth_stream_req, timeout=10) as r:
            anth_sse = r.read().decode("utf-8")
            assert "event: message_start" in anth_sse
            assert "thinking_delta" in anth_sse
            assert "Streamed answer." in anth_sse
            assert "event: message_stop" in anth_sse
        assert _MockUpstreamHandler.received[-1]["stream"] is True

        # 5. Telemetry summary + JSONL ledger
        with urllib.request.urlopen(f"{base}/v1/telemetry/summary", timeout=5) as r:
            summary = json.loads(r.read())
            assert summary["requests_total"] == 3
            assert summary["cached_tokens_total"] == 1100
        assert len(wire_log.read_text(encoding="utf-8").strip().splitlines()) == 3
    finally:
        proxy.shutdown()
        proxy.server_close()
        upstream.shutdown()
        upstream.server_close()
