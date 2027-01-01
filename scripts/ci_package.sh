#!/usr/bin/env bash
# Only for disposable hosted runners. Never install into a developer account.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${HOSTED:-} == github-hosted ]]
pkg="$PWD/packages/$FILE"
[[ -s $pkg ]]
case "$KIND" in
  portable)
    python -m zipfile -e "$pkg" staged
    exe=staged/renpy-translator/renpy-translator.exe ;;
  setup)
    python - "$pkg" <<'PY'
import subprocess, sys
from pathlib import Path
subprocess.run([sys.argv[1], '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART',
                '/DIR=' + str(Path('staged').resolve())], check=True)
PY
    exe=staged/renpy-translator.exe ;;
  dmg)
    mount=$(mktemp -d)
    hdiutil attach -readonly -nobrowse -mountpoint "$mount" "$pkg"
    ditto "$mount/RenPyTranslator.app" staged.app
    hdiutil detach "$mount"
    exe=staged.app/Contents/MacOS/renpy-translator ;;
  deb)
    sudo apt-get install -y "$pkg"
    exe=/usr/bin/renpy-translator ;;
  rpm)
    dnf install -y "$pkg"
    exe=/usr/bin/renpy-translator ;;
  AppImage)
    chmod +x "$pkg"
    exe="$pkg" ;;
  gz)
    tar -xzf "$pkg"
    exe=renpy-translator/renpy-translator ;;
  *) exit 2 ;;
esac
[[ -f $exe ]]
echo "APP=$exe" >> "$GITHUB_ENV"
