"""Sending one operation as an HTTP request."""

from __future__ import annotations

import base64
import json
import mimetypes
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from agent.proxy_bypass import should_bypass_proxy

from .manual import PATH_PARAM, Operation, UtcpError, check_address, fill

MAX_BYTES = 20 * 1024 * 1024
_ERROR_CHARS = 4000
_MAX_REDIRECTS = 5
_tokens: dict[tuple, tuple[str, float]] = {}
_tokens_lock = threading.Lock()


@dataclass(frozen=True)
class Response:
    status: int
    content_type: str
    body: bytes
    encoding: str

    @property
    def text(self) -> str:
        return self.body.decode(self.encoding, errors="replace")


@dataclass(frozen=True)
class Limits:
    allow_http: bool = False
    timeout: float = 120.0


def _client(url: str, limits: Limits) -> httpx.Client:
    from hermes_cli.auth import _default_verify

    return httpx.Client(timeout=limits.timeout, verify=_default_verify(), follow_redirects=False,
                        trust_env=not should_bypass_proxy(url))


def request(method: str, url: str, limits: Limits, **kwargs: Any) -> Response:
    """One request. Redirects are followed on the same server only: the credentials belong to it."""
    check_address(url, allow_http=limits.allow_http)
    origin = urlsplit(url)
    host = origin.hostname
    try:
        with _client(url, limits) as client:
            pending = client.build_request(method, url, **kwargs)
            for _ in range(_MAX_REDIRECTS + 1):
                response = client.send(pending, stream=True)
                try:
                    if response.next_request is None:
                        return _read(response)
                    pending = response.next_request
                finally:
                    response.close()
                target = urlsplit(str(pending.url))
                upgraded = (origin.scheme, target.scheme) == ("http", "https") and target.hostname == host
                if target[:2] != origin[:2] and not upgraded:
                    raise UtcpError(f"{origin.netloc} redirected to {target.scheme}://{target.netloc}. "
                                    "Not followed, to keep the credentials on the server they are for.")
            raise UtcpError(f"{host} redirected more than {_MAX_REDIRECTS} times")
    except httpx.TimeoutException as exc:
        raise UtcpError(f"{host} did not answer within {limits.timeout:g} seconds") from exc
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise UtcpError(f"could not reach {host}: {exc or type(exc).__name__}") from exc


def _read(response: httpx.Response) -> Response:
    chunks, size = [], 0
    for chunk in response.iter_bytes():
        size += len(chunk)
        if size > MAX_BYTES:
            raise UtcpError(f"the answer is larger than {MAX_BYTES // 1024 // 1024} MB")
        chunks.append(chunk)
    kind = response.headers.get("content-type", "").split(";")[0].strip().lower()
    return Response(response.status_code, kind, b"".join(chunks), response.charset_encoding or "utf-8")


def _basic(user: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


def _oauth_token(auth: dict[str, Any], limits: Limits, *, renew: bool = False) -> str:
    key = tuple(auth.get(name) for name in ("token_url", "client_id", "client_secret", "scope"))
    with _tokens_lock:
        token, expires = _tokens.get(key, ("", 0.0))
    if token and not renew and time.time() < expires:
        return token
    form = {"grant_type": "client_credentials", **({"scope": auth["scope"]} if auth.get("scope") else {})}
    login = {"client_id": auth["client_id"], "client_secret": auth["client_secret"]}
    # Servers accept the client's credentials in the form, in a Basic header, or only one of them.
    answer = request("POST", auth["token_url"], limits, data={**form, **login})
    if answer.status in (400, 401):
        answer = request("POST", auth["token_url"], limits, data=form,
                         headers={"Authorization": _basic(*login.values())})
    try:
        data = json.loads(answer.text)
        token = data["access_token"]
        lifetime = float(data.get("expires_in") or 300)
    except (ValueError, KeyError, TypeError) as exc:
        raise UtcpError(f"{urlsplit(auth['token_url']).hostname} did not issue a token (HTTP {answer.status}): "
                        f"{answer.text[:300]}") from exc
    with _tokens_lock:
        _tokens[key] = (token, time.time() + lifetime * 0.9)
    return token


def _url(template: str, args: dict[str, Any]) -> str:
    """*template* with its ``{name}`` parts taken out of *args*."""
    def replace(match) -> str:
        name = match[1]
        value = args.pop(name, None)
        if value is None or str(value) in ("", ".", ".."):
            raise UtcpError(f"{name} is required and must name one item")
        return quote(str(value), safe="")

    return PATH_PARAM.sub(replace, template)


def _query_value(value: Any) -> Any:
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return [_query_value(item) for item in value] if isinstance(value, list) else value


def build(operation: Operation, args: dict[str, Any], api: str) -> tuple[str, dict[str, Any], dict[str, Any] | None]:
    """``(url, httpx arguments, oauth2 settings)``. Variables are filled before the model's
    arguments go in, so an argument can never pull a secret out."""
    call = fill({"url": operation.url, "headers": operation.headers, "auth": operation.auth}, api)
    args = {name: value for name, value in args.items() if value is not None}
    url = _url(call["url"], args)
    headers = dict(call["headers"])
    for name in operation.header_fields:
        if name in args:
            headers[name] = str(args.pop(name))
    kwargs: dict[str, Any] = {"headers": headers}
    if operation.body_field and operation.body_field in args:
        body = args.pop(operation.body_field)
        headers.setdefault("Content-Type", operation.content_type)
        if "json" in operation.content_type:
            kwargs["content"] = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, dict):
            kwargs["data"] = {name: _query_value(value) for name, value in body.items()}
        else:
            kwargs["content"] = str(body).encode()
    query = {name: _query_value(value) for name, value in args.items()}
    auth = call["auth"] or {}
    if auth.get("auth_type") == "basic":
        headers["Authorization"] = _basic(auth["username"], auth["password"])
    elif auth.get("auth_type") == "api_key":
        name, value = auth.get("var_name") or "X-Api-Key", auth["api_key"]
        place = auth.get("location") or "header"
        if place == "query":
            query[name] = value
        elif place == "cookie":
            headers["Cookie"] = f"{name}={value}"
        else:
            headers[name] = value
    if query:
        kwargs["params"] = httpx.QueryParams(urlsplit(url).query).merge(query)
    return url, kwargs, auth if auth.get("auth_type") == "oauth2" else None


def call(operation: Operation, args: dict[str, Any], api: str, limits: Limits, confirm=None) -> Response:
    """Send *operation*. *confirm* runs once everything but the user's go-ahead is settled."""
    url, kwargs, oauth = build(operation, args, api)
    check_address(url, allow_http=limits.allow_http)
    if confirm is not None:
        confirm()
    if oauth:
        kwargs["headers"]["Authorization"] = f"Bearer {_oauth_token(oauth, limits)}"
    response = request(operation.method, url, limits, **kwargs)
    if oauth and response.status == 401:
        kwargs["headers"]["Authorization"] = f"Bearer {_oauth_token(oauth, limits, renew=True)}"
        response = request(operation.method, url, limits, **kwargs)
    return response


def readable(response: Response) -> Any:
    """What the model gets: parsed JSON, text, or the path of a saved file."""
    kind = response.content_type
    if not response.body:
        return None
    if "json" in kind or not kind:
        try:
            return json.loads(response.text)
        except ValueError:
            return response.text
    if kind.startswith("text/") or "xml" in kind or "yaml" in kind or "javascript" in kind:
        return response.text
    from hermes_constants import get_hermes_home

    folder = get_hermes_home() / "cache" / "utcp"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex[:12]}{mimetypes.guess_extension(kind) or '.bin'}"
    path.write_bytes(response.body)
    return {"saved_to": str(path), "content_type": kind, "bytes": len(response.body)}


def error_text(response: Response) -> str:
    return f"HTTP {response.status}: {response.text[:_ERROR_CHARS].strip() or 'no details'}"
