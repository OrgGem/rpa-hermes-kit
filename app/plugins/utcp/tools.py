"""Each operation as an agent tool named ``utcp__<api>__<operation>``.

Plugin tools sit behind Hermes' tool search, so an API with hundreds of operations adds a short
listing to the prompt rather than hundreds of schemas.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from functools import partial
from typing import Any

from tools.registry import tool_error

from . import store
from .manual import Operation, UtcpError
from .transport import call, error_text, readable

logger = logging.getLogger(__name__)
_MAX_NAME = 64  # what the model APIs accept
_SHOWN_ARGUMENTS = 1500


def tool_names(api: store.Api) -> dict[str, Operation]:
    """Agent tool name -> operation, valid for every model API and unique."""
    out: dict[str, Operation] = {}
    for operation in api.manual.operations:
        name = f"utcp__{api.name}__" + re.sub(r"[^A-Za-z0-9_-]+", "_", operation.name)
        if len(name) > _MAX_NAME or name in out:
            digest = hashlib.sha256(operation.name.encode()).hexdigest()[:8]
            name = f"{name[:_MAX_NAME - 9]}_{digest}"
        if name in out:
            logger.warning("UTCP API %s describes %s twice; the first one is used", api.name, operation.name)
            continue
        out[name] = operation
    return out


def register_tools(ctx) -> None:
    for name in store.names():
        try:
            api = store.load(name)
        except (UtcpError, OSError, TypeError, ValueError, AttributeError) as exc:
            # One broken file must not take the other APIs down.
            logger.warning("UTCP API %s was not loaded: %s", name, exc)
            continue
        for tool, operation in tool_names(api).items():
            ctx.register_tool(
                name=tool, toolset=f"utcp-{api.name}", handler=partial(_run, api, operation), emoji="🔌",
                schema={"name": tool, "description": operation.description or operation.name,
                        "parameters": operation.inputs})


def _run(api: store.Api, operation: Operation, args: dict[str, Any], **_context: Any) -> str:
    try:
        response = call(operation, dict(args or {}), api.name, api.options.limits,
                        confirm=partial(_confirm, api, operation, args))
    except UtcpError as exc:
        return tool_error(f"{api.name}: {exc}")
    if response.status >= 400:
        return tool_error(f"{api.name}: {error_text(response)}", status=response.status)
    return json.dumps({"status": response.status, "result": readable(response)}, ensure_ascii=False)


def _confirm(api: store.Api, operation: Operation, args: dict[str, Any]) -> None:
    """Ask before a request that can change something, unless the user already said always."""
    ask = api.options.ask
    if ask == "never" or (ask == "writes" and not operation.writes):
        return
    from agent.redact import redact_sensitive_text
    from approval.context import get_current_session_key
    from approval.gate import is_approval_bypass_active, is_approved
    from approval.prompt import request_elicitation_consent

    key = f"utcp:{api.name}/{operation.name}"
    if is_approval_bypass_active() or is_approved(get_current_session_key(), key):
        return
    shown = redact_sensitive_text(json.dumps(args, ensure_ascii=False, indent=2, default=str), force=True)
    if len(shown) > _SHOWN_ARGUMENTS:
        shown = shown[:_SHOWN_ARGUMENTS].rstrip() + "\n… (cut)"
    answer = request_elicitation_consent(
        f"{operation.method} {operation.url}\n\nArguments:\n{shown}",
        f"Run {operation.name} on {api.name}? It can change data there.",
        surface=f"utcp/{api.name}", title=f"API call to {api.name}", remember_key=key)
    if answer != "accept":
        raise UtcpError(
            f"the user did not approve {operation.name}. Nothing was sent. Do not retry unless they ask. "
            f"To allow it without asking, they can run `hermes utcp set {api.name} --ask never`.")
