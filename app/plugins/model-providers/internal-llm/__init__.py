"""The organization's own LLM: OIDC sign-in (public client + PKCE), then an OpenAI-compatible API.

Built for NocoBase with ``plugin-ai-api`` behind its built-in OIDC provider. ``settings.py`` reads the
config, ``oidc.py`` talks to the identity server, ``account.py`` owns the sign-in, ``catalog.py`` the models.
"""

from __future__ import annotations

from providers import register_provider
from providers.base import ProviderProfile

from .account import SIGN_IN, account_status, auth_handler, disconnect_account, refresh_credential, start_pkce_login
from .settings import PROVIDER, display_name


class InternalLLMProfile(ProviderProfile):
    def fetch_models(self, *, api_key=None, base_url=None, timeout=8.0):
        from .catalog import list_models

        return list_models(api_key=api_key, base_url=base_url, timeout=timeout)

    def live_context_length(self, model, *, api_key="", base_url=""):
        from .catalog import context_length

        return context_length(model, api_key=api_key, base_url=base_url)

    def client_headers(self, *, base_url, api_key="", has_images=False):
        from .catalog import role_headers

        return role_headers(base_url)


register_provider(InternalLLMProfile(
    name=PROVIDER,
    display_name=display_name(),
    description="Your organization's LLM, signed in through its OIDC server",
    auth_type="oauth_external",
    supports_health_check=False,
    supports_vision=True,
    auth_handler=auth_handler,
    refresh_credential=refresh_credential,
    account_card={"name": display_name(), "flow": "pkce", "cli_command": SIGN_IN,
                  "subtitle": "Sign in with your organization account"},
    account_status=account_status,
    start_pkce_login=start_pkce_login,
    disconnect_account=disconnect_account,
    single_use_refresh_token=True,
))
