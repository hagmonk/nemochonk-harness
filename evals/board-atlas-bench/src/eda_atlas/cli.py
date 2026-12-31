"""Explicit source fetch, offline validation and compilation commands."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

from .assets import AssetError, AssetStore
from .build import Atlas
from .catalog import Catalog, CatalogError, read_json
from .photography import PhotographyError
from .render import LayoutError
from .sourcecheck import SourceCheckError, audit_catalog


def main(argv=None):
    project = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=project / "data")
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path(os.environ.get("EDA_ASSET_CACHE", Path.home() / ".cache/eda-atlas/assets")),
    )
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser(
        "fetch", help="Acquire pinned public source bytes; never changes the manifest"
    )
    fetch.add_argument("--asset", action="append", help="Fetch only this asset ID; repeatable")
    commands.add_parser("check", help="Validate catalog and every pinned cache asset, offline")
    commands.add_parser("coverage", help="Show inventory identities and pinout readiness")
    build = commands.add_parser("build", help="Compile a deterministic PDF without network access")
    build.add_argument(
        "--output", type=Path, default=project.parent / "output/pdf/board-pinout-reference.pdf"
    )
    args = parser.parse_args(argv)
    try:
        store = AssetStore(read_json(args.data / "assets.json"), args.cache)
        if args.command == "fetch":
            result = {"fetched": store.fetch(args.asset), "cache": str(store.cache_dir)}
        else:
            catalog = Catalog.load(args.data)
            if args.command == "coverage":
                result = {
                    "mapped": [b["title"] for b in catalog.mapped_boards],
                    "photographed": [b["id"] for b in catalog.boards if b.get("photo")],
                    "identified_without_photo": [
                        b["id"]
                        for b in catalog.boards
                        if "unidentified" not in b["id"] and not b.get("photo")
                    ],
                    "photo_placeholders": [b["id"] for b in catalog.boards if not b.get("photo")],
                    "pinout_pending": [
                        {"title": b["title"], "identity": b["inventory"]}
                        for b in catalog.boards
                        if b["status"] != "mapped"
                    ],
                }
            elif args.command == "check":
                store.validate()
                audited = audit_catalog(catalog, store)
                result = {
                    "valid": True,
                    "records": len(catalog.boards),
                    "mapped": len(catalog.mapped_boards),
                    "catalog_sha256": catalog.digest,
                    "source_checks": audited,
                }
            else:
                pdf, result = Atlas(catalog, store).build()
                output = args.output.expanduser().resolve()
                output.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    dir=output.parent, prefix=".atlas-", suffix=".pdf", delete=False
                ) as stream:
                    temporary = Path(stream.name)
                    try:
                        stream.write(pdf)
                        stream.flush()
                        os.fsync(stream.fileno())
                    except BaseException:
                        temporary.unlink(missing_ok=True)
                        raise
                try:
                    os.replace(temporary, output)
                finally:
                    temporary.unlink(missing_ok=True)
                result.update(output=str(output), pdf_sha256=hashlib.sha256(pdf).hexdigest())
        print(json.dumps(result, indent=2))
        return 0
    except (
        AssetError,
        CatalogError,
        LayoutError,
        PhotographyError,
        SourceCheckError,
        OSError,
    ) as exc:
        parser.exit(1, f"eda-atlas: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
