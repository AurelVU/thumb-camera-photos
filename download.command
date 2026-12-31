#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
python="$PWD/.venv/bin/python"
reader="$PWD/thumb-cam"
revision=44dfc97d390cd8bd80b01e1aba2eeb90edf5805d
if [[ ! -x "$python" || ! -f "$reader/src/backup.py" ]]; then
    echo "Install the dependencies and thumb-cam as described in README.md." >&2
    exit 1
fi
if [[ "$(git -C "$reader" rev-parse HEAD)" != "$revision" ]] ||
   [[ -n "$(git -C "$reader" status --porcelain --ignored -- src)" ]]; then
    echo "Expected a clean thumb-cam src directory at $revision." >&2
    exit 1
fi
"$python" -B -c 'import PIL.Image, usb.core'
echo "G6 E08-5295G 260713 V1.1 only. Close files on the card. Allow BLDR when prompted."
echo "The reader will unmount the card and restart the camera."
before=$(mktemp)
trap 'rm -f "$before"' EXIT
find "$reader/firmware" -type d -print > "$before" 2>/dev/null || true
sudo "$python" -E -s -B "$reader/src/backup.py"
copies=()
for dir in "$reader"/firmware/*; do
    if [[ -f "$dir/copy1.bin" && -f "$dir/copy2.bin" ]] && ! grep -Fxq "$dir" "$before"; then
        copies+=("$dir")
    fi
done
if [[ ${#copies[@]} != 1 ]]; then
    echo "Could not identify a unique new backup. Run photos.py manually." >&2
    exit 1
fi
out=$("$python" -B photos.py "${copies[0]}")
echo "$out"
open "$out"
