"""Package registries an organisation serves itself, for machines without internet access.

``registries.conf`` holds ``key = url`` lines. The kit ships one beside the app folder, and a
machine can override single keys in ``<Hermes root>/registries.conf``. ``apply`` turns them into
the variables npm, pip, uv, Electron and Playwright already read, so installs, builds and the
commands the agent runs agree; a variable the user set wins. Downloads PM makes itself go through
``mirrored``, and ``mirrored_lock`` points a uv.lock at the private index. Hashes never change:
a registry can serve the pinned bytes, not choose them.

Stdlib only: setup and the bootstrap read this before any dependency exists.
"""
from __future__ import annotations

import base64
from collections.abc import Iterator, Mapping, MutableMapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from html.parser import HTMLParser
import netrc
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request

FILE_NAME = "registries.conf"

# key -> the public address it stands in for.
PUBLIC = {
    "npm_registry": "https://registry.npmjs.org",
    "pypi_index": "https://pypi.org/simple",
    "node_mirror": "https://nodejs.org/dist",
    "github_mirror": "https://github.com",
    "chromium_mirror": "https://cdn.playwright.dev",
}
# Rewritten by PM's own downloader; npm has its rule in pm.index_config, PyPI its lock.
_DOWNLOADS = ("node_mirror", "github_mirror", "chromium_mirror")


class RegistriesError(ValueError):
    """registries.conf holds a line Hermes cannot use."""


def config_files() -> tuple[Path, ...]:
    """Lowest precedence first: the kit's own file, then this machine's."""
    from hermes_constants import get_default_hermes_root

    return Path(__file__).resolve().parents[2] / FILE_NAME, get_default_hermes_root() / FILE_NAME


def parse(text: str, source: str) -> dict[str, str]:
    settings = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = (part.strip() for part in line.partition("="))
        if not separator or key not in PUBLIC:
            raise RegistriesError(f"{source}:{number}: unknown setting {key!r}; use {', '.join(PUBLIC)}")
        if not value:
            continue
        url = urllib.parse.urlsplit(value)
        if url.scheme not in ("http", "https") or not url.hostname:
            raise RegistriesError(f"{source}:{number}: {key} must be an http(s) address")
        settings[key] = value.rstrip("/")
    return settings


def load() -> dict[str, str]:
    settings: dict[str, str] = {}
    for path in config_files():
        try:
            text = path.read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            continue
        settings.update(parse(text, str(path)))
    return settings


def variables(settings: Mapping[str, str]) -> Iterator[tuple[dict[str, str], tuple[str, ...]]]:
    """What each setting means to the tools: the variables to set, and the ones that, already set
    in any letter case, say the user chose for themselves."""
    if registry := settings.get("npm_registry"):
        names = ("NPM_CONFIG_REGISTRY", "pnpm_config_registry")  # pnpm 12 reads only its own prefix
        yield dict.fromkeys(names, registry + "/"), names
    if index := settings.get("pypi_index"):
        values = {"PIP_INDEX_URL": index, "UV_DEFAULT_INDEX": index}
        if index.startswith("http://"):
            values["PIP_TRUSTED_HOST"] = urllib.parse.urlsplit(index).netloc.rpartition("@")[2]
        yield values, ("PIP_INDEX_URL", "UV_DEFAULT_INDEX", "UV_INDEX_URL")
    if node := settings.get("node_mirror"):
        yield {"NVM_NODEJS_ORG_MIRROR": node}, ("NVM_NODEJS_ORG_MIRROR",)
    if github := settings.get("github_mirror"):
        python = f"{github}/astral-sh/python-build-standalone/releases/download"
        yield {"UV_PYTHON_INSTALL_MIRROR": python}, ("UV_PYTHON_INSTALL_MIRROR",)
        yield ({"ELECTRON_MIRROR": f"{github}/electron/electron/releases/download/"},
               ("ELECTRON_MIRROR", "NPM_CONFIG_ELECTRON_MIRROR"))
    if chromium := settings.get("chromium_mirror"):
        yield {"PLAYWRIGHT_DOWNLOAD_HOST": chromium}, ("PLAYWRIGHT_DOWNLOAD_HOST",)
    if settings:
        # A private registry usually has a certificate from the organisation's own authority,
        # which only the system's store knows.
        yield {"UV_SYSTEM_CERTS": "true"}, ("UV_NATIVE_TLS", "UV_SYSTEM_CERTS", "SSL_CERT_FILE")
        yield {"NODE_USE_SYSTEM_CA": "1"}, ("NODE_USE_SYSTEM_CA", "NODE_EXTRA_CA_CERTS")


def apply(environ: MutableMapping[str, str]) -> None:
    present = {name.upper() for name, value in environ.items() if value}
    for values, owned in variables(load()):
        if not present.intersection(name.upper() for name in owned):
            environ.update(values)


def applied(environ: Mapping[str, str]) -> dict[str, str]:
    """The variables in *environ* that came from registries.conf, for a child whose environment is
    filtered (an ``npx`` or ``uvx`` MCP server). They hold addresses, never the user's own logins."""
    return {name: value for values, _ in variables(load()) for name, value in values.items()
            if environ.get(name) == value}


def mirrored(url: str) -> tuple[str, str]:
    """*url* on the configured mirror and that mirror's address, or *url* and ``""``."""
    settings = load()
    for key in _DOWNLOADS:
        base = settings.get(key)
        if base and url.startswith(PUBLIC[key] + "/"):
            return base + url[len(PUBLIC[key]):], base + "/"
    return url, ""


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self.hrefs += [value for name, value in attrs if name == "href" and value]


def _index_files(index: str, name: str) -> dict[str, str]:
    """File name -> address, from the private index's page for the project *name*."""
    parts = urllib.parse.urlsplit(index)
    login, _, host = parts.netloc.rpartition("@")
    page = urllib.parse.urlunsplit(parts._replace(netloc=host)) + f"/{name}/"
    user, _, password = login.partition(":")
    credentials = (urllib.parse.unquote(user), urllib.parse.unquote(password)) if login else _netrc_login(parts.hostname)
    request = urllib.request.Request(page, headers={"Accept": "text/html"})
    if credentials:
        token = base64.b64encode(":".join(credentials).encode()).decode()
        request.add_unredirected_header("Authorization", f"Basic {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        base, text = response.url, response.read().decode("utf-8", "replace")
    links = _Links()
    links.feed(text)
    files = {}
    for href in links.hrefs:
        address = urllib.parse.urlsplit(urllib.parse.urljoin(base, href))
        # uv has no other way to learn the login of an address it reads from the lock.
        netloc = f"{login}@{address.netloc}" if login and address.netloc == host else address.netloc
        file_name = urllib.parse.unquote(address.path.rsplit("/", 1)[-1])
        files[file_name] = urllib.parse.urlunsplit(address._replace(netloc=netloc, fragment=""))
    return files


def _netrc_login(host: str | None) -> tuple[str, str] | None:
    try:
        entry = netrc.netrc().authenticators(host or "")
    except (OSError, netrc.NetrcParseError):
        return None
    return (entry[0], entry[2] or "") if entry else None


_PACKAGE = re.compile(r"^\[\[package\]\]$", re.MULTILINE)
_PACKAGE_NAME = re.compile(r'^name = "([^"]+)"$', re.MULTILINE)
_FILE_URL = re.compile(r'url = "(https://files\.pythonhosted\.org/[^"]+)"')


def mirrored_lock(text: str, index: str) -> str:
    """*text*, a uv.lock, with every PyPI file at its address on *index*. ``uv sync --frozen``
    downloads the addresses a lock records and never asks an index, so pointing uv at the private
    one is not enough. A file the index does not list keeps its public address."""
    head, *packages = _PACKAGE.split(text)
    names = [match[1] if (match := _PACKAGE_NAME.search(package)) and _FILE_URL.search(package) else ""
             for package in packages]
    with ThreadPoolExecutor(16) as pool:
        listings = list(pool.map(lambda name: _index_files(index, name) if name else {}, names))

    def rewrite(package: str, files: dict[str, str]) -> str:
        def address(match: re.Match[str]) -> str:
            file_name = urllib.parse.unquote(match[1].rsplit("/", 1)[-1])
            return f'url = "{files[file_name]}"' if file_name in files else match[0]

        return _FILE_URL.sub(address, package)

    return "[[package]]".join([head, *map(rewrite, packages, listings)])


@contextmanager
def private_lock(lock: Path) -> Iterator[None]:
    """*lock* reads from the private PyPI index inside the block and is put back afterwards: it is
    also the record later installs start from, which names no organisation's server."""
    index = load().get("pypi_index")
    if not index or not lock.is_file():
        yield
        return
    original = lock.read_bytes()
    try:
        rewritten = mirrored_lock(original.decode("utf-8"), index)
    except (urllib.error.URLError, TimeoutError) as exc:
        from pm.package import InstallError

        address = getattr(exc, "url", None) or PUBLIC_SAFE.sub("//", index)
        raise InstallError("venv", f"the private PyPI index did not answer: {address}: {exc}",
                           f"check pypi_index in {FILE_NAME}, and its login in ~/.netrc") from exc
    lock.write_text(rewritten, encoding="utf-8", newline="\n")
    try:
        yield
    finally:
        lock.write_bytes(original)


# A login written into an address stays out of messages.
PUBLIC_SAFE = re.compile(r"//[^/@]*@")
