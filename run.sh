#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -d .libs/usr/lib/x86_64-linux-gnu ]; then
    export LD_LIBRARY_PATH="$PWD/.libs/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
fi
exec uv run --frozen --python 3.11 render.py "$@"
