"""Client of ``<server>/api/skillRegistryPublic:*``.

The server is the one configured for the Internal LLM, and its sign-in is sent along when there is one:
the registry then also returns the account's own and shared skills. Without it only public skills show.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from agent.proxy_bypass import should_bypass_proxy
from hermes_cli.skill_catalog.validation import CatalogError

MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
_SIGN_IN = "Sign in again in Settings > Providers > Internal LLM, then retry."
_ERRORS = {
    "PUBLIC_REGISTRY_DISABLED": (
        "provider_unavailable",
        "The Skill Registry is closed to clients. An administrator has to enable public access in its NocoBase settings."),
    "REGISTRY_TOPOLOGY_UNREADY": ("provider_unavailable", "The Skill Registry is not ready on the server yet."),
    "PACKAGE_NOT_FOUND": ("not_found", "This skill is no longer in the registry, or was not shared with you."),
    "VERSION_NOT_FOUND": ("not_found", "This version is no longer in the registry."),
    "ARTIFACT_UNAVAILABLE": ("not_found", "The registry no longer has the files of this version."),
    "INVALID_CURSOR": ("invalid_request", "The list has changed. Search again."),
}


@lru_cache(maxsize=1)
def _internal_llm() -> Any:
    """The ``settings`` module of the internal-llm provider, whose folder name cannot be imported."""
    path = Path(__file__).resolve().parents[1] / "model-providers" / "internal-llm" / "settings.py"
    spec = importlib.util.spec_from_file_location("_nocobase_skills_internal_llm", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


def server_url() -> str:
    """Origin of the active profile's NocoBase, or "" when none is set up."""
    from hermes_cli.auth_constants import AuthError

    settings = _internal_llm()
    if not settings.is_configured():
        return ""
    try:
        issuer = settings.load_settings().issuer
    except AuthError as exc:
        raise CatalogError("provider_unavailable", str(exc)) from None
    return issuer.removesuffix("/api") if issuer.endswith("/api") else ""


def _access_token() -> str:
    """The signed-in account's token, refreshed when it is about to expire; "" when nobody signed in."""
    from agent.credential_pool import load_pool
    from hermes_cli.auth_constants import AuthError

    pool = load_pool(_internal_llm().PROVIDER)
    if not pool.entries():
        return ""
    try:
        entry = pool.select()
    except AuthError:
        entry = None
    if entry is None:
        raise CatalogError("sign_in_required", f"Your sign-in has expired. {_SIGN_IN}")
    return entry.runtime_api_key


@dataclass(frozen=True)
class Release:
    """The latest stable version of a package, as the registry describes it."""

    package: str
    title: str
    description: str
    tags: tuple[str, ...]
    version: str
    digest: str
    """SHA-256 of the artifact, lowercase hex."""


def _text(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    return value if isinstance(value, str) else ""


def parse_release(row: Any) -> Release | None:
    """``None`` for a package without a stable version, or one this client cannot verify."""
    latest = row.get("latest") if isinstance(row, dict) else None
    if not isinstance(latest, dict):
        return None
    package, version = _text(row, "name"), _text(latest, "version")
    digest = _text(latest, "artifactDigest").lower().removeprefix("sha256:")
    if not (package.count("/") == 1 and version and len(digest) == 64):
        return None
    tags = row.get("tags")
    return Release(package, _text(row, "displayName") or package, _text(row, "description"),
                   tuple(tag for tag in tags if isinstance(tag, str)) if isinstance(tags, list) else (),
                   version, digest)


class Registry:
    def __init__(self, deadline_ms: int) -> None:
        self.server = server_url()
        if not self.server:
            raise CatalogError("provider_unavailable", "No NocoBase server is configured (internal_llm.server_url).")
        self._deadline = deadline_ms / 1000 - 1  # leave time to answer
        self._token = _access_token()

    def search(self, query: str, limit: int, cursor: str | None) -> tuple[list[Release], str | None]:
        params = {"limit": limit, "includeCompatibility": "false", "q": query.strip()[:200], "cursor": cursor}
        body = self._json("list", {key: value for key, value in params.items() if value})
        rows, meta = body.get("data"), body.get("meta")
        if not isinstance(rows, list):
            raise CatalogError("invalid_response")
        following = meta.get("nextCursor") if isinstance(meta, dict) else None
        return [release for row in rows if (release := parse_release(row))], following or None

    def latest(self, package: str) -> Release:
        release = parse_release(self._json("get", {"package": package}).get("data"))
        if release is None or release.package != package:
            raise CatalogError("not_found", "This skill has no stable version to install.")
        return release

    def download(self, release: Release) -> bytes:
        data = self._request("download", {"package": release.package, "version": release.version}, MAX_ARTIFACT_BYTES)
        if hashlib.sha256(data).hexdigest() != release.digest:
            raise CatalogError("policy_denied", "The downloaded skill does not match the registry's checksum.")
        return data

    def _json(self, action: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            body = json.loads(self._request(action, params, 8 * 1024 * 1024))
        except ValueError:
            raise CatalogError("provider_unavailable", f"{self.server} did not answer as a Skill Registry.") from None
        return body if isinstance(body, dict) else {}

    def _request(self, action: str, params: dict[str, Any], maximum: int) -> bytes:
        from hermes_cli.auth import _default_verify
        from hermes_cli.auth_constants import httpx

        remaining = self._deadline - time.time()
        if remaining <= 0:
            raise TimeoutError
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        url = f"{self.server}/api/skillRegistryPublic:{action}"
        chunks, size = [], 0
        try:
            # Redirects stay off: the token belongs to this server only.
            with httpx.stream("GET", url, params=params, headers=headers, timeout=remaining,
                              verify=_default_verify(), follow_redirects=False,
                              trust_env=not should_bypass_proxy(url)) as response:
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > maximum:
                        raise CatalogError("policy_denied", f"The registry's answer is larger than {maximum >> 20} MB.")
                    if time.time() > self._deadline:
                        raise TimeoutError
                    chunks.append(chunk)
        except httpx.TimeoutException:
            raise TimeoutError from None
        except httpx.HTTPError:
            raise CatalogError("provider_unavailable", f"Could not reach the Skill Registry at {self.server}.") from None
        body = b"".join(chunks)
        if response.status_code != 200:
            raise _refusal(response.status_code, response.headers.get("retry-after", ""), body)
        return body


def _refusal(status: int, retry_after: str, body: bytes) -> CatalogError:
    try:
        errors = json.loads(body).get("errors") or [{}]
        code = str(errors[0].get("code") or "")
    except (ValueError, AttributeError, LookupError, TypeError):
        code = ""
    if code in _ERRORS:
        return CatalogError(*_ERRORS[code])
    if status == 401:
        return CatalogError("sign_in_required", f"The Skill Registry did not accept your sign-in. {_SIGN_IN}")
    if status == 429:
        wait = f"in {retry_after} seconds" if retry_after.isdigit() else "in a minute"
        return CatalogError("busy", f"Too many requests to the Skill Registry. Try again {wait}.")
    if status == 404:
        return CatalogError("provider_unavailable", "This NocoBase server has no Skill Registry (plugin-skill-registry).")
    return CatalogError("provider_unavailable", f"The Skill Registry answered with HTTP {status}.")
