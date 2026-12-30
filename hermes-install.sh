#!/usr/bin/env bash
# Install Hermes from this folder. Run it once; start the app with ./hermes-start.sh.
#
#   ./hermes-install.sh [--minimal]
#
#   --minimal   skip Chromium (agent browser) and cua-driver (computer use)
#
# Needs internet access and about 5 GB of free disk space. Settings and chats live in
# HERMES_HOME (default ~/.hermes), never in this folder.
set -euo pipefail

kit="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
app="$kit/app"
options=()
for option in "$@"; do
    case "$option" in
        --minimal) options=(--minimal) ;;
        -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p;}' "${BASH_SOURCE[0]}"; exit 0 ;;
        *) printf 'unknown option: %s (see --help)\n' "$option" >&2; exit 2 ;;
    esac
done
fail() { printf 'hermes-install: %s\n' "$1" >&2; exit 1; }

command -v curl >/dev/null || fail 'curl is required; install it and run this again'
if [ "$(uname -s)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
    fail "Xcode Command Line Tools are required; run 'xcode-select --install' first"
fi
# An installed kit reuses what it has, so only a first install needs the space.
if [ ! -f "$app/.hermes/kit-install" ]; then
    free_kb="$(df -Pk "$kit" | awk 'NR==2 {print $4}')"
    [ "$free_kb" -ge 5000000 ] || fail "about 5 GB of free disk space is needed, $((free_kb / 1000000)) GB is free"
fi

setup=()
[ "${#options[@]}" -eq 0 ] || setup+=(--without=chromium --without=cua-driver)
# Another Hermes on this machine keeps its `hermes` command; this copy starts from its own launcher.
# A command whose folder is gone (this kit before it was moved) is dead, and setup refuses to
# overwrite it, so remove it first.
for name in hermes hermes-acp; do
    command_file="$HOME/.local/bin/$name"
    [ -e "$command_file" ] && ! grep -qF "$app/" "$command_file" || continue
    owner="$(sed -n "s/^exec '\{0,1\}\(\/.*\)\/\.hermes\/bin\/hermes.*/\1/p" "$command_file")"
    if [ -n "$owner" ] && [ ! -d "$owner" ]; then
        rm -f "$command_file"
    elif [ "$name" = hermes ]; then
        printf 'Keeping the existing %s; use ./hermes-start.sh cli for this copy.\n' "$command_file"
        setup+=(--no-publish)
    fi
done

bash "$app/setup-hermes.sh" ${setup[@]+"${setup[@]}"} | sed '/^Next steps:/,$d'
"$app/.hermes/bin/hermes" desktop --source --build-only --hermes-root "$app"
printf '%s\n' "$app" ${options[@]+"${options[@]}"} > "$app/.hermes/kit-install"

printf '\nHermes is installed. Start it with:\n  %s/hermes-start.sh\n' "$kit"
