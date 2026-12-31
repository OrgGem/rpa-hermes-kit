"""The skill catalog contract of Hermes, answered from the registry and the installed skills."""

from __future__ import annotations

import functools
import hashlib
import logging
import secrets
import threading
from collections import OrderedDict
from typing import Any, Callable

from hermes_cli.skill_catalog import SkillCatalogProvider
from hermes_cli.skill_catalog.identity import source_id
from hermes_cli.skill_catalog.validation import CatalogError, _item_id, _version

from . import package as packages
from .installer import Installed, Installer, installed, item_id, newer, package_name
from .registry import Registry, Release, server_url

logger = logging.getLogger(__name__)
_CURSORS = 200
_ARTIFACTS = 8
_ARTIFACT_BYTES = 8 * 1024 * 1024


def _answer(method: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    @functools.wraps(method)
    def call(self: NocoBaseSkills, request: dict[str, Any]) -> dict[str, Any]:
        try:
            return {"ok": True, "data": method(self, request, source_id(request["context"]["plugin_key"], self.name))}
        except CatalogError as exc:
            return exc.payload
        except TimeoutError:
            raise
        except Exception:
            logger.exception("Skill Registry request failed")  # Hermes answers with a generic message
            raise
    return call


def _plain(value: str, limit: int) -> str:
    """One line without control characters, at most *limit* characters."""
    return " ".join("".join(c if c.isprintable() else " " for c in value).split())[:limit]


def _actions(row: Installed | None, latest: str, server: str) -> list[str]:
    if row is None:
        return ["install"]
    return ["update", "uninstall"] if row.server != server or newer(latest, row.version) else ["uninstall"]


class _Recent:
    """A small, bounded memory: page cursors and the archives just looked at."""

    def __init__(self, size: int) -> None:
        self._size, self._rows, self._lock = size, OrderedDict(), threading.Lock()

    def get(self, key: Any) -> Any:
        with self._lock:
            return self._rows.get(key)

    def put(self, key: Any, value: Any) -> None:
        with self._lock:
            self._rows[key] = value
            self._rows.move_to_end(key)
            while len(self._rows) > self._size:
                self._rows.popitem(last=False)


class NocoBaseSkills(SkillCatalogProvider):
    name = "nocobase"
    label = "NocoBase Skill Registry"
    implementation_revision = "1"

    def __init__(self) -> None:
        self._cursors = _Recent(_CURSORS)
        self._archives = _Recent(_ARTIFACTS)

    @_answer
    def availability(self, request, source):
        try:
            return {"state": "ready" if server_url() else "hidden", "message": ""}
        except CatalogError as exc:
            return {"state": "unavailable", "message": exc.message}

    @_answer
    def search(self, request, source):
        cursor = None
        if request["cursor"] is not None:
            # The registry's cursors are longer than Hermes allows: hand out a short name for each.
            cursor = self._cursors.get((request["context"]["profile_key"], request["cursor"]))
            if cursor is None:
                raise CatalogError("invalid_request", "The list has changed. Search again.")
        registry = Registry(request["context"]["deadline_ms"])
        releases, following = registry.search(request["query"], request["limit"], cursor)
        local = installed(source)
        items = [entry for release in releases if (entry := self._entry(release, local, registry.server, source))]
        token = secrets.token_urlsafe(24) if following else None
        if token:
            self._cursors.put((request["context"]["profile_key"], token), following)
        return {"items": items, "next_cursor": token}

    def _entry(self, release: Release, local: dict[str, Installed], server: str, source: str) -> dict[str, Any] | None:
        item = item_id(release.package)
        try:
            _item_id(item), _version(release.version)
        except ValueError:
            return None  # a name or version Hermes cannot address
        row = local.get(item)
        return {
            "id": item, "name": _plain(release.title, 256) or item, "source": source, "identifier": f"{source}:{item}",
            "description": _plain(release.description, 4096), "trust_level": "community", "repo": None, "path": None,
            "tags": list(dict.fromkeys(tag for raw in release.tags if (tag := _plain(raw, 64))))[:32],
            "provider": {
                "id": self.name, "plugin_id": "nocobase-skills", "label": self.label, "version": release.version,
                "author": release.package.split("/")[0], "managed_state": "installed" if row else "not_installed",
                "scan_verdict": "unknown", "actions": _actions(row, release.version, server)},
        }

    @_answer
    def inspect(self, request, source):
        local = installed(source)
        row = local.get(request["id"])
        if row is not None and request["version"] == row.version:
            # The version on this computer, which the registry may have replaced: show the files in use.
            release = Release(package_name(row.item), row.directory.name, "", (), row.version, "")
            return self._preview(self._entry(release, local, row.server, source), {
                path: (row.directory / path).read_bytes() for path in packages.tree(row.directory)})
        registry = Registry(request["context"]["deadline_ms"])
        release = registry.latest(package_name(request["id"]))
        entry = self._entry(release, local, registry.server, source)
        if entry is None or request["version"] not in (None, release.version):
            raise CatalogError("not_found", "Only the latest stable version can be shown. Refresh the list.")
        content = packages.read(self._archive(registry, release), release.package.split("/")[1])
        return self._preview(entry, content.files)

    @staticmethod
    def _preview(entry: dict[str, Any] | None, files: dict[str, bytes]) -> dict[str, Any]:
        text = files["SKILL.md"].decode("utf-8", "replace").replace("\r\n", "\n")
        shown = "".join(c for c in text if c in "\n\t" or not (ord(c) < 32 or 127 <= ord(c) < 160))
        complete = len(shown.encode()) <= 256 * 1024
        return {"entry": entry, "skill_md": shown if complete else shown[:60_000], "preview_complete": complete,
                "files": [{"path": path, "size": len(data), "change": "unchanged"}
                          for path, data in sorted(files.items())]}

    def _archive(self, registry: Registry, release: Release) -> bytes:
        """The artifact; one just previewed is not downloaded again (the registry allows ten a minute)."""
        data = self._archives.get(release.digest)
        if data is None:
            data = registry.download(release)
            if len(data) <= _ARTIFACT_BYTES:
                self._archives.put(release.digest, data)
        return data

    @_answer
    def installed(self, request, source):
        # No network here: the installed list has to open while the server is away.
        rows = [{"identifier": f"{source}:{row.item}", "name": row.directory.name,
                 "target_relative_path": row.relative, "installed_version": row.version, "latest_version": None,
                 "managed_state": "installed", "installation_revision": row.revision(),
                 "actions": ["update", "uninstall"]}  # the page offers an update only after ``check`` finds one
                for row in sorted(installed(source).values(), key=lambda row: row.item)]
        return self._page(rows, request)

    @staticmethod
    def _page(rows: list[dict[str, Any]], request: dict[str, Any]) -> dict[str, Any]:
        """Pages are named by the last row they held."""
        def token(row: dict[str, Any]) -> str:
            return hashlib.sha256(row["identifier"].encode()).hexdigest()

        limit = request.get("limit") or 100
        names = [token(row) for row in rows]
        start = names.index(request["cursor"]) + 1 if request["cursor"] in names else 0
        page = rows[start:start + limit]
        return {"items": page, "next_cursor": token(page[-1]) if page and start + limit < len(rows) else None}

    @_answer
    def check(self, request, source):
        rows = installed(source)
        items = [item for item in request["ids"] if item in rows] or ([] if request["ids"] else sorted(rows))
        if not items:
            return {"items": [], "next_cursor": None}
        registry = Registry(request["context"]["deadline_ms"])
        return self._page([self._check(registry, rows[item], source) for item in items], request)

    @staticmethod
    def _check(registry: Registry, row: Installed, source: str) -> dict[str, Any]:
        latest = None
        try:
            latest = registry.latest(package_name(row.item)).version
            state = "update_available" if "update" in _actions(row, latest, registry.server) else "current"
        except CatalogError as exc:
            if exc.code != "not_found":
                raise
            state = "removed"
        return {"identifier": f"{source}:{row.item}", "installed_version": row.version, "latest_version": latest,
                "state": state, "installation_revision": row.revision()}

    @_answer
    def review(self, request, source):
        action = request["action"]
        registry = None if action == "uninstall" else Registry(request["context"]["deadline_ms"])
        return Installer(source, request["context"]["plugin_key"]).review(
            action, request["id"], request["version"], registry, self._archive)

    @_answer
    def confirm(self, request, source):
        return Installer(source, request["context"]["plugin_key"]).confirm(
            request["action"], request["id"], request["review_token"], request["acknowledgements"])
