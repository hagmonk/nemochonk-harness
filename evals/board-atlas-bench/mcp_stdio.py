#!/usr/bin/env python3
"""Minimal zero-dependency JSON-RPC 2.0 stdio MCP server for board-atlas-bench."""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request


def _http_get(path: str) -> str:
    base = os.environ.get("BOARD_BENCH_HTTP_URL", "http://127.0.0.1:18081").rstrip("/")
    with urllib.request.urlopen(f"{base}{path}", timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


TOOLS = [
    {
        "name": "list_lab_orders",
        "description": "Return the full ~100 KB lab hardware purchase ledger JSON (starter boards, newly acquired boards, duplicate shipments, and workshop accessories).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "search_hardware_docs",
        "description": "Search offline manufacturer datasheets, schematics, pinout references, and product pages by keyword or SKU.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Board name, SoC, or SKU keywords"}},
            "required": ["query"],
        },
    },
    {
        "name": "fetch_hardware_doc",
        "description": "Fetch a hardware dossier (Markdown specification, pinout details, canonical HTTPS URLs, and local mirror asset URLs) by doc_id.",
        "inputSchema": {
            "type": "object",
            "properties": {"doc_id": {"type": "string", "description": "doc_id from search_hardware_docs"}},
            "required": ["doc_id"],
        },
    },
]


def _read_rpc_messages():
    buf = sys.stdin.buffer
    while True:
        raw_line = buf.readline()
        if not raw_line:
            return
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.lower().startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = buf.readline()
                if not hdr or not hdr.strip():
                    break
            body = buf.read(length)
            yield json.loads(body.decode("utf-8", errors="replace")), True
        else:
            yield json.loads(stripped.decode("utf-8", errors="replace")), False


def main() -> int:
    for req, use_content_length in _read_rpc_messages():
        if not isinstance(req, dict) or "id" not in req:
            continue
        req_id = req["id"]
        method = req.get("method")
        params = req.get("params") or {}

        try:
            if method == "initialize":
                result = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "board-atlas-bench-mcp", "version": "0.1.0"},
                }
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                tname = params.get("name")
                targs = params.get("arguments") or {}
                if tname == "list_lab_orders":
                    text = _http_get("/orders")
                elif tname == "search_hardware_docs":
                    q = urllib.parse.quote_plus(str(targs.get("query") or ""))
                    text = _http_get(f"/search?q={q}")
                elif tname == "fetch_hardware_doc":
                    did = urllib.parse.quote(str(targs.get("doc_id") or ""))
                    text = _http_get(f"/docs/{did}")
                else:
                    raise ValueError(f"Unknown tool: {tname}")
                result = {"content": [{"type": "text", "text": text}], "isError": False}
            else:
                result = {}
            resp = {"jsonrpc": "2.0", "id": req_id, "result": result}
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {type(exc).__name__}: {exc}"}],
                    "isError": True,
                },
            }
        encoded = json.dumps(resp).encode("utf-8")
        if use_content_length:
            sys.stdout.buffer.write(f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii") + encoded)
        else:
            sys.stdout.buffer.write(encoded + b"\n")
        sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
