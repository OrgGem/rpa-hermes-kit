"""Rebuild queued native routes from currently verified connector provenance."""
import logging
from typing import Any

from gateway.session_envelope import restore_native_source
from gateway.session_persistence import authority_persistence
from persistence.core.errors import AuthorityRefusal

logger = logging.getLogger(__name__)

def _latest_native(authority: Any, owner: str) -> Any:
    """The session's newest native admission payload, or None (one newest-first read, not its history)."""
    row = authority_persistence(authority).admissions.latest_admission(session_id=owner,
                                                                       payload_marker='native_text_v1')
    return row.payload if row is not None else None


def recovered_native_source(runner: Any, authority: Any, entry: Any, owner: str) -> Any:
    """Old routing entries may lack a receiving bot; a verified admission names it.

    Never infer a primary transport from an unverified stored profile. The regular
    recovery preflight still checks every queued sender before scheduling any work.
    """
    payload = _latest_native(authority, owner)
    if payload is not None:
        try:
            return restore_native_source(payload, runner)
        except AuthorityRefusal:
            pass  # the authority reports the precise refusal without consuming the queue
    return runner._restored_source(entry)
