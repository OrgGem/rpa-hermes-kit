"""``hermes utcp``: add, inspect, try and remove APIs."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from dataclasses import replace
from typing import Any

from . import store
from .manual import UtcpError, secret_name, variables
from .tools import tool_names
from .transport import call, error_text, readable


def setup(parser: argparse.ArgumentParser) -> None:
    parser.epilog = (
        "examples:\n"
        "  hermes utcp add crm.json\n"
        "  hermes utcp add https://api.example.com/openapi.json --name crm --only 'orders*'\n"
        "  hermes utcp set crm API_KEY=...\n"
        "  hermes utcp call crm list_orders '{\"limit\": 5}'")
    actions = parser.add_subparsers(dest="utcp_action", metavar="ACTION")
    add = actions.add_parser("add", help="Add an API from a UTCP manual, UTCP config or OpenAPI document (JSON or YAML)")
    add.add_argument("source", help="File path or address of the description")
    add.add_argument("--name", help="Short name for the API (default: its title)")
    add.add_argument("--base-url", default="", help="Where the API lives, when the OpenAPI document does not say or is wrong")
    add.add_argument("--only", action="append", default=[], metavar="PATTERN",
                     help="Keep only operations whose name or tag matches, e.g. 'orders*' (repeatable)")
    add.add_argument("--set", action="append", default=[], metavar="VARIABLE=VALUE", dest="values",
                     help="Set a key while adding (repeatable)")
    add.add_argument("--force", action="store_true", help="Replace an API with the same name")
    _add_options(add)
    actions.add_parser("list", help="List the APIs")
    for action, text in (("show", "List an API's tools, variables and settings"),
                         ("refresh", "Read the description again from where it was added"),
                         ("remove", "Remove an API")):
        actions.add_parser(action, help=text).add_argument("name")
    change = actions.add_parser("set", help="Set an API's keys and options; with only a name, asks for the missing keys")
    change.add_argument("name")
    change.add_argument("values", nargs="*", metavar="VARIABLE=VALUE")
    _add_options(change)
    run_one = actions.add_parser("call", help="Call one operation yourself, without the agent")
    run_one.add_argument("name")
    run_one.add_argument("operation")
    run_one.add_argument("arguments", nargs="?", default="{}", help="Arguments as a JSON object")


def _add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--ask", choices=store.ASK, help="When the agent needs your approval (default: writes, "
                        "meaning every method but GET)")
    parser.add_argument("--allow-http", action=argparse.BooleanOptionalAction, default=None,
                        help="Allow plain http to other machines, for a network you trust")
    parser.add_argument("--timeout", type=float, metavar="SECONDS", help="Longest wait for one call (default: 120)")


def run(args: argparse.Namespace) -> int:
    action = getattr(args, "utcp_action", None) or "list"
    try:
        return _ACTIONS[action](args) or 0
    except (UtcpError, OSError) as exc:
        print(f"utcp: {exc}", file=sys.stderr)
        # The dispatcher ignores return values, and a script needs the failure.
        raise SystemExit(1) from None


def _chosen(args: argparse.Namespace, options: store.Options) -> store.Options:
    given = {key: getattr(args, key) for key in ("ask", "allow_http", "timeout") if getattr(args, key) is not None}
    if given.get("timeout", 1) <= 0:
        raise UtcpError("--timeout must be more than 0")
    return replace(options, **given)


def _add(args: argparse.Namespace) -> None:
    options = _chosen(args, store.Options(base_url=args.base_url, only=tuple(args.only)))
    source = args.source if "://" in args.source else os.path.abspath(os.path.expanduser(args.source))
    data = store.fetch(source, args.name or "new", options.limits)
    found = store.templates(data)
    if found and data.get("variables"):
        print("The config's `variables` were not copied; set them with `hermes utcp set`.")
    if not found:
        name = args.name or store.default_name(data, source)
        _install(name, data, replace(options, source=source), args)
        return
    if args.name and len(found) > 1:
        raise UtcpError(f"the config lists {len(found)} APIs, so --name cannot apply; each keeps its own name")
    for template in found:
        name = args.name or store.default_name({"name": template.get("name")}, source)
        # The description may sit behind the same key as the API, so that key comes first.
        known = store.template_variables(template)
        needed = _parse_values([item for item in args.values if item.partition("=")[0] in known], known, name)
        unset = [variable for variable in known if variable not in needed and not _is_set(name, variable)]
        _save_values(name, {**needed, **_ask_values(unset, f"hermes utcp add {args.source}", "--set ")})
        _install(name, store.fetch(template, name, options.limits), replace(options, source=template), args)


def _parse_values(items: list[str], known: list[str], name: str) -> dict[str, str]:
    values = {}
    for item in items:
        variable, equals, value = item.partition("=")
        if not equals:
            raise UtcpError(f"write {variable}=VALUE")
        if variable not in known:
            raise UtcpError(f"{name} has no variable {variable}. It uses: {', '.join(known) or 'none'}")
        values[variable] = value
    return values


def _ask_values(missing: list[str], command: str, flag: str = "") -> dict[str, str]:
    if missing and not sys.stdin.isatty():
        raise UtcpError(f"pass the values: {command} {' '.join(f'{flag}{name}=...' for name in missing)}")
    return {variable: getpass.getpass(f"{variable}: ").strip() for variable in missing}


def _save_values(name: str, values: dict[str, str]) -> None:
    from hermes_cli.config import save_env_value

    for variable, value in values.items():
        if value:
            save_env_value(secret_name(name, variable), value)


def _install(name: str, data: dict[str, Any], options: store.Options, args: argparse.Namespace) -> None:
    if store.path_of(name).exists() and not args.force:
        raise UtcpError(f"{name} already exists. Use `hermes utcp refresh {name}`, --name, or --force.")
    stored, manual = store.build(data, options, name)
    known = [*variables(manual.operations), *_source_variables(options)]
    _save_values(name, _parse_values(args.values, known, name))
    store.save(name, stored, options)
    writes = sum(operation.writes for operation in manual.operations)
    print(f"✓ {name}: {len(manual.operations)} tools ({writes} can change data)")
    _print_skipped(manual.skipped)
    _print_missing(name, manual)
    _reload()


def _print_skipped(skipped) -> None:
    for line in skipped[:10]:
        print(f"  skipped {line}")
    if len(skipped) > 10:
        print(f"  … and {len(skipped) - 10} more")


def _is_set(name: str, variable: str) -> bool:
    from hermes_cli.config import get_env_value

    return bool(get_env_value(secret_name(name, variable)))


def _missing(name: str, manual) -> list[str]:
    return [variable for variable in variables(manual.operations) if not _is_set(name, variable)]


def _source_variables(options: store.Options) -> list[str]:
    return store.template_variables(options.source) if isinstance(options.source, dict) else []


def _print_missing(name: str, manual) -> None:
    if missing := _missing(name, manual):
        print(f"  Not set yet: {', '.join(missing)}. Run `hermes utcp set {name}`.")


def _reload() -> None:
    from hermes_cli.plugins_activation import reload_running_gateway

    if (reload_running_gateway() or {}).get("reloaded"):
        print("The running gateway has the change. Start a new chat to use it.")


def _list(_args: argparse.Namespace) -> None:
    names = store.names()
    if not names:
        print("No APIs yet. Add one with `hermes utcp add FILE_OR_URL`.")
    for name in names:
        try:
            api = store.load(name)
        except (UtcpError, OSError, TypeError, ValueError, AttributeError) as exc:
            print(f"{name}: not loaded, {exc}")
            continue
        missing = _missing(name, api.manual)
        print(f"{name}: {len(api.manual.operations)} tools" + (f", not set: {', '.join(missing)}" if missing else ""))


def _show(args: argparse.Namespace) -> None:
    api = store.load(args.name)
    options = api.options
    source = options.source.get("url") if isinstance(options.source, dict) else options.source
    print(f"{api.name}\n  file: {store.path_of(api.name)}\n  source: {source or 'added by hand'}\n"
          f"  asks before: {options.ask}  plain http: {'allowed' if options.allow_http else 'no'}  "
          f"timeout: {options.timeout:g}s")
    missing = _missing(api.name, api.manual)
    for variable in variables(api.manual.operations):
        print(f"  {variable}: {'not set' if variable in missing else 'set'} ({secret_name(api.name, variable)})")
    for operation in tool_names(api).values():
        summary = operation.description.splitlines()[0] if operation.description else ""
        print(f"  {operation.method:6} {operation.name}  {summary[:80]}")
    _print_skipped(api.manual.skipped)


def _refresh(args: argparse.Namespace) -> None:
    before = store.load(args.name)
    options = before.options
    if not options.source:
        raise UtcpError(f"{args.name} was added by hand, so there is nowhere to read it from again")
    stored, manual = store.build(store.fetch(options.source, args.name, options.limits), options, args.name)
    store.save(args.name, stored, options)
    old, new = ({operation.name for operation in item.operations} for item in (before.manual, manual))
    print(f"✓ {args.name}: {len(new)} tools, {len(new - old)} new, {len(old - new)} gone")
    for label, group in (("new", new - old), ("gone", old - new)):
        for name in sorted(group)[:20]:
            print(f"  {label}: {name}")
    _print_skipped(manual.skipped)
    _print_missing(args.name, manual)
    _reload()


def _remove(args: argparse.Namespace) -> None:
    from hermes_cli.config import remove_env_value

    if not store.path_of(args.name).exists():
        raise UtcpError(f"there is no API named {args.name}")
    try:
        api = store.load(args.name)
        wanted = list(dict.fromkeys([*variables(api.manual.operations), *_source_variables(api.options)]))
    except (UtcpError, TypeError, ValueError, AttributeError):
        wanted = []  # a broken file can still be removed; its keys stay in .env
    store.remove(args.name)
    for variable in wanted:
        remove_env_value(secret_name(args.name, variable))
    print(f"✓ Removed {args.name}" + (f" and its {', '.join(wanted)}" if wanted else ""))
    _reload()


def _set(args: argparse.Namespace) -> None:
    api = store.load(args.name)
    known = list(dict.fromkeys([*variables(api.manual.operations), *_source_variables(api.options)]))
    values = _parse_values(args.values, known, args.name)
    options = _chosen(args, api.options)
    if options != api.options:
        store.save_options(args.name, options)
    elif not values:
        if not known:
            print(f"{args.name} needs no keys.")
            return
        unset = [name for name in known if not _is_set(args.name, name)]
        values = _ask_values(unset or known, f"hermes utcp set {args.name}")
    _save_values(args.name, values)
    print(f"✓ {args.name} updated")
    _reload()


def _call(args: argparse.Namespace) -> None:
    api = store.load(args.name)
    named = {operation.name: operation for operation in api.manual.operations}
    operation = named.get(args.operation) or tool_names(api).get(args.operation)
    if operation is None:
        raise UtcpError(f"{args.name} has no operation {args.operation}. See `hermes utcp show {args.name}`.")
    try:
        arguments = json.loads(args.arguments)
    except ValueError as exc:
        raise UtcpError(f"the arguments are not valid JSON: {exc}") from exc
    if not isinstance(arguments, dict):
        raise UtcpError("the arguments must be a JSON object")
    response = call(operation, arguments, api.name, api.options.limits)
    if response.status >= 400:
        raise UtcpError(error_text(response))
    print(json.dumps(readable(response), ensure_ascii=False, indent=2))


_ACTIONS = {"add": _add, "list": _list, "show": _show, "refresh": _refresh, "remove": _remove, "set": _set,
            "call": _call}
