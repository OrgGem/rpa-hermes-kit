"""Shared branded HTML renderer for loopback and web OAuth callback pages.

Every browser-based sign-in callback (provider PKCE/DPoP, Codex/OpenRouter
loopback, MCP OAuth, and remote gateway connections) lands the user on a
short-lived tab. This module renders one self-contained, script-free page
in the Desktop's default look (light + dark via ``prefers-color-scheme``; system fonts, so the
page loads nothing) and attaches strict no-referrer / no-store / CSP
headers so callback query parameters (``code`` / ``state``) never leak.
"""

from __future__ import annotations

import base64
import hashlib
import html
from http.server import BaseHTTPRequestHandler

_VALID_STATUSES = frozenset({"success", "canceled", "error"})

CALLBACK_SECURITY_HEADERS: dict[str, str] = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'none'; "
        "style-src 'unsafe-inline'; "
        "base-uri 'none'; "
        "form-action 'none'; "
        "frame-ancestors 'none'"
    ),
}

# Browsers honour this for a tab a script opened or one with no earlier page to go back to.
_CLOSE_SCRIPT = "window.close()"
_CLOSE_CSP = "; script-src 'sha256-{}'".format(
    base64.b64encode(hashlib.sha256(_CLOSE_SCRIPT.encode()).digest()).decode("ascii"))

# The app's mark on its tile (apps/desktop/src/components/brand-glyph.tsx).
_BRAND_MARK = (
    '<svg class="mark" viewBox="0 0 24 24" aria-hidden="true">'
    '<defs><linearGradient id="tile" x2="0" y2="1"><stop stop-color="#3ba0ff"/>'
    '<stop offset="1" stop-color="#0068e0"/></linearGradient></defs>'
    '<rect width="24" height="24" rx="5.4" fill="url(#tile)"/>'
    '<g fill="#fff"><rect x="6.3" y="5.5" width="3.4" height="13" rx="1.7"/>'
    '<rect x="14.3" y="5.5" width="3.4" height="13" rx="1.7"/>'
    '<rect x="9" y="10.4" width="6" height="3.2"/></g></svg>'
)

_STYLESHEET = """\
:root {
  color-scheme: light dark;
  --bg: #f5f5f7;
  --card: #ffffff;
  --fg: #1d1d1f;
  --muted: #6e6e73;
  --pill: #f0f0f3;
  --shadow: 0 1px 2px rgba(0, 0, 0, 0.04), 0 12px 40px rgba(0, 0, 0, 0.08);
  --dot-success: #34c759;
  --dot-canceled: #ff9500;
  --dot-error: #ff3b30;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #1c1c1e;
    --card: #2c2c2e;
    --fg: #f5f5f7;
    --muted: #a1a1a6;
    --pill: #3a3a3c;
    --shadow: 0 12px 40px rgba(0, 0, 0, 0.4);
  }
}
*, *::before, *::after { box-sizing: border-box; }
body {
  margin: 0;
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: var(--bg);
  color: var(--fg);
  font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", system-ui, sans-serif;
  -webkit-font-smoothing: antialiased;
}
.card {
  width: 100%;
  max-width: 400px;
  padding: 40px 32px 32px;
  border-radius: 20px;
  background: var(--card);
  box-shadow: var(--shadow);
  text-align: center;
}
.mark {
  display: block;
  width: 64px;
  height: 64px;
  margin: 0 auto 20px;
}
h1 {
  margin: 0;
  font-size: 22px;
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.01em;
}
p.subtitle {
  margin: 8px auto 0;
  max-width: 320px;
  font-size: 14px;
  line-height: 1.5;
  color: var(--muted);
  text-wrap: balance;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-top: 20px;
  padding: 6px 12px;
  border-radius: 999px;
  background: var(--pill);
  font-size: 13px;
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  flex: none;
}
.status-success .dot { background: var(--dot-success); }
.status-canceled .dot { background: var(--dot-canceled); }
.status-error .dot { background: var(--dot-error); }"""


def _normalize_status(status: str) -> str:
    return status if status in _VALID_STATUSES else "error"


def render_oauth_callback_page(
    *,
    heading: str,
    subtitle: str = "You can close this tab and return to Hermes Agent.",
    status: str = "success",
    pill: str | None = None,
    title: str | None = None,
) -> str:
    """Render the shared card HTML for an OAuth callback."""
    safe_status = _normalize_status(status)
    safe_heading = html.escape(heading, quote=True)
    safe_subtitle = html.escape(subtitle, quote=True)
    safe_title = html.escape(title or f"{heading.rstrip('.')} — Hermes Agent", quote=True)
    pill_html = ""
    if pill and pill.strip():
        safe_pill = html.escape(pill.strip(), quote=True)
        pill_html = (
            '<div class="pill">'
            '<span class="dot" aria-hidden="true"></span>'
            f"<span>{safe_pill}</span>"
            "</div>"
        )
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        '<meta name="referrer" content="no-referrer">\n'
        f"<title>{safe_title}</title>\n"
        f"<style>{_STYLESHEET}</style>\n"
        "</head>\n"
        "<body>\n"
        f'<main class="card status-{safe_status}" role="status" aria-live="polite">\n'
        f"{_BRAND_MARK}\n"
        f"<h1>{safe_heading}</h1>\n"
        f'<p class="subtitle">{safe_subtitle}</p>\n'
        f"{pill_html}\n"
        "</main>\n"
        "</body>\n"
        "</html>\n"
    )


def render_provider_callback_page(
    display_name: str,
    *,
    error: str | None = None,
    title_override: str | None = None,
    close_tab: bool = False,
) -> str:
    """Render a provider loopback callback page (success / canceled / error). ``close_tab``: a success page
    closes itself; send it with ``send_callback_html(..., close_tab=True)``, whose CSP allows that script."""
    label = (display_name or "Provider").strip() or "Provider"
    if error == "access_denied":
        return render_oauth_callback_page(
            heading="Sign-in canceled.",
            subtitle="You can close this tab and try again from Hermes Agent.",
            status="canceled",
            pill=label,
            title=title_override or f"{label} sign-in canceled — Hermes Agent",
        )
    if error:
        return render_oauth_callback_page(
            heading="Sign-in did not complete.",
            subtitle="Return to Hermes Agent for details and try again.",
            status="error",
            pill=label,
            title=title_override or f"{label} authorization failed — Hermes Agent",
        )
    page = render_oauth_callback_page(
        heading="Authorization received.",
        subtitle="Return to Hermes Agent to confirm sign-in completed. You can close this tab.",
        status="success",
        pill=label,
        title=title_override or f"{label} authorization received — Hermes Agent",
    )
    return page.replace("</body>", f"<script>{_CLOSE_SCRIPT}</script>\n</body>") if close_tab else page


def send_callback_html(
    handler: BaseHTTPRequestHandler,
    body: str,
    *,
    status: int = 200,
    close_tab: bool = False,
) -> None:
    """Write a complete UTF-8 HTML callback response with standard security headers."""
    payload = body.encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(payload)))
    for key, value in CALLBACK_SECURITY_HEADERS.items():
        handler.send_header(key, value + _CLOSE_CSP if close_tab and key == "Content-Security-Policy" else value)
    handler.end_headers()
    handler.wfile.write(payload)
