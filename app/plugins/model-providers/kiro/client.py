"""Hermes' ACP client with Kiro's names in its messages."""

from __future__ import annotations

from agent.acp_client import ACPClient


class KiroACPClient(ACPClient):
    default_command = "kiro-cli"
    marker_base_url = "acp://kiro"
    placeholder_model = "auto"  # Kiro's own router: leave the session on its default
    label = "Kiro"
    auth_required_hint = "Run `hermes auth add kiro` to sign in."
    missing_command_hint = "Install Kiro CLI from https://kiro.dev/docs/cli/installation/ or set KIRO_CLI_PATH."
