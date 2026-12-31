"""A registry artifact (ZIP) as a Hermes skill: checked paths, a valid ``SKILL.md``, and a way to run its code."""

from __future__ import annotations

import hashlib
import io
import json
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hermes_cli.skill_catalog import provenance
from hermes_cli.skill_catalog.validation import CatalogError, _path

RUNNER = "hermes_run.py"
_RUNNER_SOURCE = Path(__file__).with_name("skill_runner.py")
# The limits of tools.skill_manager_tool. Importing that module here costs every start 0.4 s.
MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
MAX_FILES = 1000
MAX_EXPANDED_BYTES = 128 * 1024 * 1024
_LANGUAGES = {"python": "Python", "node": "Node.js"}
_DEVICES = frozenset({"con", "prn", "aux", "nul", *(f"{name}{n}" for name in ("com", "lpt") for n in range(1, 10))})


@dataclass(frozen=True)
class SkillPackage:
    files: dict[str, bytes]
    language: str
    """``Python`` or ``Node.js`` when the skill carries a program, else empty."""
    entrypoint: str
    dependencies: tuple[str, ...]

    def write(self, directory: Path) -> None:
        for path, content in self.files.items():
            target = directory.joinpath(*path.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)


def add_runner(directory: Path) -> None:
    (directory / RUNNER).write_bytes(_RUNNER_SOURCE.read_bytes())


def digest(files: dict[str, str]) -> str:
    """One digest for a tree given as path -> content digest."""
    return hashlib.sha256(json.dumps(sorted(files.items()), ensure_ascii=False).encode()).hexdigest()


def tree(directory: Path) -> dict[str, str]:
    """Path -> SHA-256 of every file of an installed or staged skill, its catalog marker excluded."""
    return {path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in directory.rglob("*")
            if path.is_file() and path.name != provenance.MARKER and "__pycache__" not in path.parts}


def _bad(message: str) -> CatalogError:
    return CatalogError("policy_denied", f"This skill cannot be installed: {message}")


def _portable(name: str) -> str:
    """*name* when it means the same file on Linux, macOS and Windows."""
    try:
        parts = _path(name).split("/")
    except (ValueError, UnicodeError):
        raise _bad("it contains an unsafe file path.") from None
    if any(part.endswith((".", " ")) or part.split(".")[0].lower() in _DEVICES or set(part) & set('<>"|?*')
           for part in parts):
        raise _bad(f"its file name {name!r} does not work on every system.")
    return name


def _unzip(data: bytes) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    seen: set[str] = set()
    left = MAX_EXPANDED_BYTES
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = [info for info in archive.infolist() if not info.is_dir()]
            if len(members) > MAX_FILES:
                raise _bad(f"it has more than {MAX_FILES} files.")
            for info in members:
                name = _portable(info.orig_filename)
                if stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG) or name.casefold() in seen:
                    raise _bad(f"{name!r} is a link or appears twice.")
                seen.add(name.casefold())
                with archive.open(info) as stream:
                    content = stream.read(left + 1)
                left -= len(content)
                if left < 0:
                    raise _bad(f"it unpacks to more than {MAX_EXPANDED_BYTES >> 20} MB.")
                if not provenance._is_catalog_marker(name):  # only this provider claims a skill
                    files[name] = content
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError):
        raise _bad("its archive is damaged.") from None
    return files


def _manifest(files: dict[str, bytes]) -> dict[str, Any]:
    try:
        manifest = json.loads(files["manifest.json"])
        runtime = manifest["runtime"]
        if runtime["kind"] in (*_LANGUAGES, "instruction") and runtime["entrypoint"] in files:
            return manifest
    except (KeyError, ValueError, TypeError):
        pass
    raise _bad("its manifest is missing or invalid.")


def _dependencies(value: Any) -> tuple[str, ...]:
    """Package names from a list, or from a name -> version mapping (also one per language)."""
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list):
        return tuple(name for item in value for name in _dependencies(item))
    if isinstance(value, dict):
        return tuple(name for key, item in value.items()
                     for name in ((f"{key} {item}".strip(),) if isinstance(item, str) else _dependencies(item)))
    return ()


def read(data: bytes, name: str) -> SkillPackage:
    """The skill in *data*, to be installed as *name*."""
    from agent.skill_utils import parse_frontmatter

    files = _unzip(data)
    manifest = _manifest(files)
    runtime = manifest["runtime"]
    language = _LANGUAGES.get(runtime["kind"], "")
    # Skills written in the registry are packed as ``skill.md``; Hermes finds only ``SKILL.md``.
    source = next((path for path in files if path.casefold() == "skill.md"), None)
    if source is None and not language:
        source = runtime["entrypoint"]
    try:
        text = files.pop(source).decode("utf-8-sig") if source else ""
    except UnicodeError:
        raise _bad(f"{source} is not UTF-8 text.") from None
    if language and RUNNER in files:
        raise _bad(f"it already contains {RUNNER}.")
    frontmatter, body = parse_frontmatter(text)
    dependencies = _dependencies(manifest.get("dependencies"))
    files["SKILL.md"] = _skill_md(name, manifest, frontmatter, body.strip(), language, dependencies).encode()
    return SkillPackage(files, language, runtime["entrypoint"], dependencies)


def _skill_md(name: str, manifest: dict[str, Any], frontmatter: dict[str, Any], body: str, language: str,
              dependencies: tuple[str, ...]) -> str:
    import hermes_yaml as yaml

    title = str(manifest.get("displayName") or name)
    description = " ".join(str(frontmatter.get("description") or manifest.get("description") or title).split())
    # What the author wrote stays, except the fields Hermes indexes a skill by.
    header = {**frontmatter, "name": name[:MAX_NAME_LENGTH], "description": description[:MAX_DESCRIPTION_LENGTH]}
    parts = [body or f"# {title}\n\n{description}"]
    if language:
        parts.append(_usage(manifest, language, dependencies))
    return f"---\n{yaml.safe_dump(header, sort_keys=False, allow_unicode=True)}---\n\n" + "\n\n".join(parts) + "\n"


def _usage(manifest: dict[str, Any], language: str, dependencies: tuple[str, ...]) -> str:
    schema = json.dumps(manifest.get("inputSchema") or {}, ensure_ascii=False, indent=2)
    needs = f"\n\nThe program needs these {language} packages: {', '.join(dependencies)}." if dependencies else ""
    return f"""## Running this skill in Hermes

This skill is a {language} program. Write its input to a JSON file that follows the schema below, then run:

```
python3 "${{HERMES_SKILL_DIR}}/{RUNNER}" --input input.json --output output
```

Use `python` instead of `python3` on Windows. The result is printed; files the skill creates are written to the
`--output` folder. Do not run the program's own file directly: `{RUNNER}` fills in its input first.{needs}

Input schema:

```json
{schema}
```"""
