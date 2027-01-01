#!/usr/bin/env bash
# Start a fresh Linux session for a single job step. Do not reuse a user's display.
set -euo pipefail
if [[ $(uname -s) != Linux ]]; then
  exec "$@"
fi
# Xvfb is also available in Fedora containers without Debian's xvfb-run wrapper.
exec dbus-run-session -- bash -ec '
  display=$(mktemp)
  Xvfb -displayfd 3 -nolisten tcp -screen 0 1600x1000x24 3>"$display" &
  server=$!
  trap "kill $server 2>/dev/null || true" EXIT
  for i in {1..100}; do
    [[ -s $display ]] && break
    sleep .1
  done
  read -r id < "$display"
  export DISPLAY=":$id"
  openbox >/dev/null 2>&1 &
  export PYWEBVIEW_GUI=gtk GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1
  "$@"
' -- "$@"
