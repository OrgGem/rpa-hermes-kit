#!/usr/bin/env bash
# Start Hermes from this folder (run ./hermes-install.sh once first).
#
#   ./hermes-start.sh               open the Desktop app
#   ./hermes-start.sh cli [ARGS...] chat in this terminal, or run any hermes command
#   ./hermes-start.sh gateway       run the gateway alone (cron, remote Desktop, Webapp), no window
#
# To run the gateway at login instead: ./hermes-start.sh cli gateway install
set -euo pipefail

kit="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
app="$kit/app"
receipt="$app/.hermes/kit-install"
case "${1:-}" in
    ''|cli|gateway) ;;
    -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p;}' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) printf 'unknown argument: %s (see --help)\n' "$1" >&2; exit 2 ;;
esac

if [ ! -f "$receipt" ]; then
    printf 'Hermes is not installed yet. Run %s/hermes-install.sh first.\n' "$kit" >&2
    exit 1
fi
# The launchers and the Python environment name this folder by its full path.
if [ "$(sed -n 1p "$receipt")" != "$app" ]; then
    printf 'This folder was moved; repairing the installation...\n' >&2
    option="$(sed -n 2p "$receipt")"
    "$kit/hermes-install.sh" ${option:+"$option"} >&2
fi

hermes="$app/.hermes/bin/hermes"
case "${1:-}" in
    cli) shift; exec "$hermes" "$@" ;;
    gateway) shift; exec "$hermes" gateway run "$@" ;;
    *) exec "$hermes" desktop --source --hermes-root "$app" ;;
esac
