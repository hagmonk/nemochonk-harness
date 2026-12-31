"""Pinned public assets: explicit fetching, offline verification, atomic cache updates."""

from __future__ import annotations

import hashlib
import http.client
import ipaddress
import re
import struct
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_ASSET_BYTES = 64 * 1024 * 1024
HTTP_TIMEOUT_SECONDS = 30
_CHUNK_BYTES = 64 * 1024


class AssetError(ValueError):
    """An asset cannot be safely acquired or used with its pinned manifest."""


def _public_https_url(url: str) -> None:
    """Reject credentials, non-HTTPS transports and explicitly private destinations."""
    try:
        parsed = urllib.parse.urlsplit(url)
        host = parsed.hostname
        port = parsed.port
    except (ValueError, TypeError):
        raise AssetError("Asset URL is invalid") from None
    if (
        parsed.scheme != "https"
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or port not in (None, 443)
        or any(ord(char) < 33 for char in url)
    ):
        raise AssetError("Assets require public HTTPS URLs without credentials or fragments")
    host = host.rstrip(".").lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise AssetError("Asset URL must not identify a private host")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        # A fully qualified public hostname is required; no local search-domain expansion.
        if "." not in host:
            raise AssetError("Asset URL requires a public hostname") from None
    else:
        if not address.is_global:
            raise AssetError("Asset URL must not identify a private address")


class _HTTPSRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _public_https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class AssetStore:
    """Use immutable manifest identities, with a cache outside the source checkout.

    ``path`` and ``validate`` are strictly offline. ``fetch`` is the only network
    operation and returns IDs downloaded during that call, excluding cache hits.
    SHA-256, byte length and supported media decoding must all pass before a new
    download replaces an existing cache file. The manifest is never changed.
    """

    def __init__(self, manifest: dict, cache_dir: Path):
        if (
            not isinstance(manifest, dict)
            or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1
        ):
            raise AssetError("Asset manifest requires schema_version 1")
        if not isinstance(manifest.get("assets"), dict):
            raise AssetError("Asset manifest requires an assets object")
        self.cache_dir = Path(cache_dir).expanduser().resolve()
        for parent in Path(__file__).resolve().parents:
            if (parent / ".git").exists():
                if self.cache_dir.is_relative_to(parent):
                    raise AssetError("Asset cache must be outside the source checkout")
                break
        self._assets = {}
        for asset_id, original in manifest["assets"].items():
            if not isinstance(asset_id, str) or not asset_id or not isinstance(original, dict):
                raise AssetError("Every asset requires a nonempty ID and metadata object")
            entry = dict(original)
            sha = entry.get("sha256")
            length = entry.get("bytes")
            filename = entry.get("filename")
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise AssetError(f"Asset {asset_id}: expected lowercase SHA-256")
            if type(length) is not int or not 0 < length <= MAX_ASSET_BYTES:
                raise AssetError(f"Asset {asset_id}: byte length must be 1..{MAX_ASSET_BYTES}")
            if (
                not isinstance(filename, str)
                or not filename
                or filename in (".", "..")
                or "/" in filename
                or "\\" in filename
                or any(ord(char) < 32 for char in filename)
            ):
                raise AssetError(f"Asset {asset_id}: filename must be a plain basename")
            for field in ("url", "media_type", "kind"):
                if not isinstance(entry.get(field), str) or not entry[field]:
                    raise AssetError(f"Asset {asset_id}: missing {field}")
            _public_https_url(entry["url"])
            self._assets[asset_id] = entry

    def _entry(self, asset_id: str) -> dict:
        try:
            return self._assets[asset_id]
        except (KeyError, TypeError):
            raise AssetError(f"Unknown asset ID: {asset_id}") from None

    def _destination(self, asset_id: str) -> Path:
        entry = self._entry(asset_id)
        return self.cache_dir / (entry["sha256"] + Path(entry["filename"]).suffix)

    def _verify(self, asset_id: str, path: Path) -> None:
        entry = self._entry(asset_id)
        if path.is_symlink():
            raise AssetError(f"Asset {asset_id}: cache entry must not be a symlink")
        try:
            with path.open("rb") as stream:
                digest = hashlib.sha256()
                length = 0
                while chunk := stream.read(_CHUNK_BYTES):
                    length += len(chunk)
                    if length > entry["bytes"]:
                        raise AssetError(f"Asset {asset_id}: byte length exceeds manifest")
                    digest.update(chunk)
        except (OSError, ValueError) as exc:
            if isinstance(exc, AssetError):
                raise
            raise AssetError(
                f"Asset {asset_id}: cache file missing or unreadable; run fetch"
            ) from None
        if length != entry["bytes"]:
            raise AssetError(f"Asset {asset_id}: byte length differs from manifest")
        if digest.hexdigest() != entry["sha256"]:
            raise AssetError(f"Asset {asset_id}: SHA-256 differs from manifest")
        self._decode(asset_id, path, entry["media_type"].split(";", 1)[0].lower())

    @staticmethod
    def _decode(asset_id: str, path: Path, media_type: str) -> None:
        if media_type.startswith("image/"):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    with Image.open(path) as picture:
                        if Image.MIME.get(picture.format) != media_type:
                            raise AssetError(
                                f"Asset {asset_id}: image format differs from media_type"
                            )
                        picture.verify()
                    with Image.open(path) as picture:
                        for frame in range(getattr(picture, "n_frames", 1)):
                            picture.seek(frame)
                            picture.load()
            except AssetError:
                raise
            except (
                OSError,
                ValueError,
                SyntaxError,
                EOFError,
                struct.error,
                UnidentifiedImageError,
                Image.DecompressionBombError,
                Image.DecompressionBombWarning,
            ):
                raise AssetError(f"Asset {asset_id}: invalid or unsupported image") from None
        elif media_type == "application/pdf":
            try:
                with path.open("rb") as stream:
                    if stream.read(5) != b"%PDF-":
                        raise ValueError("Missing PDF signature")
                    stream.seek(0)
                    reader = PdfReader(stream, strict=True)
                    # Some public datasheets use owner restrictions while permitting
                    # anyone to open the document with the empty user password.
                    # Decrypt in memory only; cached bytes remain exactly as pinned.
                    if reader.is_encrypted and not reader.decrypt(""):
                        raise ValueError("PDF requires a password")
                    if not len(reader.pages):
                        raise ValueError("Empty PDF")
                    for page in reader.pages:
                        _ = page.mediabox
                        content = page.get_contents()
                        if content is not None:
                            content.get_data()
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                IndexError,
                RecursionError,
                PyPdfError,
            ):
                raise AssetError(f"Asset {asset_id}: invalid or unsupported PDF") from None

    def path(self, asset_id: str, verify: bool = True) -> Path:
        """Return an existing cache file, optionally checking its complete pinned identity."""
        result = self._destination(asset_id)
        if result.is_symlink() or not result.is_file():
            raise AssetError(f"Asset {asset_id}: cache file missing or unsafe; run fetch")
        if verify:
            self._verify(asset_id, result)
        return result

    def _ids(self, ids) -> list[str]:
        selected = list(self._assets) if ids is None else list(dict.fromkeys(ids))
        for asset_id in selected:
            self._entry(asset_id)
        return selected

    def validate(self, ids=None) -> None:
        """Validate selected cached assets without accessing the network."""
        for asset_id in self._ids(ids):
            self.path(asset_id)

    def fetch(self, ids=None) -> list[str]:
        """Explicitly acquire missing/invalid entries and atomically publish verified bytes."""
        selected = self._ids(ids)
        acquired = []
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise AssetError("Asset cache directory cannot be created") from None
        opener = urllib.request.build_opener(_HTTPSRedirects())
        for asset_id in selected:
            try:
                self.path(asset_id)
                continue
            except AssetError:
                pass
            entry = self._entry(asset_id)
            temporary = None
            try:
                request = urllib.request.Request(
                    entry["url"], headers={"User-Agent": "eda-atlas/0.1"}
                )
                with opener.open(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
                    _public_https_url(response.geturl())
                    with tempfile.NamedTemporaryFile(dir=self.cache_dir, delete=False) as stream:
                        temporary = Path(stream.name)
                        length = 0
                        while chunk := response.read(_CHUNK_BYTES):
                            length += len(chunk)
                            if length > entry["bytes"] or length > MAX_ASSET_BYTES:
                                raise AssetError(
                                    f"Asset {asset_id}: download exceeds pinned byte limit"
                                )
                            stream.write(chunk)
                self._verify(asset_id, temporary)
                temporary.replace(self._destination(asset_id))
                acquired.append(asset_id)
            except AssetError:
                raise
            except (OSError, ValueError, urllib.error.URLError, http.client.HTTPException):
                # Network exception strings can contain complete URLs; never echo them.
                raise AssetError(f"Asset {asset_id}: HTTPS download failed") from None
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
        return acquired
