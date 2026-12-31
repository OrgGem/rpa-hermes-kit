"""The HTTP proxy Hermes goes out through when it cannot learn the computer's own.

``proxy.conf`` holds ``key = value`` lines, in the same two places as ``registries.conf``: the kit's
file beside the app folder and ``<Hermes root>/proxy.conf``, which wins line by line. ``apply`` turns
them into the variables Python, curl, uv, npm and git already read, so this process and everything it
starts agree. A proxy the user set in the environment or in ``.env`` wins. The kit's file ships inside
the zip, so a login is only accepted from the machine's own file.

Stdlib only, and light: the bootstrap reads this at every start, before any dependency exists.
"""
from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import dataclass
import re
import urllib.parse

from pm.registries import assignments, config_files

FILE_NAME = "proxy.conf"
KEYS = ("proxy", "username", "password", "no_proxy")
_LOGIN = ("username", "password")

PROXY_VARIABLES = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy")
_BYPASS_VARIABLES = ("NO_PROXY", "no_proxy")
_ANY_PROXY = ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY")
_DOTENV_PROXY = re.compile(r"^\s*(?:export\s+)?(?:https?|all)_proxy\s*=\s*[^\s#]", re.IGNORECASE | re.MULTILINE)
# Setup writes the same list before Python exists (setup-hermes.sh, setup-hermes.ps1).
LOCAL_BYPASS = ("localhost", "127.0.0.1", "::1", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", ".local")


class ProxyError(ValueError):
    """proxy.conf holds a line Hermes cannot use. The message never repeats a password."""


@dataclass(frozen=True)
class Proxy:
    url: str
    """With the login, percent-encoded."""
    bypass: tuple[str, ...]

    @property
    def shown(self) -> str:
        """The address without the login, for a person or a log."""
        return re.sub(r"//[^/@]*@", "//", self.url)


def _address(value: str, source: str) -> str:
    try:
        url = urllib.parse.urlsplit(value if "://" in value else f"http://{value}")
        port = url.port
    except ValueError:
        url, port = None, None
    if url is not None and "@" in url.netloc:
        raise ProxyError(f"{source}: write the login as username = and password = lines, not inside the address")
    if url is None or url.scheme != "http" or not url.hostname or port is None:
        raise ProxyError(f"{source}: proxy must look like http://host:port")
    return url.netloc


def load() -> Proxy | None:
    kit_file, machine_file = config_files(FILE_NAME)
    settings: dict[str, str] = {}
    for path in (kit_file, machine_file):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            continue
        for number, key, value in assignments(text, str(path), KEYS, ProxyError):
            if key in _LOGIN and path == kit_file:
                raise ProxyError(f"{path}:{number}: this file ships in the zip; put {key} in {machine_file}")
            settings[key] = _address(value, f"{path}:{number}") if key == "proxy" else value
    if "proxy" not in settings:
        return None
    login = ""
    if username := settings.get("username"):
        login = urllib.parse.quote(username, safe="")
        if password := settings.get("password"):
            login += ":" + urllib.parse.quote(password, safe="")
        login += "@"
    # httpx and urllib read ``.example.com`` as every subdomain; ``*.example.com`` only some clients do.
    own = (entry.removeprefix("*") if entry.startswith("*.") else entry
           for entry in re.split(r"[\s,]+", settings.get("no_proxy", "")) if entry)
    return Proxy(f"http://{login}{settings['proxy']}", tuple(dict.fromkeys((*LOCAL_BYPASS, *own))))


def _set_in_dotenv() -> bool:
    """``.env`` is loaded later and replaces only the spelling it uses, so it must be known now."""
    from hermes_constants import get_hermes_home

    try:
        return bool(_DOTENV_PROXY.search((get_hermes_home() / ".env").read_text(encoding="utf-8-sig", errors="replace")))
    except OSError:
        return False


def apply(environ: MutableMapping[str, str]) -> None:
    proxy = load()
    present = {name.upper() for name, value in environ.items() if value}
    if proxy is None or present.intersection(_ANY_PROXY) or _set_in_dotenv():
        return
    own = [entry for name in _BYPASS_VARIABLES for entry in re.split(r"[\s,]+", environ.get(name, "")) if entry]
    bypass = "*" if "*" in (*own, *proxy.bypass) else ",".join(dict.fromkeys((*own, *proxy.bypass)))
    environ.update(dict.fromkeys(PROXY_VARIABLES, proxy.url) | dict.fromkeys(_BYPASS_VARIABLES, bypass))
    environ.setdefault("NODE_USE_ENV_PROXY", "1")  # Node's own fetch and https ignore the variables without it


def applied(environ: Mapping[str, str]) -> dict[str, str]:
    """The variables in *environ* that came from proxy.conf, for a child whose environment is filtered
    (an ``npx`` or ``uvx`` MCP server): without them it cannot reach anything."""
    proxy = load()
    if proxy is None or environ.get(PROXY_VARIABLES[0]) != proxy.url:
        return {}
    names = (*PROXY_VARIABLES, *_BYPASS_VARIABLES, "NODE_USE_ENV_PROXY")
    return {name: environ[name] for name in names if name in environ}
