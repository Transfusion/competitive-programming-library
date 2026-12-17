#!/usr/bin/env python3
import os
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
    "%(prog)s [-E|--emit] <source.cpp> [extra g++ args...]\n"
    "       -E, --emit   print the amalgamated source to stdout instead of building"
)


def main(argv: list[str]) -> int:
    prog = "cpcpp"
    try:
        emit_source, src, extra = parse_cli(argv, prog, USAGE)
        python = select_python(prog, "CPCPP_PYTHON")

        with tempfile.TemporaryDirectory(
            prefix="cpcpp-", ignore_cleanup_errors=True
        ) as temp_dir:
            temp = Path(temp_dir)
            generated = temp / "generated.cpp"
            generate(prog, python, src, generated)
            if emit_source:
                emit(generated)
                return 0

            cxx = os.environ.get("CXX") or "g++"
            cxx_std = os.environ.get("CPCPP_STD") or "-std=c++17"
            executable = temp / ("program.exe" if os.name == "nt" else "program")
            returncode = run(
                prog,
                [
                    cxx,
                    cxx_std,
                    "-x",
                    "c++",
                    "-o",
                    str(executable),
                    str(generated),
                    *extra,
                ],
            )
            if returncode != 0:
                return exit_code(returncode)
            return exit_code(run(prog, [str(executable)]))
    except RunnerError as error:
        print(str(error), file=sys.stderr)
        return error.code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
