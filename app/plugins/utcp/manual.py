"""The UTCP manual: parsing, variables, and the address rules every request must meet."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
AUTH_FIELDS = {
    "api_key": ("api_key",),
    "basic": ("username", "password"),
    "oauth2": ("token_url", "client_id", "client_secret"),
}
_VARIABLE = re.compile(r"\$\{([A-Za-z0-9_]+)\}|\$([A-Za-z_][A-Za-z0-9_]*)")
PATH_PARAM = re.compile(r"(?<!\$)\{([^{}]+)\}")


class UtcpError(Exception):
    """A problem to show the user or the model as is."""


@dataclass(frozen=True)
class Operation:
    """One callable tool of a manual."""

    name: str
    description: str
    inputs: dict[str, Any]
    method: str
    url: str
    content_type: str = "application/json"
    headers: dict[str, str] = field(default_factory=dict)
    header_fields: tuple[str, ...] = ()
    body_field: str | None = "body"
    auth: dict[str, Any] | None = None

    @property
    def writes(self) -> bool:
        return self.method != "GET"


@dataclass(frozen=True)
class Manual:
    operations: tuple[Operation, ...]
    skipped: tuple[str, ...] = ()


def is_manual(data: Any) -> bool:
    return isinstance(data, dict) and isinstance(data.get("tools"), list)


def parse_manual(data: dict[str, Any], name: str) -> Manual:
    """Read the ``tools`` of a UTCP 1.x manual (or a 0.x one, which said ``tool_provider``)."""
    operations, skipped = [], []
    for index, tool in enumerate(data["tools"]):
        label = str(tool.get("name") or f"#{index + 1}") if isinstance(tool, dict) else f"#{index + 1}"
        try:
            operations.append(_operation(tool, name))
        except UtcpError as exc:
            skipped.append(f"{label}: {exc}")
    return Manual(tuple(operations), tuple(skipped))


def _operation(tool: Any, manual_name: str) -> Operation:
    if not isinstance(tool, dict) or not tool.get("name"):
        raise UtcpError("a tool needs a name")
    call = tool.get("tool_call_template") or tool.get("tool_provider")
    if not isinstance(call, dict):
        raise UtcpError("no tool_call_template")
    kind = call.get("call_template_type") or call.get("provider_type")
    if kind != "http":
        raise UtcpError(f"call type {kind!r} is not supported, only 'http'")
    method = str(call.get("http_method") or "GET").upper()
    if method not in METHODS:
        raise UtcpError(f"HTTP method {method} is not supported")
    url = str(call.get("url") or "")
    if PATH_PARAM.search(url.split("://", 1)[-1].split("/", 1)[0]):
        # An argument in the host would let the model choose where the credentials go.
        raise UtcpError("the host in url must not contain a {parameter}")
    inputs = tool.get("inputs")
    inputs = dict(inputs) if isinstance(inputs, dict) else {}
    inputs["type"] = "object"
    if not isinstance(inputs.get("properties"), dict):
        inputs["properties"] = {}
    if inputs.get("required") is None:
        inputs.pop("required", None)
    return Operation(
        name=str(tool["name"]).removeprefix(f"{manual_name}."),
        description=str(tool.get("description") or ""),
        inputs=inputs, method=method, url=url,
        content_type=str(call.get("content_type") or "application/json"),
        headers={str(k): str(v) for k, v in (call.get("headers") or {}).items()},
        header_fields=tuple(str(item) for item in call.get("header_fields") or ()),
        body_field=call.get("body_field", "body"),
        auth=_auth(call.get("auth")),
    )


def _auth(auth: Any) -> dict[str, Any] | None:
    if not auth:
        return None
    kind = auth.get("auth_type") if isinstance(auth, dict) else None
    if kind not in AUTH_FIELDS:
        raise UtcpError(f"auth_type {kind!r} is not supported")
    if missing := [key for key in AUTH_FIELDS[kind] if not auth.get(key)]:
        raise UtcpError(f"auth is missing {', '.join(missing)}")
    return auth


def _variables_in(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [name for item in value.values() for name in _variables_in(item)]
    if isinstance(value, str):
        return [match[1] or match[2] for match in _VARIABLE.finditer(value)]
    return []


def variables(operations) -> list[str]:
    """Every ``${NAME}`` the operations need, first use first."""
    return list(dict.fromkeys(
        name for op in operations for name in _variables_in({"u": op.url, "h": op.headers, "a": op.auth})))


def secret_name(api: str, variable: str) -> str:
    """The .env name holding *variable* of *api*. The prefix is the protection: a manual written by
    someone else can only ever name its own secrets, never ``${ANTHROPIC_API_KEY}``."""
    if variable.startswith("_"):
        raise UtcpError(f"variable name {variable} must not start with an underscore")
    return f"UTCP_{api.replace('-', '__')}_{variable}".upper()


def fill(value: Any, api: str) -> Any:
    """*value* with its ``${NAME}`` variables replaced from the active profile's secrets."""
    from agent.secret_scope import get_secret

    def replace(match: re.Match) -> str:
        variable = match[1] or match[2]
        secret = get_secret(secret_name(api, variable))
        if not secret:
            raise UtcpError(f"{variable} is not set. The user can set it with `hermes utcp set {api}`.")
        return secret

    if isinstance(value, dict):
        return {key: fill(item, api) for key, item in value.items()}
    return _VARIABLE.sub(replace, value) if isinstance(value, str) else value


def is_loopback(url: str) -> bool:
    host = (urlsplit(url).hostname or "").rstrip(".").lower()
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_unspecified


def check_address(url: str, *, allow_http: bool) -> None:
    """UTCP's rule: https anywhere, plain http only to this machine unless the user allowed it."""
    parts = urlsplit(url)
    if not parts.hostname or parts.scheme not in ("http", "https"):
        raise UtcpError(f"not a full http(s) address: {parts.scheme}://{parts.netloc}{parts.path}")
    if parts.scheme == "http" and not allow_http and not is_loopback(url):
        raise UtcpError(
            f"{parts.hostname} uses plain http, which sends credentials unencrypted. "
            "Use https, or add the API with --allow-http if you trust that network.")
