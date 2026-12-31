"""The gateway's live model list, as the signed-in account may use it."""

from __future__ import annotations

import logging
import time
from typing import Any

from agent.proxy_bypass import should_bypass_proxy
from hermes_cli.auth_constants import AuthError

from .settings import PROVIDER, is_configured, load_settings

logger = logging.getLogger(__name__)
_TTL = 300.0
_rows: dict[tuple[str, str], tuple[float, list[dict[str, Any]]]] = {}


def role_headers(base_url: str) -> dict[str, str] | None:
    if not is_configured():
        return None
    settings = load_settings()
    if not settings.role or base_url.rstrip("/") != settings.base_url:
        return None
    return {"X-Role": settings.role}


def _signed_in() -> tuple[str, str]:
    from agent.credential_pool import load_pool

    entry = load_pool(PROVIDER).select()
    return (entry.runtime_api_key, entry.runtime_base_url or "") if entry is not None else ("", "")


def _fetch(api_key: str, base_url: str, timeout: float) -> list[dict[str, Any]]:
    from hermes_cli.auth import _default_verify
    from hermes_cli.auth_constants import httpx

    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", **(role_headers(base_url) or {})}
    response = httpx.get(f"{base_url}/models", headers=headers, timeout=timeout, verify=_default_verify(),
                         trust_env=not should_bypass_proxy(base_url))
    response.raise_for_status()
    data = response.json().get("data")
    return [row for row in data or [] if isinstance(row, dict) and row.get("id")]


def _catalog(api_key: str | None, base_url: str | None, timeout: float) -> list[dict[str, Any]] | None:
    from hermes_cli.auth_constants import httpx

    try:
        if not api_key or not base_url:
            api_key, base_url = _signed_in()
        if not api_key or not base_url:
            return None
        return _fetch(api_key, base_url.rstrip("/"), timeout)
    except (httpx.HTTPError, AuthError, ValueError, AttributeError) as exc:
        logger.warning("Could not list the models of %s: %s", PROVIDER, exc)
        return None


def list_models(*, api_key: str | None, base_url: str | None, timeout: float) -> list[str] | None:
    from hermes_cli.chat_catalog import chat_catalog_ids

    rows = _catalog(api_key, base_url, timeout)
    return None if rows is None else chat_catalog_ids(rows)


def context_length(model: str, *, api_key: str, base_url: str) -> int | None:
    """The administrator's context window for *model*, when one is set in NocoBase."""
    key = (base_url.rstrip("/"), api_key)
    expires, rows = _rows.get(key, (0.0, []))
    if expires <= time.monotonic():
        rows = _catalog(api_key, base_url, 8.0) or []
        _rows.clear()  # a rotated token is a new key; keep only the current one
        _rows[key] = (time.monotonic() + _TTL, rows)
    row = next((row for row in rows if row["id"] == model), {})
    window = row.get("context_window") or row.get("context_length")
    return window if isinstance(window, int) and window > 0 else None
