"""Sign-in, refresh, status and sign-out of the internal LLM account.

The browser flow, callback listener and single-use refresh-token locking are Hermes' own
(``hermes_cli.auth_oauth_pkce_plugin``). Tokens live in the active profile's credential pool; each row
keeps the LLM address it was issued for, so editing the config never sends a token to another server.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Mapping

from hermes_cli.auth_constants import AuthError

from . import oidc
from .settings import PROVIDER, Settings, display_name, error, is_configured, load_settings

logger = logging.getLogger(__name__)
SIGN_IN = f"hermes auth add {PROVIDER}"


def _pkce_config(settings: Settings, identity: dict[str, str], *, timeout: float | None = None):
    from hermes_cli.auth_oauth_pkce_plugin import DEFAULT_OAUTH_TIMEOUT_SECONDS, OAuthPKCEConfig

    def token_request(grant: dict[str, str]) -> Mapping[str, Any]:
        body = oidc.request_token(settings, grant)
        if grant.get("grant_type") == "authorization_code" and "openid" in settings.scopes:
            identity.update(oidc.identity(settings, str(body.get("id_token") or ""), grant.get("nonce") or ""))
        return body

    endpoints = oidc.discover(settings.issuer)
    extra = {"resource": settings.resource} if settings.resource else {}
    if "offline_access" in settings.scopes:
        extra["prompt"] = "consent"  # without it the server silently drops offline_access
    return OAuthPKCEConfig(
        client_id=settings.client_id, authorize_url=endpoints.authorize, token_url=endpoints.token,
        scopes=settings.scopes, redirect_port=settings.redirect_port, extra_authorize_params=extra,
        timeout_seconds=timeout or DEFAULT_OAUTH_TIMEOUT_SECONDS, label=settings.name,
        token_request=token_request, oidc_nonce=True, close_tab=True,
    )


def _own_rows() -> list[dict[str, Any]]:
    """This profile's own rows; a named profile may also read the default profile's, which are not its to change."""
    from hermes_cli.web_server_oauth import own_credential_pool

    return [row for row in own_credential_pool(PROVIDER) if isinstance(row, dict)]


def _remove_rows(ids: set[str]) -> int:
    from agent.credential_pool import load_pool

    pool = load_pool(PROVIDER)
    positions = [index for index, entry in enumerate(pool.entries(), start=1) if entry.id in ids]
    for index in reversed(positions):
        pool.remove_index(index)
    return len(positions)


def _save(settings: Settings, tokens: Mapping[str, Any], identity: Mapping[str, str]) -> str:
    from agent.credential_pool import AUTH_TYPE_OAUTH, PooledCredential, load_pool
    from hermes_cli.auth_oauth_pkce_plugin import POOL_SOURCE

    label, sub = identity.get("label") or settings.name, identity.get("sub", "")
    # Signing in again replaces this account's row, and drops rows of a server the config no longer names.
    _remove_rows({str(row.get("id")) for row in _own_rows()
                  if row.get("issuer") != settings.issuer or row.get("client_id") != settings.client_id
                  or (sub and row.get("sub") == sub)})
    load_pool(PROVIDER).add_entry(PooledCredential(
        provider=PROVIDER, id=uuid.uuid4().hex[:6], label=label, auth_type=AUTH_TYPE_OAUTH, priority=0,
        source=POOL_SOURCE, base_url=settings.base_url, **tokens,
        extra={"sub": sub, "issuer": settings.issuer, "client_id": settings.client_id}))
    return label


def start_pkce_login() -> dict[str, Any]:
    """Desktop's sign-in button."""
    from hermes_cli.auth_oauth_pkce_plugin import start_pkce_session

    try:
        settings, identity = load_settings(), {}
        oidc.check_client(settings)
    except AuthError as exc:
        exc.retryable = exc.code == "internal_llm_unreachable"  # anything else is a setting to fix
        raise
    session = start_pkce_session(PROVIDER, _pkce_config(settings, identity))
    return {"session": session,
            "on_complete": lambda tokens: {"account_email": _save(settings, tokens, identity)}}


def _add(args: Any) -> None:
    from hermes_cli.auth_oauth_pkce_plugin import OAuthLoginCancelled, login

    settings, identity = load_settings(), {}
    oidc.check_client(settings)
    timeout = float(getattr(args, "timeout", None) or 0)
    try:
        tokens = login(PROVIDER, _pkce_config(settings, identity, timeout=timeout if timeout > 0 else None),
                       open_browser=not getattr(args, "no_browser", False),
                       manual_callback_reader=getattr(args, "manual_callback_reader", None))
    except OAuthLoginCancelled as exc:
        print(exc)
        return
    label = _save(settings, tokens, identity)
    print(f"Signed in to {settings.name} as {label}. Pick a model with `hermes model`.")


def account_status() -> dict[str, Any]:
    """The sign-in card's status: no network."""
    from hermes_cli.auth_plugin_providers import get_plugin_oauth_auth_status

    signed_out = {"logged_in": False, "source": None}
    status = get_plugin_oauth_auth_status(PROVIDER)
    # An expired access token with a live refresh token is renewed on the next request.
    if not (status.get("logged_in") or status.get("needs_refresh")):
        return signed_out
    from agent.credential_pool import STATUS_DEAD, load_pool

    # A sign-in the server ended is dead even while its last access token has not reached its expiry.
    live = [entry for entry in load_pool(PROVIDER).entries() if entry.last_status != STATUS_DEAD]
    if not live:
        return signed_out
    label = live[0].label or display_name()
    return {"logged_in": True, "source": PROVIDER, "source_label": label, "account_email": label,
            "inherited_from_default": not _own_rows()}


def _print_status() -> None:
    if not is_configured():
        try:
            load_settings()
        except AuthError as exc:
            print(exc)
        return
    settings, status = load_settings(), account_status()
    state = f"signed in as {status['source_label']}" if status["logged_in"] else f"signed out, run `{SIGN_IN}`"
    print(f"{settings.name}: {state}\n  issuer: {settings.issuer}\n  client: {settings.client_id}\n"
          f"  llm: {settings.base_url}")


def disconnect_account(*, mode: str = "disconnect", sub: str | None = None) -> dict[str, Any]:
    """Revoke this profile's sign-ins on the server and forget them here. Removal never waits on the server."""
    rows = [row for row in _own_rows() if sub in (None, "", row.get("sub"), row.get("id"), row.get("label"))]
    if not rows:
        return {"removed_subs": [], "removed_pool_entries": 0, "revoked": False,
                "inherited_from_default": bool(account_status()["logged_in"])}
    revoked = False
    try:
        settings = load_settings()
        for row in rows:
            if row.get("refresh_token") and row.get("issuer") == settings.issuer:
                revoked = oidc.revoke(settings, str(row["refresh_token"])) or revoked
    except AuthError as exc:
        logger.warning("Signed out of %s here, but the server did not confirm it: %s", PROVIDER, exc)
    removed = _remove_rows({str(row.get("id")) for row in rows})
    return {"removed_subs": [str(row.get("sub") or "") for row in rows], "removed_pool_entries": removed,
            "revoked": revoked}


def _logout(args: Any) -> None:
    outcome = disconnect_account(sub=getattr(args, "sub", None))
    if outcome.get("inherited_from_default"):
        print("This profile uses the default profile's sign-in. Sign out there.")
    elif not outcome["removed_pool_entries"]:
        print(f"{display_name()}: not signed in.")
    else:
        note = "" if outcome["revoked"] else " The server could not be told; that sign-in ends there when it expires."
        print(f"Signed out of {display_name()}.{note}")


def auth_handler(action: str, args: Any) -> bool:
    handlers = {"add": _add, "status": lambda _args: _print_status(), "logout": _logout, "disconnect": _logout}
    handler = handlers.get(action)
    if handler is None:
        return False  # `refresh` is the credential pool's own path, through refresh_credential
    handler(args)
    return True


def refresh_credential(entry: Any) -> Mapping[str, Any]:
    from hermes_cli.auth_oauth_pkce_plugin import pkce_refresh_credential

    settings, origin = load_settings(), entry.extra or {}
    if origin.get("issuer") != settings.issuer or origin.get("client_id") != settings.client_id:
        raise error(f"The {settings.name} settings changed since this sign-in. Run `{SIGN_IN}`.", "invalid_grant")
    return pkce_refresh_credential(_pkce_config(settings, {}))(entry)
