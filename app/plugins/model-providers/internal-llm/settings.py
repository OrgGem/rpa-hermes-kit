"""Where the organization's OIDC provider and LLM gateway live, read from config each time.

``defaults.yaml`` (shipped with the app) is overlaid by the ``internal_llm:`` section of the active
profile's config.yaml. One process serves many profiles, so nothing here is cached per process.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

from hermes_cli.auth_constants import AuthError

PROVIDER = "internal-llm"
CONFIG_KEY = "internal_llm"
DEFAULT_SCOPES = ("openid", "profile", "email", "offline_access", "api")
_LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})


def error(message: str, code: str) -> AuthError:
    return AuthError(message, provider=PROVIDER, code=code)


@dataclass(frozen=True)
class Settings:
    name: str
    issuer: str
    client_id: str
    base_url: str
    resource: str
    scopes: tuple[str, ...]
    redirect_port: int
    role: str


@lru_cache(maxsize=1)
def shipped_defaults() -> dict[str, Any]:
    import hermes_yaml as yaml  # the interpreters that only list providers have no PyYAML

    data = yaml.safe_load(Path(__file__).with_name("defaults.yaml").read_text(encoding="utf-8-sig"))
    return data if isinstance(data, dict) else {}


def display_name() -> str:
    return _text(shipped_defaults(), "name") or "Internal LLM"


def _text(values: Mapping[str, Any], key: str) -> str:
    return str(values.get(key) or "").strip()


def _merged() -> dict[str, Any]:
    from hermes_cli.config import load_config_readonly

    own = load_config_readonly().get(CONFIG_KEY)
    return {**shipped_defaults(), **(own if isinstance(own, dict) else {})}


def is_configured() -> bool:
    values = _merged()
    located = _text(values, "server_url") or (_text(values, "issuer") and _text(values, "base_url"))
    return bool(located and _text(values, "client_id"))


def require_secure_url(url: str, label: str) -> str:
    """Tokens travel to this URL: https only, except a loopback development server."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").lower()
        _ = parts.port
    except ValueError as exc:
        raise error(f"{label} is not a valid URL: {url}", "internal_llm_config_invalid") from exc
    if not host or parts.username or parts.password or not (
            parts.scheme == "https" or (parts.scheme == "http" and host in _LOOPBACK)):
        raise error(f"{label} must be an https:// address: {url}", "internal_llm_config_invalid")
    return url


def _scopes(value: Any) -> tuple[str, ...]:
    names = value if isinstance(value, (list, tuple)) else str(value or "").split()
    return tuple(dict.fromkeys(str(name).strip() for name in names if str(name).strip())) or DEFAULT_SCOPES


def _port(value: Any) -> int:
    try:
        port = int(value or 0)
    except (TypeError, ValueError):
        port = -1
    if not 0 <= port <= 65535:
        raise error(f"{CONFIG_KEY}.redirect_port must be a port number, not {value!r}.", "internal_llm_config_invalid")
    return port


def load_settings() -> Settings:
    """The active profile's settings; raises with the exact fix when something required is missing."""
    from hermes_constants import display_hermes_home

    values = _merged()
    server = _text(values, "server_url").rstrip("/")
    if server:
        require_secure_url(server, f"{CONFIG_KEY}.server_url")
        server = server.removesuffix("/oidc").removesuffix("/api")  # an issuer pasted here still finds the server
    issuer = _text(values, "issuer") or (f"{server}/api" if server else "")
    base_url = _text(values, "base_url") or (f"{server}/api/ai-llm/v1" if server else "")
    client_id = _text(values, "client_id")
    missing = [name for name, value in (("server_url", issuer and base_url), ("client_id", client_id)) if not value]
    if missing:
        commands = " and ".join(f"`hermes config set {CONFIG_KEY}.{name} <value>`" for name in missing)
        raise error(f"{values.get('name') or display_name()} is not set up yet. Run {commands} "
                    f"(or edit {CONFIG_KEY}: in {display_hermes_home()}/config.yaml), then sign in again.",
                    "internal_llm_not_configured")
    # A NocoBase token only opens the API when it is minted for this exact resource. Other servers may reject
    # an unknown parameter, so without server_url it is sent only when configured.
    resource = _text(values, "resource") if "resource" in values else (
        f"{issuer.rstrip('/')}/" if server and not _text(values, "issuer") else "")
    return Settings(
        name=_text(values, "name") or display_name(),
        issuer=require_secure_url(issuer, f"{CONFIG_KEY}.issuer").rstrip("/"), client_id=client_id,
        base_url=require_secure_url(base_url, f"{CONFIG_KEY}.base_url").rstrip("/"), resource=resource,
        scopes=_scopes(values.get("scopes")), redirect_port=_port(values.get("redirect_port")),
        role=_text(values, "role"),
    )
