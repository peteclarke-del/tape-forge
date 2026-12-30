#!/bin/sh
# Run tapeforge directly from the source tree.
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHONPATH="$here/src${PYTHONPATH:+:$PYTHONPATH}" exec python3 -m tapeforge "$@"
