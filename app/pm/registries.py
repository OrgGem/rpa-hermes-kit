"""Package registries an organisation serves itself, for machines without internet access.

``registries.conf`` holds ``key = url`` lines. The kit ships one beside the app folder, and a
machine can override single keys in ``<Hermes root>/registries.conf``. ``apply`` turns them into
the variables npm, pip, uv, Electron and Playwright already read, so installs, builds and the
commands the agent runs agree; a variable the user set wins. Downloads PM makes itself go through
``mirrored``, and ``pm.private_lock`` points a uv.lock at the private index. Hashes never change:
a registry can serve the pinned bytes, not choose them.

Stdlib only, and light: the bootstrap reads this at every start, before any dependency exists.
"""
from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, MutableMapping
from pathlib import Path
import urllib.parse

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


def config_files(name: str = FILE_NAME) -> tuple[Path, Path]:
    """Lowest precedence first: the kit's own file, then this machine's."""
    from hermes_constants import get_default_hermes_root

    return Path(__file__).resolve().parents[2] / name, get_default_hermes_root() / name


def assignments(text: str, source: str, keys: Collection[str], error: type[ValueError]) -> Iterator[tuple[int, str, str]]:
    """``(line number, key, value)`` for each line that sets something."""
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = (part.strip() for part in line.partition("="))
        if not separator or key not in keys:
            # The line itself is not repeated: a mistyped one can hold a password.
            raise error(f"{source}:{number}: unknown setting; use {', '.join(keys)}")
        if value:
            yield number, key, value


def parse(text: str, source: str) -> dict[str, str]:
    settings = {}
    for number, key, value in assignments(text, source, PUBLIC, RegistriesError):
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
