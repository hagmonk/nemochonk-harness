"""CLI entrypoint for nemochonk-proxy."""

from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

from .proxy import NemoChonkProxyServer, ProxyConfig


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="nemochonk-proxy",
        description="Local OpenAI + Anthropic wire proxy & telemetry tap for NemoChonk models.",
    )
    parser.add_argument(
        "--upstream",
        default="http://127.0.0.1:8000/v1",
        help="Upstream OpenAI-compatible base URL (default: http://127.0.0.1:8000/v1)",
    )
    parser.add_argument(
        "--upstream-model",
        default="nemochonk-nano",
        help="Model ID served by the upstream engine (default: nemochonk-nano)",
    )
    parser.add_argument(
        "--contract",
        default="nemochonk-nano",
        help="Model contract directory under models/ (default: nemochonk-nano)",
    )
    parser.add_argument(
        "--mode",
        choices=("passthrough-telemetry", "optimized"),
        default="optimized",
        help="passthrough-telemetry logs wire traffic unmodified; optimized enforces contract.json",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=18080, help="Bind port (default: 18080)")
    parser.add_argument("--log-jsonl", default="", help="Optional JSONL path for per-turn wire telemetry")
    parser.add_argument("--run-id", default="", help="Optional run_id stamped on telemetry records")
    parser.add_argument("--harness", default="", help="Optional harness label stamped on telemetry records")
    parser.add_argument(
        "--timeout",
        type=int,
        default=600,
        help="Upstream HTTP timeout in seconds (default: 600)",
    )
    args = parser.parse_args(argv)

    cfg = ProxyConfig(
        upstream_base_url=args.upstream,
        upstream_model=args.upstream_model,
        contract_model_id=args.contract,
        mode=args.mode,
        log_jsonl_path=Path(args.log_jsonl).expanduser().resolve() if args.log_jsonl else None,
        run_id=args.run_id,
        harness_label=args.harness,
        upstream_timeout_sec=args.timeout,
    )
    server = NemoChonkProxyServer((args.host, args.port), cfg)
    host, actual_port = server.server_address[:2]
    print(
        f"nemochonk-proxy listening on http://{host}:{actual_port} "
        f"(mode={cfg.mode}, contract={cfg.contract_model_id}, upstream={cfg.upstream_base_url} [{cfg.upstream_model}])",
        flush=True,
    )

    def _shutdown(_signum: int, _frame: object) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    import threading

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
