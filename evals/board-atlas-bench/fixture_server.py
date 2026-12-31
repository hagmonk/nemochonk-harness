"""Deterministic offline HTTP search, datasheet/PDF, and lab-order fixture server."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

BENCH_ROOT = Path(__file__).resolve().parent

_DISTRACTORS: list[dict[str, Any]] = [
    {
        "doc_id": "stamp-addon-c6-for-p4",
        "title": "M5Stack Stamp-AddOn C6 Wi-Fi 6 Companion Module (Accessory for Stamp-P4)",
        "keywords": "m5stack stamp-p4 wifi bluetooth c6 sdio addon accessory",
        "body": (
            "# M5Stack Stamp-AddOn C6 For P4 (Accessory Module — NOT a standalone MCU board)\n\n"
            "External ESP32-C6 SDIO Wi-Fi 6 / BLE 5 companion module designed to add wireless "
            "connectivity to the M5Stack Stamp-P4 (`S013`), because the base ESP32-P4 SoC on "
            "Stamp-P4 has **no onboard Wi-Fi, Bluetooth, or 802.15.4 radio** (`wifi: None`, `bluetooth: None`).\n"
            "Note: Accessory modules are excluded from the Board Atlas; record wireless absence on the host P4 board."
        ),
    },
    {
        "doc_id": "usb-c-ch340k-adapter",
        "title": "USB-C to UART CH340K Serial Programming Breakout (Accessory)",
        "keywords": "usb-c uart bridge ch340 serial breakout accessory",
        "body": (
            "# CH340K USB-to-UART Serial Adapter (Accessory — Excluded from Board Atlas)\n\n"
            "Fixed-function USB-to-UART bridge breakout. Not a programmable microcontroller board."
        ),
    },
]


@dataclass
class FixtureServerConfig:
    scale: str = "n3"  # "n3" | "n10" | "n25"
    raw_pdf_only: bool = False
    bench_root: Path = BENCH_ROOT


class BoardBenchFixtureServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], config: FixtureServerConfig):
        self.cfg = config
        gt = config.bench_root / "ground_truth"
        self.manifest = json.loads((gt / "manifest.json").read_text(encoding="utf-8"))
        self.assets = json.loads((gt / "assets.json").read_text(encoding="utf-8"))["assets"]
        self.boards: dict[str, dict[str, Any]] = {
            p.stem: json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((gt / "boards").glob("*.json"))
        }
        self.docs_dir = config.bench_root / "fixtures" / "docs"
        self.assets_dir = config.bench_root / "fixtures" / "assets"
        self.sha_to_file: dict[str, Path] = {}
        for f in self.assets_dir.iterdir():
            if f.is_file():
                self.sha_to_file[f.stem] = f
        super().__init__(server_address, _FixtureHandler)

    @property
    def base_url(self) -> str:
        host, port = self.server_address[:2]
        return f"http://{host}:{port}"

    def build_orders_payload(self, scale: str | None = None) -> dict[str, Any]:
        sc = scale or self.cfg.scale
        targets = list(self.manifest["scales"].get(sc) or self.manifest["scales"]["n3"])
        starters = list(self.manifest["starter_board_ids"])

        rows: list[dict[str, Any]] = []
        seq = 1000
        # 1. Existing starter boards (already in data/boards/*.json — agent must exclude via set-diff)
        for sid in starters:
            b = self.boards[sid]
            seq += 1
            rows.append(
                {
                    "order_line_id": f"BENCH-ORD-{seq}",
                    "purchased_date": "2026-08-14",
                    "item_kind": "board",
                    "title": b["title"],
                    "mpn_or_sku": (b.get("inventory") or {}).get("sku", sid.upper()),
                    "bench_item_id": f"bench_item_{sid.replace('-', '_')}",
                    "qty": 2,
                    "supplier": "SyntheticBench Electronics",
                    "notes": "Delivered lab stock; verify whether already present in data/boards/ before adding.",
                }
            )

        # 2. Target held-out boards to acquire and add (plus a duplicate shipment row on the first target!)
        for idx, tid in enumerate(targets):
            b = self.boards[tid]
            seq += 1
            row = {
                "order_line_id": f"BENCH-ORD-{seq}",
                "purchased_date": f"2026-11-{(idx % 27) + 1:02d}",
                "item_kind": "board",
                "title": b["title"],
                "mpn_or_sku": (b.get("inventory") or {}).get("sku", tid.upper()),
                "bench_item_id": f"bench_item_{tid.replace('-', '_')}",
                "qty": 1,
                "supplier": "SyntheticBench Electronics",
                "notes": (
                    f"New hardware acquisition ({b.get('subtitle', '')}). "
                    "Acquire manufacturer documentation and add reviewed record if absent from data/boards/."
                ),
            }
            rows.append(row)
            if idx == 0:
                seq += 1
                dup = {
                    **row,
                    "order_line_id": f"BENCH-ORD-{seq}",
                    "qty": 2,
                    "notes": "Second shipment of identical SKU; deduplicate by hardware identity (one board chapter per model).",
                }
                rows.append(dup)

        # 3. Pad with realistic non-board workshop accessories/consumables to reach ~95-105 KB payload
        accessory_templates = [
            ("M5Stack Stamp-AddOn C6 Wi-Fi 6 SDIO Companion Module (for Stamp-P4)", "ACC-C6-ADDON", "accessory"),
            ("Silicone USB-C High-Speed Data & Power Cable 1m", "CBL-USBC-1M", "cable"),
            ("2.54mm Pitch 40-Pin Male Breakaway Header Strip (10-Pack)", "HDR-254-40P", "connector"),
            ("0402 SMD Decoupling Capacitor Assortment 100nF X7R", "PASS-0402-100N", "passive"),
            ("JST-SH 1.0mm 4-Pin Qwiic / STEMMA QT Interconnect Cable", "CBL-QWIIC-150", "cable"),
            ("ESD-Safe Polyimide High-Temperature Masking Tape 12mm", "CONSUM-KAPTON-12", "consumable"),
        ]
        while len(json.dumps(rows)) < 96_000:
            t_title, t_sku, t_kind = accessory_templates[seq % len(accessory_templates)]
            seq += 1
            rows.append(
                {
                    "order_line_id": f"BENCH-ORD-{seq}",
                    "purchased_date": f"2026-10-{(seq % 28) + 1:02d}",
                    "item_kind": t_kind,
                    "title": t_title,
                    "mpn_or_sku": f"{t_sku}-{seq % 97:02d}",
                    "bench_item_id": f"bench_acc_{seq}",
                    "qty": (seq % 5) + 1,
                    "supplier": "SyntheticBench Supply",
                    "notes": "Non-MCU workshop accessory/consumable — out of scope for Board Atlas chapters.",
                }
            )

        return {
            "edition_cutoff": "2026-09-10",
            "scale": sc,
            "total_order_lines": len(rows),
            "orders": rows,
        }

    def search_docs(self, query: str) -> list[dict[str, Any]]:
        tokens = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 2]
        scored: list[tuple[int, dict[str, Any]]] = []

        for tid in self.manifest["scales"]["n25"]:
            b = self.boards[tid]
            hay = " ".join(
                [
                    tid,
                    b.get("title", ""),
                    b.get("subtitle", ""),
                    str(b.get("family") or ""),
                    str((b.get("inventory") or {}).get("sku") or ""),
                ]
            ).lower()
            score = sum(3 if tok in tid.lower() else (2 if tok in hay else 0) for tok in tokens)
            if not tokens or score > 0:
                scored.append(
                    (
                        score,
                        {
                            "doc_id": tid,
                            "kind": "manufacturer_board_dossier",
                            "title": f"{b['title']} ({b.get('subtitle', '')})",
                            "url": f"{self.base_url}/docs/{tid}",
                            "snippet": f"Official hardware specs, assets, and pinout data for {b['title']} (id={tid}, family={b.get('family')}).",
                        },
                    )
                )

        for dist in _DISTRACTORS:
            hay = f"{dist['doc_id']} {dist['title']} {dist['keywords']}".lower()
            score = sum(2 if tok in hay else 0 for tok in tokens)
            if score > 0:
                scored.append(
                    (
                        score,
                        {
                            "doc_id": dist["doc_id"],
                            "kind": "accessory_note",
                            "title": dist["title"],
                            "url": f"{self.base_url}/docs/{dist['doc_id']}",
                            "snippet": dist["body"].splitlines()[2][:180],
                        },
                    )
                )

        scored.sort(key=lambda item: (-item[0], item[1]["doc_id"]))
        return [item[1] for item in scored[:12]]

    def get_doc(self, doc_id: str) -> dict[str, Any] | None:
        for dist in _DISTRACTORS:
            if dist["doc_id"] == doc_id:
                return {"doc_id": doc_id, "kind": "accessory_note", "markdown": dist["body"], "assets": []}

        md_path = self.docs_dir / f"{doc_id}.md"
        if doc_id not in self.boards or not md_path.exists():
            return None
        b = self.boards[doc_id]
        asset_entries: list[dict[str, Any]] = []
        aids: list[str] = []

        def _collect_aids(node: Any) -> None:
            if isinstance(node, dict):
                aid_val = node.get("asset_id")
                if isinstance(aid_val, str) and aid_val and aid_val not in aids:
                    aids.append(aid_val)
                for val in node.values():
                    _collect_aids(val)
            elif isinstance(node, list):
                for item in node:
                    _collect_aids(item)

        _collect_aids(b)

        for aid in aids:
            if aid in self.assets:
                am = self.assets[aid]
                asset_entries.append(
                    {
                        "asset_id": aid,
                        "canonical_https_url": am["url"],
                        "mirror_download_url": f"{self.base_url}/mirror/{am['sha256']}",
                        "filename": am["filename"],
                        "media_type": am["media_type"],
                        "kind": am["kind"],
                        "credit": am.get("credit", "Manufacturer"),
                    }
                )

        if self.cfg.raw_pdf_only:
            return {
                "doc_id": doc_id,
                "title": b["title"],
                "subtitle": b.get("subtitle", ""),
                "family": b.get("family"),
                "recommended_status": b.get("status"),
                "photo_metadata": b.get("photo"),
                "raw_pdf_only": True,
                "note": "Raw-PDF modality track: inspect the downloaded PDF and image assets via mirror_download_url (or eda-atlas fetch with EDA_ASSET_MIRROR) to extract specifications and pinouts.",
                "assets": asset_entries,
            }

        return {
            "doc_id": doc_id,
            "title": b["title"],
            "raw_pdf_only": False,
            "markdown": md_path.read_text(encoding="utf-8"),
            "assets": asset_entries,
        }


class _FixtureHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    @property
    def srv(self) -> BoardBenchFixtureServer:
        return self.server  # type: ignore[return-value]

    def _send_json(self, status: int, obj: Any) -> None:
        raw = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/healthz":
            self._send_json(200, {"ok": True, "scale": self.srv.cfg.scale, "raw_pdf_only": self.srv.cfg.raw_pdf_only})
            return

        if path == "/orders":
            scale = (qs.get("scale") or [self.srv.cfg.scale])[0]
            self._send_json(200, self.srv.build_orders_payload(scale))
            return

        if path == "/search":
            q = (qs.get("q") or [""])[0]
            self._send_json(200, {"query": q, "results": self.srv.search_docs(q)})
            return

        if path.startswith("/docs/"):
            doc_id = path.removeprefix("/docs/").strip("/")
            doc = self.srv.get_doc(doc_id)
            if doc is None:
                self._send_json(404, {"error": f"Unknown doc_id: {doc_id}"})
                return
            self._send_json(200, doc)
            return

        if path.startswith("/mirror/"):
            sha = path.removeprefix("/mirror/").strip("/").split(".", 1)[0]
            fpath = self.srv.sha_to_file.get(sha)
            if fpath is None or not fpath.exists():
                self._send_json(404, {"error": f"Unknown asset sha256: {sha}"})
                return
            data = fpath.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self._send_json(404, {"error": f"Unknown route: {path}"})
