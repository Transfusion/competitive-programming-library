#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

usage() {
    echo "usage: cpjava.sh [-E|--emit] <source.java> [program args...]" >&2
    echo "       -E, --emit   print the amalgamated source to stdout instead of compiling" >&2
}

EMIT=0
while [ $# -gt 0 ]; do
    case "$1" in
        -E|--emit) EMIT=1; shift ;;
        -h|--help) usage; exit 0 ;;
        --) shift; break ;;
        *) break ;;
    esac
done

if [ $# -lt 1 ]; then
    usage
    exit 2
fi

SRC="$1"
shift
if [ ! -f "$SRC" ]; then
    echo "cpjava: no such file: $SRC" >&2
    exit 1
fi
if [[ "$SRC" != /* ]]; then
    SRC="$(cd "$(dirname "$SRC")" && pwd)/$(basename "$SRC")"
fi

# Pick the first interpreter that actually runs, preferring the active virtualenv
# (a Windows venv only ships python.exe, so a system python3 would otherwise win).
# A plain `python3` lookup is not enough: a broken shim (e.g. a uv trampoline
# pointing at a removed install) can shadow a working interpreter later in PATH.
PY=()
if [ -n "${CPJAVA_PYTHON:-}" ]; then
    PY=("$CPJAVA_PYTHON")
else
    while IFS= read -r candidate; do
        if "$candidate" -c '' >/dev/null 2>&1; then
            PY=("$candidate")
            break
        fi
    done < <(
        if [ -n "${VIRTUAL_ENV:-}" ]; then
            printf '%s\n' "$VIRTUAL_ENV/Scripts/python.exe" "$VIRTUAL_ENV/bin/python"
        fi
        type -aPf python3 python 2>/dev/null || true
    )
    if [ ${#PY[@]} -eq 0 ] && py -3 -c '' >/dev/null 2>&1; then
        PY=(py -3)
    fi
fi
if [ ${#PY[@]} -eq 0 ]; then
    echo "cpjava: no working Python interpreter found (tried every python3/python on PATH, and py -3)" >&2
    echo "        set CPJAVA_PYTHON=/path/to/python to choose one explicitly" >&2
    exit 1
fi

GEN="$(mktemp -t cpjava.XXXXXXXXXX)"
WORK="$(mktemp -d -t cpjava.XXXXXXXXXX)"
trap 'rm -f "$GEN"; rm -rf "$WORK"' EXIT

if ! "${PY[@]}" "$LIB_DIR/generate_new.py" --main "$SRC" > "$GEN"; then
    echo "cpjava: code generation failed (${PY[*]})" >&2
    exit 1
fi
if [ ! -s "$GEN" ]; then
    echo "cpjava: code generation produced no output (${PY[*]})" >&2
    exit 1
fi

if [ "$EMIT" -eq 1 ]; then
    cat "$GEN"
    exit 0
fi

JAVAC="${CPJAVA_JAVAC:-javac}"
JAVA_BIN="${CPJAVA_JAVA:-java}"
for tool in "$JAVAC" "$JAVA_BIN"; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "cpjava: $tool not found (set CPJAVA_JAVAC / CPJAVA_JAVA to choose it explicitly)" >&2
        exit 1
    fi
done

BASENAME="$(basename "$SRC")"      # e.g. Main.java
CLASS_NAME="${BASENAME%.java}"     # e.g. Main

# javac requires the file name to match the public top-level class, so the
# amalgamated source is compiled under the solution's original basename.
cp "$GEN" "$WORK/$BASENAME"
"$JAVAC" --release "${CPJAVA_RELEASE:-21}" -encoding UTF-8 -d "$WORK/classes" "$WORK/$BASENAME"
"$JAVA_BIN" -cp "$WORK/classes" "$CLASS_NAME" "$@"
