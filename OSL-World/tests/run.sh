#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
blender=${BLENDER:-blender}
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export BLENDER_USER_RESOURCES="$tmp/profile"
export XDG_CACHE_HOME="$tmp/cache"
archive="$PWD/dist/osl_world-1.6.0.zip"
"$blender" -b --factory-startup --command extension validate "$archive"
"$blender" -b --factory-startup --command extension install-file --repo user_default --enable "$archive"
"$blender" -b --python-exit-code 1 --python tests/live_preview.py
"$blender" -b --python-exit-code 1 --python tests/gradient_options.py
"$blender" -b --python-exit-code 1 --python tests/smoke.py -- "$tmp/portable.blend"
"$blender" -b --factory-startup "$tmp/portable.blend" --python-exit-code 1 --python tests/standalone.py
"$blender" -b --factory-startup "$tmp/rooms.blend" --python-exit-code 1 --python tests/standalone.py
