"""Kiro CLI's own sign-in commands. Hermes never reads or stores Kiro's tokens."""

from __future__ import annotations

import json
import subprocess
import threading
import time
from typing import Any

from hermes_cli.auth_constants import AuthError

PROVIDER = "kiro"
INSTALL_HINT = "Install Kiro CLI from https://kiro.dev/docs/cli/installation/, then sign in."
_STATUS_TTL = 2.0
_status: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}
_status_lock = threading.Lock()


def _binary() -> str | None:
    from hermes_cli.auth_external_process import external_process_command_and_path
    from providers import get_provider_profile

    return external_process_command_and_path(get_provider_profile(PROVIDER))[1]


def _env() -> dict[str, str]:
    """The environment the chat runs Kiro in, so both see the same login."""
    from agent.acp_client import _build_subprocess_env

    return _build_subprocess_env()


def _account_label(account: Any) -> str:
    if not isinstance(account, dict):
        return "Kiro"
    return next((str(account[key]) for key in ("email", "username", "accountType", "provider") if account.get(key)), "Kiro")


def _whoami(binary: str, env: dict[str, str]) -> dict[str, Any]:
    try:
        result = subprocess.run([binary, "whoami", "--format", "json"], env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {"logged_in": False, "source": None}
    if result.returncode != 0:
        return {"logged_in": False, "source": None}
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        answer = {}
    account = answer.get("account", answer) if isinstance(answer, dict) else None
    return {"logged_in": True, "source": PROVIDER, "source_label": _account_label(account)}


def account_status() -> dict[str, Any]:
    """Whether Kiro CLI is signed in. ``whoami`` is a local command of about 20 ms, and several surfaces ask
    in the same moment, so one answer serves them briefly."""
    binary = _binary()
    if binary is None:
        return {"logged_in": False, "source": None}
    env = _env()
    if env.get("KIRO_API_KEY", "").strip():
        return {"logged_in": True, "source": "env_var", "source_label": "KIRO_API_KEY"}
    key = (binary, env.get("HOME", ""))
    with _status_lock:
        expires, status = _status.get(key, (0.0, {}))
        if expires <= time.monotonic():
            status = _whoami(binary, env)
            _status[key] = (time.monotonic() + _STATUS_TTL, status)
        return dict(status)


def _run(*args: str) -> int:
    binary = _binary()
    if binary is None:
        raise AuthError(f"Kiro CLI is not installed. {INSTALL_HINT}", provider=PROVIDER, code="kiro_cli_missing")
    code = subprocess.run([binary, *args], env=_env(), check=False).returncode
    with _status_lock:
        _status.clear()
    return code


def _add(args: Any) -> None:
    from hermes_cli.auth_device_flow import _can_open_graphical_browser, _is_remote_session

    remote = getattr(args, "no_browser", False) or _is_remote_session() or not _can_open_graphical_browser()
    if _run("login", *(("--use-device-flow",) if remote else ())) != 0:
        # Kiro refuses to log in over an existing login; that is not a failure for the user.
        if not account_status()["logged_in"]:
            raise AuthError("Kiro CLI did not finish the sign-in.", provider=PROVIDER, code="kiro_login_failed")
    print("Signed in to Kiro. Pick a model with `hermes model`.")


def _print_status() -> None:
    status = account_status()
    if status["logged_in"]:
        print(f"kiro: signed in ({status['source_label']})")
    else:
        print("kiro: signed out, run `hermes auth add kiro`" if _binary() else f"kiro: Kiro CLI not found. {INSTALL_HINT}")


def auth_handler(action: str, args: Any) -> bool:
    handlers = {"add": _add, "status": lambda _args: _print_status(), "logout": lambda _args: _run("logout")}
    handler = handlers.get(action)
    if handler is None:
        return False
    handler(args)
    return True
