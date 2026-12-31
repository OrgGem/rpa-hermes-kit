"""Reviewed changes to the skills under ``<HERMES_HOME>/skills/nocobase/``.

A review stages the exact files and writes a plan next to them; confirming its token applies that plan and
nothing else. Plans live on disk, so a repeated or interrupted confirmation finds its earlier outcome.
What is installed is read from each skill's own ``.hermes-catalog.json``; there is no second list.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import secrets
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

from hermes_cli.skill_catalog import provenance
from hermes_cli.skill_catalog.validation import CatalogError, _path
from hermes_constants import get_hermes_home

from . import package as packages
from .registry import Registry, Release

logger = logging.getLogger(__name__)
CATEGORY = "nocobase"
POLICY_REVISION = "1"
REVIEW_TTL_S = 15 * 60
_KEEP_S = 24 * 3600
_SEVERITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}
_CHANGED = "The skill changed after this review. Review it again."


def item_id(package: str) -> str:
    return package.replace("/", "~")


def package_name(item: str) -> str:
    return item.replace("~", "/", 1)


def _skills() -> Path:
    return get_hermes_home() / "skills"


def _staging() -> Path:
    return _skills() / ".hub" / "nocobase"  # same volume as the skills, and never scanned for skills


@dataclass(frozen=True)
class Installed:
    directory: Path
    item: str
    server: str
    version: str
    content: str
    """Tree digest at install time; a different one now means local edits."""

    @property
    def relative(self) -> str:
        return self.directory.relative_to(_skills()).as_posix()

    def revision(self) -> str:
        return packages.digest(packages.tree(self.directory))


def installed(source: str) -> dict[str, Installed]:
    """This registry's skills in the active profile, by item id."""
    from agent.skill_utils import iter_skill_index_files

    found: dict[str, Installed] = {}
    if not _skills().is_dir():
        return found
    for skill_md in iter_skill_index_files(_skills(), "SKILL.md"):
        try:
            marker = json.loads((skill_md.parent / provenance.MARKER).read_text(encoding="utf-8"))
            owner, item = marker["identifier"].split(":")
            row = marker["package"]
            if owner == source:
                found[item] = Installed(skill_md.parent, item, row["server"], row["version"], row["content"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue  # not a skill of a catalog, or one whose marker Hermes already reports as unreadable
    return found


def newer(candidate: str, current: str) -> bool:
    """SemVer order: 1.10.0 > 1.9.0, and 1.0.0 > 1.0.0-beta.2."""
    def key(version: str) -> tuple:
        core, _, pre = version.split("+")[0].partition("-")
        return ([int(part) for part in core.split(".") if part.isdigit()], not pre,
                [(not part.isdigit(), int(part) if part.isdigit() else 0, part) for part in pre.split(".")])
    return key(candidate) > key(current)


def _free_name(package: str) -> str:
    """The skill's own name, or with its namespace in front when another skill already has it."""
    from tools.skills_tool import _skill_catalog

    namespace, slug = package.split("/")
    taken = {name for row in _skill_catalog(skip_disabled=True, include_hidden=True)
             for name in (row.get("name"), row.get("load_name")) if name}
    for wanted in (slug, f"{namespace}-{slug}"):
        name = wanted[:packages.MAX_NAME_LENGTH].strip("-")
        if name and name not in taken and not (_skills() / CATEGORY / name).exists():
            return name
    raise CatalogError("ownership_conflict", f"Skills named {slug!r} and {namespace}-{slug!r} already exist.")


def _changes(old: dict[str, str], new: dict[str, str], sizes: dict[str, int]) -> list[dict[str, Any]]:
    def change(path: str) -> str:
        if path not in new:
            return "remove"
        return "add" if path not in old else "unchanged" if old[path] == new[path] else "replace"
    return [{"path": path, "size": sizes.get(path, 0), "change": change(path)} for path in sorted({*old, *new})]


def _finding(index: str, severity: str, category: str, description: str, *, required: bool,
             file: str | None = None, line: int | None = None) -> dict[str, Any]:
    return {"id": index, "severity": severity, "category": category[:64], "file": file, "line": line,
            "description": description[:4000], "acknowledgement_required": required}


def _local_edits() -> dict[str, Any]:
    return _finding("local-edits", "high", "local changes",
                    "This skill was edited on this computer. Those edits will be lost.", required=True)


def _scan(staged: Path, package: packages.SkillPackage) -> tuple[str, str, list[dict[str, Any]]]:
    """Verdict, summary and findings. A high finding needs the user's tick; a critical one stops the install."""
    from tools.skills_guard import scan_skill

    result = scan_skill(staged, source="nocobase-skill-registry", trust_level="community")
    findings = []
    if package.language:
        findings.append(_finding(
            "runs-code", "medium", "execution",
            f"Contains a {package.language} program. On this computer it runs with your account's permissions, "
            "not in NocoBase's sandbox.", required=True, file=package.entrypoint))
    for index, found in enumerate(sorted(result.findings, key=lambda f: _SEVERITY.get(f.severity, 0))[:900]):
        try:
            file = _path(Path(found.file).as_posix())
        except (ValueError, UnicodeError):
            file = None
        excerpt = " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", found.match).split())[:200]
        findings.append(_finding(
            f"f{index}", found.severity, found.category, f"{found.description}: {excerpt}" if excerpt else found.description,
            required=found.severity == "high", file=file, line=found.line if found.line > 0 else None))
    return result.verdict, result.summary, findings


def _guidance(package: packages.SkillPackage) -> list[dict[str, str]]:
    if not package.dependencies:
        return []
    return [{"id": "dependencies", "summary": f"{package.language or 'Program'} packages it needs",
             "detail": "\n".join(package.dependencies)[:4000]}]


class Installer:
    def __init__(self, source: str, plugin_id: str) -> None:
        self.source = source
        self.plugin_id = plugin_id

    # --- review -------------------------------------------------------------

    def review(self, action: str, item: str, version: str | None, registry: Registry | None,
               load: Callable[[Registry, Release], bytes]) -> dict[str, Any]:
        """The plan for *action* with the latest version, which *version* must name when given."""
        _sweep()
        current = installed(self.source).get(item)
        if action == "install" and current is not None:
            raise CatalogError("ownership_conflict", "This skill is already installed.")
        if action != "install" and current is None:
            raise CatalogError("not_found", "This skill is not installed.")
        if action == "uninstall":
            return self._review_uninstall(current)
        release = registry.latest(package_name(item))
        if version not in (None, release.version):
            raise CatalogError("review_changed", f"Version {release.version} is out now. Refresh the list.")
        if current is not None and current.server == registry.server and not newer(release.version, current.version):
            raise CatalogError("not_found", "The installed version is already the latest one.")
        return self._review_release(action, item, current, registry, release, load(registry, release))

    def _review_release(self, action: str, item: str, current: Installed | None, registry: Registry,
                        release: Release, data: bytes) -> dict[str, Any]:
        directory = current.directory if current else _skills() / CATEGORY / _free_name(release.package)
        package = packages.read(data, directory.name)
        review_id = secrets.token_hex(16)
        staged = _staging() / review_id / directory.name
        try:
            package.write(staged)
            verdict, summary, findings = _scan(staged, package)
            if package.language:
                packages.add_runner(staged)  # Hermes' own file, so not part of the scan
            new = packages.tree(staged)
            sizes = {path: (staged / path).stat().st_size for path in new}
            old = packages.tree(current.directory) if current else {}
            if current and packages.digest(old) != current.content:
                findings.insert(0, _local_edits())
            blocked = verdict == "dangerous"
            content = packages.digest(new)
            relative = directory.relative_to(_skills()).as_posix()
            if not blocked:
                (staged / provenance.MARKER).write_text(json.dumps({
                    "schema_version": 1, "plugin_id": self.plugin_id, "source": self.source,
                    "identifier": f"{self.source}:{item}",
                    "package": {"server": registry.server, "version": release.version, "content": content},
                }, indent=2), encoding="utf-8")
            return self._plan(
                review_id, action, item, relative, version=release.version, confirmable=not blocked,
                summary=f"{release.title} {release.version}" + (
                    ": blocked, because the security scan found critical problems." if blocked else ""),
                files=_changes(old, new, sizes), revision=packages.digest(old) if current else None, content=content,
                verdict=verdict, scan_summary=summary, findings=findings, guidance=_guidance(package))
        except BaseException:
            shutil.rmtree(_staging() / review_id, ignore_errors=True)
            raise

    def _review_uninstall(self, current: Installed) -> dict[str, Any]:
        old = packages.tree(current.directory)
        revision = packages.digest(old)
        return self._plan(
            secrets.token_hex(16), "uninstall", current.item, current.relative, version=current.version,
            confirmable=True, summary=f"Remove {current.directory.name} {current.version} from this computer.",
            files=_changes(old, {}, {path: (current.directory / path).stat().st_size for path in old}),
            revision=revision, content=revision, verdict="safe", scan_summary="",
            findings=[_local_edits()] if revision != current.content else [], guidance=[])

    def _plan(self, review_id: str, action: str, item: str, relative: str, *, version: str, confirmable: bool,
              summary: str, files: list, revision: str | None, content: str, verdict: str, scan_summary: str,
              findings: list, guidance: list) -> dict[str, Any]:
        required = [finding["id"] for finding in findings if finding["acknowledgement_required"]]
        token = secrets.token_urlsafe(32) if confirmable else None
        expires = int((time.time() + REVIEW_TTL_S) * 1000) if confirmable else None
        plan = {
            "review_id": review_id, "action": action, "identifier": f"{self.source}:{item}", "version": version,
            "installation_revision": revision, "target_relative_path": relative, "summary": summary, "files": files,
            "preview_complete": True,
            "scan": {"verdict": verdict, "summary": scan_summary[:4000], "findings": findings, "complete": True,
                     "policy": "block" if not confirmable else "acknowledge" if required else "allow"},
            "acknowledgements_required": required, "policy_revision": POLICY_REVISION, "content_digest": content,
            "setup_guidance": guidance, "confirmable": confirmable, "expires_at_ms": expires,
        }
        folder = _staging() / review_id
        if token is None:
            shutil.rmtree(folder, ignore_errors=True)
        else:
            folder.mkdir(parents=True, exist_ok=True)
            _save(folder, {**plan, "token": _sha(token), "state": "reviewed"})
        return {**plan, "review_token": token}

    # --- confirm ------------------------------------------------------------

    def confirm(self, action: str, item: str, token: str, acknowledgements: list[str]) -> dict[str, Any]:
        from tools.skill_usage import skill_file_lock

        with skill_file_lock(provenance.lock_path()):
            folder, plan = _find(_sha(token))
            if plan["action"] != action or plan["identifier"] != f"{self.source}:{item}":
                raise CatalogError("review_changed", _CHANGED)
            if plan["state"] == "done":
                return plan["result"]  # the first answer got lost
            if sorted(acknowledgements) != sorted(plan["acknowledgements_required"]):
                raise CatalogError("acknowledgement_required", "Tick every finding that asks for it first.")
            target = _skills() / plan["target_relative_path"]
            if plan["state"] == "reviewed":
                self._check(folder, plan, item, target)
                _save(folder, {**plan, "state": "applying"})
            _apply(folder, target, action)
            result = {
                "operation_id": plan["review_id"], "identifier": plan["identifier"], "action": action,
                "state": "completed", "outcome": {"install": "installed", "update": "updated"}.get(action, "uninstalled"),
                "managed_state": "removed" if action == "uninstall" else "installed",
                "message": f"{target.name} is ready. New chats can use it." if action != "uninstall" else f"{target.name} was removed.",
                "installation_revision": None if action == "uninstall" else plan["content_digest"],
            }
            _save(folder, {**plan, "state": "done", "result": result})
        _announce(action, target.name)
        return result

    def _check(self, folder: Path, plan: dict[str, Any], item: str, target: Path) -> None:
        """What was reviewed is still what is there."""
        if time.time() * 1000 > plan["expires_at_ms"]:
            raise CatalogError("review_expired", "This review has expired. Review it again.")
        current = installed(self.source).get(item)
        if plan["action"] == "install":
            provenance.refuse(target, name=target.name)
            unchanged = current is None and not target.exists()
        else:
            unchanged = (current is not None and current.directory == target
                         and current.revision() == plan["installation_revision"])
        if unchanged and plan["action"] != "uninstall":
            unchanged = packages.digest(packages.tree(folder / target.name)) == plan["content_digest"]
        if not unchanged:
            raise CatalogError("review_changed", _CHANGED)


def _apply(folder: Path, target: Path, action: str) -> None:
    """Swap by renames only. Each step is skipped when an interrupted run already did it."""
    staged, previous = folder / target.name, folder / "previous"
    try:
        if action != "install" and not previous.exists():
            target.rename(previous)
        if action != "uninstall" and staged.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            staged.rename(target)
    except OSError as exc:
        if previous.exists() and not target.exists():
            previous.rename(target)
        _save(folder, {**json.loads((folder / "plan.json").read_text(encoding="utf-8")), "state": "reviewed"})
        logger.warning("Skill %s of %s failed: %s", action, target.name, exc)
        raise CatalogError("busy", "The skill's files are in use or cannot be written. Close them and try again.") from exc
    shutil.rmtree(previous, ignore_errors=True)


def _announce(action: str, name: str) -> None:
    from agent.prompt_builder import clear_skills_system_prompt_cache
    from tools.skill_usage import forget, record_installed

    (forget if action == "uninstall" else record_installed)(name)
    clear_skills_system_prompt_cache(clear_snapshot=True)  # for new chats; open ones keep their prompt


# --- plans on disk ----------------------------------------------------------


def _sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _save(folder: Path, plan: dict[str, Any]) -> None:
    from utils import atomic_json_write

    atomic_json_write(folder / "plan.json", plan)


def _plans() -> Iterator[tuple[Path, dict[str, Any]]]:
    if not _staging().is_dir():
        return
    for path in _staging().glob("*/plan.json"):
        try:
            yield path.parent, json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue


def _find(token: str) -> tuple[Path, dict[str, Any]]:
    for folder, plan in _plans():
        if secrets.compare_digest(plan["token"], token):
            return folder, plan
    raise CatalogError("review_expired", "This review has expired. Review it again.")


def _sweep() -> None:
    """Drop finished and abandoned reviews, and undo an update that was cut off between its two renames."""
    from tools.skill_usage import skill_file_lock

    if not _staging().is_dir():
        return
    with skill_file_lock(provenance.lock_path()):
        for folder, plan in _plans():
            target, previous = _skills() / plan["target_relative_path"], folder / "previous"
            if plan["state"] == "applying" and plan["action"] == "update" and previous.exists() and not target.exists():
                previous.rename(target)
                _save(folder, {**plan, "state": "reviewed"})
        for folder in _staging().iterdir():
            if folder.is_dir() and time.time() - folder.stat().st_mtime > _KEEP_S:
                shutil.rmtree(folder, ignore_errors=True)
