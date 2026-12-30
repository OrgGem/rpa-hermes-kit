"""The OIDC requests of the sign-in: discovery, token endpoint, revocation.

A public client: no secret exists, PKCE proves the login. Tokens and codes are never logged.
"""

from __future__ import annotations

import base64
import json
import threading
import time
from dataclasses import dataclass
from typing import Any, Mapping

from .settings import Settings, error, require_secure_url

_TIMEOUT = 20.0
_DISCOVERY_TTL = 3600.0
_discovery: dict[str, tuple[float, Endpoints]] = {}
_discovery_lock = threading.Lock()


@dataclass(frozen=True)
class Endpoints:
    authorize: str
    token: str
    revoke: str


def _http(method: str, url: str, **kwargs: Any):
    from hermes_cli.auth import _default_verify
    from hermes_cli.auth_constants import httpx

    try:
        return httpx.request(method, url, timeout=_TIMEOUT, verify=_default_verify(), **kwargs)
    except httpx.HTTPError as exc:
        raise error(f"Could not reach {url}: {type(exc).__name__}", "internal_llm_unreachable") from exc


def _json(response: Any) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def discover(issuer: str) -> Endpoints:
    with _discovery_lock:
        cached = _discovery.get(issuer)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    url = f"{issuer}/.well-known/openid-configuration"
    response = _http("GET", url, headers={"Accept": "application/json"})
    document = _json(response)
    if response.status_code != 200 or not document:
        raise error(f"{url} did not return an OpenID configuration (HTTP {response.status_code}). Check the server "
                    "address and that its OIDC provider is enabled.", "internal_llm_discovery_failed")
    published = str(document.get("issuer") or "").rstrip("/")
    if published != issuer:
        raise error(f"The server at {issuer} calls itself {published or '(nothing)'}. Use that address in the "
                    "settings, or fix the server's public URL.", "internal_llm_issuer_mismatch")
    endpoints = Endpoints(
        authorize=require_secure_url(str(document.get("authorization_endpoint") or ""), "authorization_endpoint"),
        token=require_secure_url(str(document.get("token_endpoint") or ""), "token_endpoint"),
        revoke=str(document.get("revocation_endpoint") or ""),
    )
    with _discovery_lock:
        _discovery[issuer] = (time.monotonic() + _DISCOVERY_TTL, endpoints)
    return endpoints


def _claims(id_token: str) -> dict[str, Any]:
    """The ID token's payload. It came straight from the token endpoint over TLS, which OIDC Core 3.1.3.7
    accepts in place of checking the signature; the claims themselves are checked by :func:`identity`."""
    try:
        payload = id_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError):
        return {}
    return claims if isinstance(claims, dict) else {}


def identity(settings: Settings, id_token: str, nonce: str) -> dict[str, str]:
    """``{sub, label}`` of the person who signed in, after the ID token's claims check out."""
    claims = _claims(id_token)
    audience = claims.get("aud")
    audiences = audience if isinstance(audience, list) else [audience]
    expires = claims.get("exp")
    if (str(claims.get("iss") or "").rstrip("/") != settings.issuer or settings.client_id not in audiences
            or not claims.get("sub") or claims.get("nonce") != nonce
            or not isinstance(expires, (int, float)) or expires < time.time() - 300):
        raise error("The server's ID token does not belong to this sign-in.", "internal_llm_id_token_invalid")
    label = next((str(claims[key]).strip() for key in ("email", "preferred_username", "name") if claims.get(key)), "")
    return {"sub": str(claims["sub"]), "label": label}


def request_token(settings: Settings, grant: Mapping[str, str]) -> dict[str, Any]:
    """POST one grant. The server's own ``error`` becomes the error code: ``invalid_grant`` tells the
    credential pool that the sign-in is over."""
    form = {**grant, "client_id": settings.client_id}
    form.pop("nonce", None)
    if settings.resource:
        form["resource"] = settings.resource
    response = _http("POST", discover(settings.issuer).token, data=form, headers={"Accept": "application/json"})
    body = _json(response)
    if response.status_code >= 400:
        reason = str(body.get("error") or "")
        detail = str(body.get("error_description") or reason or f"HTTP {response.status_code}")
        raise error(f"{settings.name} refused the sign-in: {detail}", reason or "internal_llm_token_failed")
    return body


def revoke(settings: Settings, refresh_token: str) -> bool:
    """End the grant on the server. False = it stays valid there until it expires."""
    url = discover(settings.issuer).revoke
    if not url:
        return False
    require_secure_url(url, "revocation_endpoint")
    form = {"token": refresh_token, "token_type_hint": "refresh_token", "client_id": settings.client_id}
    return _http("POST", url, data=form).status_code < 400
