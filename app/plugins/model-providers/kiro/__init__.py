"""Kiro subscription through the official Kiro CLI, spoken to over ACP (``kiro-cli acp``).

The CLI owns the login and the tokens. Its own tools are refused (Hermes answers every permission
request with "cancelled"), so commands and edits still go through Hermes' tools and approvals.
"""

from __future__ import annotations

from providers import register_provider
from providers.base import ProviderProfile

from .cli import INSTALL_HINT, PROVIDER, account_status, auth_handler


class KiroProfile(ProviderProfile):
    def create_client(self, **client_kwargs):
        from .client import KiroACPClient

        return KiroACPClient(**{**client_kwargs, "command": client_kwargs.get("command") or self.process_command,
                                "args": client_kwargs.get("args") or list(self.process_args)})

    def external_auth_evidence(self):
        status = account_status()
        return status["logged_in"], status["source"]

    def setup_status(self, **_kwargs):
        from .cli import _binary

        logged_in = account_status()["logged_in"]
        return {"available": _binary() is not None, "logged_in": logged_in, "plan": "", "detail": "",
                "login_command": "hermes auth add kiro"}

    def discover_models(self, **_kwargs):
        from .cli import _binary

        binary = _binary()
        if binary is None or not account_status()["logged_in"]:
            return None
        ids = self.create_client(command=binary).list_models(timeout_seconds=30.0)
        return [{"id": model, "label": model, "note": ""} for model in dict.fromkeys(("auto", *ids))]

    def missing_command_hint(self):
        return INSTALL_HINT


register_provider(KiroProfile(
    name=PROVIDER,
    display_name="Kiro",
    description="Kiro subscription via Kiro CLI",
    signup_url="https://kiro.dev/docs/cli/installation/",
    auth_type="external_process",
    base_url="acp://kiro",
    process_command="kiro-cli",
    # Untrusted: a repository's own Kiro hooks and MCP servers must not start behind Hermes' approvals.
    process_args=("acp", "--workspace-trust", "untrusted"),
    process_command_env_vars=("KIRO_CLI_PATH",),
    process_args_env_var="KIRO_ACP_ARGS",
    login_args=("login",),
    supports_health_check=False,
    supports_model_listing=False,
    fallback_models=("auto",),
    auth_handler=auth_handler,
    account_card={"name": "Kiro", "flow": "external", "cli_command": "hermes auth add kiro",
                  "docs_url": "https://kiro.dev/docs/cli/authentication/"},
    account_status=account_status,
))
