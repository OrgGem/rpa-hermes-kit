"""Point a uv.lock at the private PyPI index of registries.conf while ``uv sync`` reads it."""
from __future__ import annotations

import base64
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from html.parser import HTMLParser
import netrc
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request

from pm.package import InstallError
from pm.registries import FILE_NAME, load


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
# A login written into an address stays out of messages.
_LOGIN = re.compile(r"//[^/@]*@")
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
        address = getattr(exc, "url", None) or _LOGIN.sub("//", index)
        raise InstallError("venv", f"the private PyPI index did not answer: {address}: {exc}",
                           f"check pypi_index in {FILE_NAME}, and its login in ~/.netrc") from exc
    lock.write_text(rewritten, encoding="utf-8", newline="\n")
    try:
        yield
    finally:
        lock.write_bytes(original)

