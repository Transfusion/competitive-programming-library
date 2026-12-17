#!/usr/bin/env python3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _runner import (
    RunnerError,
    emit,
    exit_code,
    generate,
    parse_cli,
    run,
    select_python,
)

USAGE = (
    "%(prog)s [-E|--emit] <source.py> [program args...]\n"
    "       -E, --emit   print the amalgamated source to stdout instead of running"
)


def main(argv: list[str]) -> int:
    prog = "cppy"
    try:
        emit_source, src, extra = parse_cli(argv, prog, USAGE)
        python = select_python(prog, "CPPY_PYTHON")

        with tempfile.TemporaryDirectory(
            prefix="cppy-", ignore_cleanup_errors=True
        ) as temp_dir:
            generated = Path(temp_dir) / "main.py"
            generate(prog, python, src, generated)
            if emit_source:
                emit(generated)
                return 0

            # Run from a file rather than piping into the interpreter so the
            # program keeps the caller's stdin.
            return exit_code(run(prog, [*python, str(generated), *extra]))
    except RunnerError as error:
        print(str(error), file=sys.stderr)
        return error.code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
