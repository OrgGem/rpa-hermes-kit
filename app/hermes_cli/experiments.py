"""Feature tests. Never use one for entitlements. ``experiment_group`` needs no account and no network: this
machine draws its own half and remembers it.
"""
from __future__ import annotations

import json
import logging
import secrets
import time
from pathlib import Path
from typing import Literal

_log = logging.getLogger(__name__)


# A machine can join a test only this long after its first session.
_JOIN_WINDOW_S = 86_400
_GROUPS_FILENAME = "experiments.json"


def experiment_group(name: str) -> Literal["on", "off"] | None:
    """This machine's half of a feature test, or None when it is not in the test.

    The caller decides what None means: the routine offer waits for the result (``cron/routine_offer.py``).

    * Drawn 50/50 once, kept in the root Hermes home and shared by every profile, so one person never
      sees both versions. A drawn group stands until the test leaves the code, whatever changes later.
    * Only a machine whose shared metrics are sent can be compared, so only such a machine is drawn.
      One that answered no is None.
    * Only a machine under a day old joins. An older one has already used Hermes without the test.
    * Until the metrics question is answered, a machine under a day old reads ``off`` and nothing is
      written: shown the feature first and drawn ``off`` a minute later, it would have seen both.

    Unreadable or unwritable state reads None and is never redrawn. Can change during a session.
    """
    from hermes_cli.observability.shared_metrics_experiments import EXPERIMENTS

    if name not in EXPERIMENTS:
        return None
    try:
        return _local_group(name)
    except Exception:  # health: allow BLE001 -- a test must never break the feature it gates
        _log.debug("Experiment group %s unavailable", name, exc_info=True)
        return None


def _local_group(name: str) -> Literal["on", "off"] | None:
    from hermes_cli.config import read_raw_config_readonly
    from hermes_cli.install_identity import _install_id_file_lock
    from hermes_cli.observability.shared_metrics_consent import consent_state
    from hermes_constants import get_default_hermes_root, get_hermes_home
    from utils import atomic_json_write

    root = get_default_hermes_root(home=get_hermes_home())
    path = root / _GROUPS_FILENAME
    groups = _read_groups(path)
    if name in groups:
        return _known(groups[name])
    consent = consent_state(read_raw_config_readonly() or {})
    if (consent["decided"] and not consent["send"]) or not _machine_is_new(root):
        return None
    if not consent["decided"]:
        return "off"
    with _install_id_file_lock(root):
        groups = _read_groups(path)
        if name not in groups:  # another process may have drawn while this one waited
            groups[name] = secrets.choice(("on", "off"))
            atomic_json_write(path, groups, mode=0o600)
    return _known(groups[name])


def _known(group: object) -> Literal["on", "off"] | None:
    return "on" if group == "on" else "off" if group == "off" else None


def _read_groups(path: Path) -> dict[str, object]:
    """The drawn groups; empty only when none were ever drawn. Raises on a damaged file."""
    try:
        groups = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    if not isinstance(groups, dict):
        raise ValueError(f"{path.name} is not a mapping")
    return groups


def _machine_is_new(root: Path) -> bool:
    """No profile here had its first session more than a day ago. An unreadable store raises."""
    from hermes_cli.observability.shared_metrics_snapshot import _first_session_started_at

    oldest = time.time() - _JOIN_WINDOW_S
    return all(_first_session_started_at(home) > oldest for home in (root, *(root / "profiles").glob("*")))
