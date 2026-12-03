#!/usr/bin/env bash
set -euo pipefail
# FREECAD_USR is the usr directory of an unpacked FreeCAD 1.1 Linux bundle.
: "${FREECAD_USR:?Set FREECAD_USR to the FreeCAD bundle usr directory}"
: "${1:?Pass a writable scratch directory for mesh and FreeCAD cache files}"
scratch=$(realpath -m "$1")
mkdir -p "$scratch"
here=$(cd "$(dirname "$0")" && pwd)
export XDG_CACHE_HOME="$scratch/cache" XDG_CONFIG_HOME="$scratch/config" XDG_DATA_HOME="$scratch/data"
export LD_LIBRARY_PATH="$FREECAD_USR/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$FREECAD_USR/lib:$FREECAD_USR/Mod"
"$FREECAD_USR/bin/python" "$here/build.py" "$scratch/meshes"
