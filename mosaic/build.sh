#!/bin/sh
# Use the compiler from this checkout and embed the viewer in one executable.
set -eu
cd "$(dirname "$0")"
python3 - <<'PY'
import json
from pathlib import Path
lines = Path('ui.html').read_text(encoding='utf8').splitlines(keepends=True)
body = '\n'.join(json.dumps(line, ensure_ascii=False) for line in lines)
Path('ui.h').write_text('static const char mosaic_ui[] =\n' + body + ';\n', encoding='utf8')
PY
# The compiler cache cannot see changes to the transitive ui.h include.
CPATH="$PWD${CPATH:+:$CPATH}" VU_CACHE= VU_SPLIT=off "${VU:-../vu}" build mosaic.vu -o mosaic
