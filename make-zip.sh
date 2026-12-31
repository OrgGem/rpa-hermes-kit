#!/usr/bin/env bash
# Pack this folder into a zip to install on other machines: ./make-zip.sh [OUTPUT.zip]
#
# Works on an installed copy too: downloaded dependencies, built output and .env (it can
# hold API keys) stay out, and so do CI checks, release packaging and screenshots, which nothing
# here runs. The zip unpacks into a `hermes/` folder.
set -euo pipefail

kit="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
command -v zip >/dev/null || { printf 'make-zip: the zip command is required\n' >&2; exit 1; }
# proxy.conf goes to every machine; a login belongs in that machine's own copy.
if grep -Eq '^[[:space:]]*((username|password)[[:space:]]*=[[:space:]]*[^[:space:]]|proxy[[:space:]]*=.*@)' "$kit/proxy.conf" 2>/dev/null; then
    printf 'make-zip: move the username and password out of %s into ~/.hermes/proxy.conf first\n' "$kit/proxy.conf" >&2
    exit 1
fi
out="${1:-$kit/dist/hermes.zip}"
mkdir -p "$(dirname "$out")"
out="$(cd "$(dirname "$out")" && pwd -P)/$(basename "$out")"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
mkdir "$stage/hermes"
cd "$kit"
find . \( -name node_modules -o -name __pycache__ -o -name .git -o -name .DS_Store \
    -o -name '*.tsbuildinfo' -o -name .env -o -name .hermes-update.lock -o -path ./dist \
    -o -path ./app/.hermes -o -path ./app/.build -o -path ./app/ui-tui/dist -o -path ./app/web/dist \
    -o -path ./app/apps/desktop/dist -o -path ./app/apps/desktop/dist-webapp \
    -o -path ./app/apps/desktop/build -o -path ./app/apps/desktop/release \
    -o -path ./app/apps/desktop/packaging -o -path ./app/apps/desktop/assets/appx \
    -o -path ./app/scripts/ci -o -path ./app/scripts/releases -o -path ./app/scripts/desktop_rig \
    -o -path ./app/scripts/sandbox -o -path ./app/plugins/hermes-achievements/docs \
    \) -prune -o \( -type f -o -type l \) -print > "$stage/files"
tar -cf - -T "$stage/files" | tar -xf - -C "$stage/hermes"
rm -f "$out"
(cd "$stage" && zip -qry "$out" hermes)
printf '%s (%s)\n' "$out" "$(du -h "$out" | cut -f1)"
