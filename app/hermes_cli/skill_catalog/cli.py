"""``hermes skills``, ``/skills`` and the agent's catalog tool, answered from the registered skill catalogs.

Same path as the Skills page: a change is reviewed first, and only that review can be confirmed. Skills are
named ``<namespace>/<skill>`` here; an item id cannot hold a slash, so providers write it as ``~``.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Any, Callable, Optional

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

from hermes_cli.skill_catalog.service import Service, call, pages
from hermes_cli.skill_catalog.validation import CatalogError

_PAGE = 100
_MOST = 1000
"""Skills a browse or a search reads at most."""
NOT_SET_UP = ("No skill registry is set up. It is on the server of the Internal LLM: set "
              "internal_llm.server_url in config.yaml, then sign in to see the skills shared with you.")
_DONE = {"install": "installed", "update": "updated", "uninstall": "removed"}
_HOW_TO_CONSENT = "Read the findings above. To accept them, run the command again with --force."


def short(identifier: str) -> str:
    return identifier.split(":", 1)[-1].replace("~", "/", 1)


def is_link(identifier: str) -> bool:
    """A web address of a skill, which is fetched directly and has no registry."""
    return identifier.strip().lower().startswith(("http://", "https://", "well-known:"))


@dataclass(frozen=True)
class Skill:
    identifier: str
    """What the provider calls it; :func:`short` is what people type."""
    name: str
    description: str
    version: str
    label: str
    tags: tuple[str, ...]
    installed: bool

    @classmethod
    def of(cls, row: dict[str, Any]) -> Skill:
        provider = row["provider"]
        return cls(row["identifier"], row["name"], row["description"], provider["version"] or "", provider["label"],
                   tuple(row["tags"]), provider["managed_state"] == "installed")

    def row(self) -> dict[str, Any]:
        return {"name": self.name, "identifier": short(self.identifier), "source": self.label,
                "trust_level": "community", "version": self.version, "description": self.description,
                "installed": self.installed}


def _service() -> Service:
    from hermes_cli.plugins import discover_plugins
    from hermes_constants import get_hermes_home

    discover_plugins()
    return Service(get_hermes_home())


def _ready(service: Service) -> list[Any]:
    """Catalogs that can be asked now. Raises with the reason when there is none."""
    ready, reason = [], NOT_SET_UP
    for entry in service.entries():
        state = call(entry, "availability", {})
        if state["state"] == "ready":
            ready.append(entry)
        elif state["state"] != "hidden":
            reason = state["message"] or f"{entry.descriptor.label} is unavailable."
    if not ready:
        raise CatalogError("provider_unavailable", reason)
    return ready


def search(query: str = "", limit: int = _MOST) -> list[Skill]:
    service = _service()
    found: list[Skill] = []
    limit = max(1, min(limit, _MOST))
    for entry in _ready(service):
        cursor = None
        while len(found) < limit:
            page = call(entry, "search", {"query": query.strip()[:256], "limit": min(_PAGE, limit), "cursor": cursor})
            found.extend(map(Skill.of, page["items"]))
            cursor = page["next_cursor"]
            if cursor is None:
                break
    return found[:limit]


def installed() -> list[dict[str, Any]]:
    """Installed rows of every catalog; needs no network."""
    return [row for entry in _service().entries() for row in pages(entry, "installed", {"limit": _PAGE})]


def find_installed(name: str) -> Optional[dict[str, Any]]:
    wanted = name.strip().strip("/")
    return next((row for row in installed() if wanted in (row["name"], row["identifier"], short(row["identifier"]))), None)


def resolve(identifier: str) -> str:
    """The provider's identifier for ``namespace/skill``, or for a bare name only one skill has."""
    wanted = identifier.strip().strip("/")
    if wanted.startswith("plugin."):
        return wanted
    if "/" not in wanted:
        hits = {skill.identifier for skill in search(wanted, _PAGE)
                if wanted.lower() in (skill.name.lower(), short(skill.identifier).rsplit("/", 1)[-1].lower())}
        if len(hits) == 1:
            return hits.pop()
        if hits:
            raise CatalogError("not_found", f"Several skills are named {wanted!r}: {', '.join(sorted(map(short, hits)))}. "
                                            "Use the full identifier.")
        raise CatalogError("not_found", f"No skill named {wanted!r} in the registry.")
    if wanted.count("/") > 1:
        raise CatalogError("not_found", f"The registry has no skill {wanted!r}: its skills are named <namespace>/<skill>.")
    entries = _ready(_service())
    candidates = [f"{entry.source_id}:{wanted.replace('/', '~', 1)}" for entry in entries]
    for candidate in candidates[:-1]:
        try:
            inspect(candidate)
            return candidate
        except CatalogError as exc:
            if exc.code not in ("not_found", "invalid_identifier"):
                raise
    return candidates[-1]


def inspect(identifier: str) -> tuple[Skill, str, list[str]]:
    """The skill, its SKILL.md and its files."""
    shown = _service().read("inspect", resolve(identifier), {"version": None})
    return Skill.of(shown["entry"]), shown["skill_md"], [file["path"] for file in shown["files"]]


def _print_review(c: Console, review: dict[str, Any]) -> None:
    c.print(f"\n[bold]{escape(review['summary'])}[/]")
    counts: dict[str, int] = {}
    for file in review["files"]:
        counts[file["change"]] = counts.get(file["change"], 0) + 1
    c.print(f"[dim]{review['target_relative_path']}: " + ", ".join(f"{n} {what}" for what, n in sorted(counts.items()))
            + "[/]")
    findings = review["scan"]["findings"]
    if findings:
        c.print("[bold]Findings:[/]")
    for finding in findings:
        color = "red" if finding["severity"] in ("critical", "high") else "yellow"
        where = f" ({finding['file']}{':' + str(finding['line']) if finding['line'] else ''})" if finding["file"] else ""
        mark = " [bold]needs your consent[/]" if finding["acknowledgement_required"] else ""
        c.print(f"  [{color}]{finding['severity']}[/] {escape(finding['description'] + where)}{mark}", soft_wrap=True)
    for step in review["setup_guidance"]:
        c.print(f"[bold]{escape(step['summary'])}:[/] {escape(', '.join(step['detail'].splitlines()))}", soft_wrap=True)


def change(c: Console, action: str, identifier: str, *, force: bool, ask: Optional[Callable[[], bool]],
           keep_edits: bool = False) -> Optional[bool]:
    """Review *action* and carry it out. True when done, False when refused, None when declined or kept.

    ``ask`` is the prompt, None where nobody can answer one: findings that need consent then need *force*.
    ``keep_edits`` leaves a skill with local edits alone."""
    service = _service()
    review = service.review(identifier, action)
    required = review["acknowledgements_required"]
    if keep_edits and not force and "local-edits" in required:
        c.print(f"[yellow]Skipping:[/] {escape(short(identifier))} — you have local edits (update would overwrite them; "
                "use --force to do so).", soft_wrap=True)
        return None
    if action != "uninstall" or required:
        _print_review(c, review)
    if not review["confirmable"]:
        c.print(f"[bold red]Not {_DONE[action]}:[/] the security scan found critical problems.", soft_wrap=True)
        return False
    if not force:
        if ask is not None and (required or action == "install"):
            if not ask():
                c.print("[dim]Cancelled.[/]\n")
                return None
        elif required:
            c.print(f"[bold red]Not {_DONE[action]}:[/] {_HOW_TO_CONSENT}", soft_wrap=True)
            return False
    result = service.confirm(identifier, action, review["review_token"], required)
    done = result["state"] == "completed"
    c.print(f"[bold green]{escape(result['message'])}[/]" if done else f"[bold red]{escape(result['message'])}[/]",
            soft_wrap=True)
    return done


def updates(name: Optional[str] = None) -> list[dict[str, Any]]:
    """``{identifier, name, installed_version, latest_version, state}`` of the installed skills, or of *name*."""
    names = {row["identifier"]: row["name"] for row in installed()}
    rows = [row for entry in _service().entries() if any(key.startswith(entry.source_id + ":") for key in names)
            for row in pages(entry, "check", {"ids": []})]
    return [{**row, "name": names.get(row["identifier"], short(row["identifier"]))} for row in rows
            if name is None or name in (names.get(row["identifier"]), short(row["identifier"]))]


# --- commands ---------------------------------------------------------------


def error(c: Console, exc: CatalogError) -> bool:
    c.print(f"[bold red]Error:[/] {escape(exc.message)}\n", soft_wrap=True)  # one line: callers show the last one
    return False


def _table(title: str, *columns: str) -> Table:
    table = Table(title=title)
    for column in columns:
        table.add_column(column, overflow="fold", max_width=60 if column == "Description" else None,
                         style="bold cyan" if column == "Name" else "")
    return table


def do_search(c: Console, query: str, limit: int) -> Optional[bool]:
    skills = search(query, limit)
    if not skills:
        c.print("[dim]No skills found matching your query.[/]\n")
        return None
    table = _table(f"Skill registry — {len(skills)} result(s)", "Name", "Description", "Version", "Identifier")
    for skill in skills:
        table.add_row(escape(skill.name) + (" [green](installed)[/]" if skill.installed else ""),
                      escape(skill.description[:200]), skill.version, escape(short(skill.identifier)))
    c.print(table)
    c.print("[dim]Use: hermes skills inspect <identifier> to preview, "
            "hermes skills install <identifier> to install (--json for scripting)[/]\n")
    return None


def page_of(skills: list[Skill], page: int, size: int) -> tuple[list[Skill], int, int]:
    size = max(1, min(size, _PAGE))
    total = max(1, -(-len(skills) // size))
    page = max(1, min(page, total))
    return skills[(page - 1) * size:page * size], page, total


def do_browse(c: Console, page: int, size: int) -> Optional[bool]:
    skills = search()
    rows, page, total = page_of(skills, page, size)
    if not rows:
        c.print("[dim]The skill registry has no skills for you yet.[/]\n")
        return None
    table = _table(f"Skill registry — {len(skills)} skill(s), page {page}/{total}", "Name", "Description", "Version", "Identifier")
    for skill in rows:
        table.add_row(escape(skill.name) + (" [green](installed)[/]" if skill.installed else ""),
                      escape(skill.description[:200]), skill.version, escape(short(skill.identifier)))
    c.print(table)
    if page < total:
        c.print(f"[dim]Next page: --page {page + 1}[/]")
    c.print()
    return None


def do_inspect(c: Console, identifier: str) -> Optional[bool]:
    skill, text, files = inspect(identifier)
    lines = [f"[bold]Name:[/] {escape(skill.name)}", f"[bold]Description:[/] {escape(skill.description)}",
             f"[bold]Source:[/] {escape(skill.label)}", f"[bold]Version:[/] {skill.version}",
             f"[bold]Identifier:[/] {escape(short(skill.identifier))}"]
    if skill.tags:
        lines.append(f"[bold]Tags:[/] {escape(', '.join(skill.tags))}")
    c.print(Panel("\n".join(lines), title=f"Skill: {escape(skill.name)}"))
    c.print(Panel(escape("\n".join(text.split("\n")[:50])), title="SKILL.md (first 50 lines)"))
    if others := [path for path in files if path != "SKILL.md"]:
        c.print("[bold]Other files:[/]")
        for path in others:
            c.print(f"  {escape(path)}")
    c.print()
    return None


def do_install(c: Console, identifier: str, *, force: bool, ask: Optional[Callable[[], bool]]) -> Optional[bool]:
    target = resolve(identifier)
    if (current := find_installed(target)) is not None:
        c.print(f"[yellow]{escape(short(target))} is already installed at {escape(current['target_relative_path'])}.[/] "
                f"Use: hermes skills update {escape(current['name'])}\n", soft_wrap=True)
        return None
    return change(c, "install", target, force=force, ask=ask)


def do_update(c: Console, rows: list[dict[str, Any]], *, force: bool, ask: Optional[Callable[[], bool]]) -> Optional[bool]:
    """Apply the updates in *rows* (from :func:`updates`); False when one failed."""
    failed = False
    for row in rows:
        try:
            failed |= change(c, "update", row["identifier"], force=force, ask=ask, keep_edits=True) is False
        except CatalogError as exc:
            failed = True
            error(c, exc)
    return False if failed else None


def do_uninstall(c: Console, row: dict[str, Any], *, force: bool, ask: Optional[Callable[[], bool]]) -> Optional[bool]:
    return change(c, "uninstall", row["identifier"], force=force, ask=ask)


def interactive() -> bool:
    return sys.stdin.isatty()
