"""Recognise a send result that says "this destination may not be answered".

A decline is definite: retrying it, or falling back to another way of sending the same text, would
deliver what was refused. Local chats use it for a question no one is there to answer
(``gateway/session_local.py``).
"""

from __future__ import annotations

from typing import Any

# Set on a structured decline (preferred signal).
EGRESS_DECLINE_CODE = "egress_declined"

# Fallback signal: the uniform decline sentence. Matched
# case-insensitively on this fragment ONLY — the rest of the sentence is
# deliberately uninformative (finding F-005) and must not be parsed.
EGRESS_DECLINE_MARKER = "egress declined:"

# Transport-ambiguity text. A lost ack means the frame MAY have been delivered,
# so it is never an authorization refusal. Needed because the text-only branch
# of `declined_send` sees no structured `ambiguous` flag to check.
_AMBIGUOUS_MARKER = "ack lost"


def is_egress_decline(result: Any) -> bool:
    """True when *result* is a REFUSAL of the destination.

    A decline is distinguished from every other outbound failure by three
    properties, all required:

    * it failed (``success`` is falsey),
    * it is DEFINITE — an ``ambiguous`` result (lost ack, mid-write drop) says
      the frame may well have been applied, so it is a transport outcome, not
      an authorization one,
    * it carries the decline code, or its uniform decline text.
    """
    if not isinstance(result, dict):
        return False
    if result.get("success"):
        return False
    if result.get("ambiguous"):
        return False
    if str(result.get("code") or "") == EGRESS_DECLINE_CODE:
        return True
    return EGRESS_DECLINE_MARKER in str(result.get("error") or "").lower()


def declined_send(result: Any) -> bool:
    """True when a SEND RESULT object carries a destination refusal.

    Checks ``raw_response`` when the sender filled it, otherwise the error text against the
    uniform decline marker.
    """
    raw = getattr(result, "raw_response", None)
    if isinstance(raw, dict):
        return is_egress_decline(raw)
    error = getattr(result, "error", None)
    if not error:
        return False
    if _AMBIGUOUS_MARKER in str(error).lower():
        # The text cannot carry `ambiguous`: a lost ack may well have been delivered,
        # so it is a transport outcome, never a refusal.
        return False
    return is_egress_decline({"success": False, "error": error})
