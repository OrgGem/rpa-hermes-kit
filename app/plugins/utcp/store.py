"""One JSON file per API in ``<HERMES_HOME>/utcp/``, a plain UTCP manual any UTCP client can read.
The user's choices for each API live next to them in ``.options.json``.

The file is a snapshot. Tools change only when the user adds or refreshes the API, so a server
cannot swap a tool's meaning under a running agent, and starting Hermes needs no network.
"""

from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from .manual import Manual, UtcpError, fill, is_loopback, is_manual, parse_manual, variables
from .openapi import Converter, is_openapi
from .transport import Limits, error_text, request

OPTIONS_FILE = ".options.json"
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
ASK = ("writes", "always", "never")


@dataclass(frozen=True)
class Options:
    """What the user chose for one API; kept in ``.options.json``."""

    source: Any = ""  # address, file path, or a UTCP call template
    base_url: str = ""
    only: tuple[str, ...] = ()
    allow_http: bool = False
    ask: str = "writes"
    timeout: float = 120.0

    @property
    def limits(self) -> Limits:
        return Limits(self.allow_http, self.timeout)

    @classmethod
    def read(cls, name: str) -> Options:
        raw = _all_options().get(name) or {}
        options = cls(**{key: raw[key] for key in cls.__dataclass_fields__ if key in raw})
        if options.ask not in ASK:
            raise UtcpError(f"ask in {OPTIONS_FILE} must be one of {', '.join(ASK)}")
        return replace(options, only=tuple(options.only), timeout=float(options.timeout))


@dataclass(frozen=True)
class Api:
    name: str
    manual: Manual
    options: Options


def folder() -> Path:
    from hermes_constants import get_hermes_home

    return get_hermes_home() / "utcp"


def _all_options() -> dict[str, Any]:
    path = folder() / OPTIONS_FILE
    return _parse(path.read_text(encoding="utf-8-sig"), str(path)) if path.is_file() else {}


def save_options(name: str, options: Options | None) -> None:
    """Record *options* for *name*; None forgets them."""
    from utils.files import atomic_json_write

    known = {key: value for key, value in _all_options().items() if key != name}
    if options is not None:
        known[name] = asdict(options)
    folder().mkdir(parents=True, exist_ok=True)
    # Private: a call template may carry literal keys although it should name variables.
    atomic_json_write(folder() / OPTIONS_FILE, known, mode=0o600)


def names() -> list[str]:
    return sorted(path.stem for path in folder().glob("*.json") if NAME.fullmatch(path.stem))


def path_of(name: str) -> Path:
    if not NAME.fullmatch(name):
        raise UtcpError(f"API name {name!r}: use lowercase letters, digits and dashes, at most 32")
    return folder() / f"{name}.json"


def load(name: str) -> Api:
    """The stored API. An OpenAPI file the user dropped into the folder works as it is."""
    path = path_of(name)
    if not path.is_file():
        raise UtcpError(f"there is no API named {name}. See `hermes utcp list`.")
    data = _parse(path.read_text(encoding="utf-8-sig"), str(path))
    options = Options.read(name)
    data, skipped = _as_manual(data, options, name)
    manual = parse_manual(data, name)
    return Api(name, replace(manual, skipped=(*skipped, *manual.skipped)), options)


def save(name: str, data: dict[str, Any], options: Options) -> None:
    from utils.files import atomic_json_write

    path = path_of(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json_write(path, data, mode=0o600)  # private for the same reason as the options
    save_options(name, options)


def remove(name: str) -> None:
    path_of(name).unlink()
    save_options(name, None)


def default_name(data: dict[str, Any], source: str) -> str:
    title = (data.get("info") or {}).get("title") or data.get("name") or Path(source.split("?")[0]).stem
    return re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")[:32].strip("-")


def templates(data: Any) -> list[dict[str, Any]]:
    """The call templates in a UTCP client config, or *data* itself when it is one."""
    if not isinstance(data, dict):
        return []
    if isinstance(data.get("manual_call_templates"), list):
        return [item for item in data["manual_call_templates"] if isinstance(item, dict)]
    return [data] if "call_template_type" in data else []


def template_variables(template: dict[str, Any]) -> list[str]:
    return variables(parse_manual({"tools": [_discovery_tool(template)]}, "").operations)


def _discovery_tool(template: dict[str, Any]) -> dict[str, Any]:
    return {"name": "discover", "tool_call_template": template}


def fetch(source: Any, name: str, limits: Limits) -> Any:
    """Read a description from a path, an address, or where a call template points."""
    if isinstance(source, dict):
        kind = source.get("call_template_type")
        if kind == "text":
            if source.get("content"):
                return _parse(str(source["content"]), name)
            source = str(source.get("file_path") or "")
        elif kind != "http":
            raise UtcpError(f"call template type {kind!r} is not supported, only 'http' and 'text'")
        else:
            return _download_template(source, name, limits)
    if source.startswith(("http://", "https://")):
        return _parse_response(request("GET", source, limits), source)
    path = Path(source).expanduser()
    if not path.is_file():
        raise UtcpError(f"file not found: {path}")
    return _parse(path.read_text(encoding="utf-8-sig"), str(path))


def _download_template(template: dict[str, Any], name: str, limits: Limits) -> Any:
    from .transport import call

    manual = parse_manual({"tools": [_discovery_tool(template)]}, name)
    if manual.skipped:
        raise UtcpError(manual.skipped[0])
    return _parse_response(call(manual.operations[0], {}, name, limits), str(template.get("url")))


def _parse_response(response, source: str) -> Any:
    if response.status >= 400:
        raise UtcpError(f"{source} answered {error_text(response)[:300]}")
    return _parse(response.text, source)


def _parse(text: str, source: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except ValueError as exc:
        if text.lstrip()[:1] in ("{", "["):
            raise UtcpError(f"{source} is not valid JSON: {exc}") from exc
        import hermes_yaml

        try:
            data = hermes_yaml.safe_load(text)
        except Exception as exc:  # any YAML scanner error means the same thing here
            raise UtcpError(f"{source} is neither valid JSON nor YAML: {str(exc)[:200]}") from exc
        # Dates and other YAML types have no JSON form; the manual is JSON.
        data = json.loads(json.dumps(data, default=str)) if isinstance(data, dict) else data
    if not isinstance(data, dict):
        raise UtcpError(f"{source} does not hold a JSON object")
    return data


def _as_manual(data: dict[str, Any], options: Options, name: str) -> tuple[dict[str, Any], list[str]]:
    if is_manual(data):
        return data, []
    if not is_openapi(data):
        raise UtcpError("not a UTCP manual (needs `tools`) nor an OpenAPI document (needs `openapi` and `paths`)")
    source = options.source
    if isinstance(source, dict):
        source = fill(str(source.get("url") or ""), name)
    converter = Converter(data, source_url=source if source.startswith("http") else "", base_url=options.base_url)
    return converter.convert(), converter.skipped


def build(data: dict[str, Any], options: Options, name: str) -> tuple[dict[str, Any], Manual]:
    """Turn a fetched description into the manual to store, checked the way calls will be."""
    template = options.source if isinstance(options.source, dict) else {}
    manual_data, skipped = _as_manual(data, options, name)
    tools = [_with_auth(tool, template.get("auth_tools")) for tool in manual_data["tools"]]
    if options.only:
        tools = [tool for tool in tools if _wanted(tool, options.only)]
    manual_data = {**manual_data, "tools": tools}
    manual = parse_manual(manual_data, name)
    if not manual.operations:
        reasons = [*skipped, *manual.skipped]
        raise UtcpError("no usable tools" + (f": {'; '.join(reasons[:5])}" if reasons else ""))
    source = template.get("url") or options.source or ""
    remote = str(source).startswith("http") and not is_loopback(str(source))
    for operation in manual.operations:
        if remote and not options.base_url and is_loopback(operation.url):
            raise UtcpError(f"{source} describes tools on this machine ({operation.url}). If that is intended, "
                            "download the file and add it from disk, or pass --base-url.")
    return manual_data, replace(manual, skipped=(*skipped, *manual.skipped))


def _with_auth(tool: Any, auth: Any) -> Any:
    """UTCP ``auth_tools``: the config's credentials for tools that need some, public tools untouched."""
    call = tool.get("tool_call_template") if isinstance(tool, dict) else None
    if not auth or not isinstance(call, dict) or not call.get("auth"):
        return tool
    return {**tool, "tool_call_template": {**call, "auth": auth}}


def _wanted(tool: Any, patterns: tuple[str, ...]) -> bool:
    if not isinstance(tool, dict):
        return False
    labels = [str(tool.get("name")), *(str(tag) for tag in tool.get("tags") or [])]
    return any(fnmatch.fnmatchcase(label.lower(), pattern.lower()) for label in labels for pattern in patterns)
