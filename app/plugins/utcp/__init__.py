"""UTCP: HTTP APIs described in JSON, called directly by the agent.

``manual`` reads a UTCP manual, ``openapi`` turns an OpenAPI/Swagger document into one, ``store`` keeps
one file per API in ``<HERMES_HOME>/utcp/``, ``transport`` sends the requests, ``tools`` registers each
operation as an agent tool, ``cli`` is ``hermes utcp``.
"""

from __future__ import annotations

from .cli import run, setup
from .tools import register_tools


def register(ctx) -> None:
    ctx.register_cli_command("utcp", "Add HTTP APIs from a JSON description as agent tools", setup, run)
    register_tools(ctx)
