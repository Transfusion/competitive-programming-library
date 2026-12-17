#!/usr/bin/env python3
import os
import shutil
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
    "%(prog)s [-E|--emit] <source.java> [program args...]\n"
    "       -E, --emit   print the amalgamated source to stdout instead of compiling"
)


def main(argv: list[str]) -> int:
    prog = "cpjava"
    try:
        emit_source, src, extra = parse_cli(argv, prog, USAGE)
        python = select_python(prog, "CPJAVA_PYTHON")

        with tempfile.TemporaryDirectory(
            prefix="cpjava-", ignore_cleanup_errors=True
        ) as temp_dir:
            temp = Path(temp_dir)
            generated = temp / "generated.java"
            generate(prog, python, src, generated)
            if emit_source:
                emit(generated)
                return 0

            javac = os.environ.get("CPJAVA_JAVAC") or "javac"
            java = os.environ.get("CPJAVA_JAVA") or "java"
            for tool in (javac, java):
                if shutil.which(tool) is None:
                    raise RunnerError(
                        f"{prog}: {tool} not found (set CPJAVA_JAVAC / "
                        "CPJAVA_JAVA to choose it explicitly)"
                    )

            basename = src.name
            class_name = (
                basename[:-5] if basename.endswith(".java") else basename
            )
            work = temp / "work"
            classes = work / "classes"
            classes.mkdir(parents=True)
            source_copy = work / basename
            shutil.copyfile(generated, source_copy)

            returncode = run(
                prog,
                [
                    javac,
                    "--release",
                    os.environ.get("CPJAVA_RELEASE") or "21",
                    "-encoding",
                    "UTF-8",
                    "-d",
                    str(classes),
                    str(source_copy),
                ],
            )
            if returncode != 0:
                return exit_code(returncode)
            return exit_code(
                run(prog, [java, "-cp", str(classes), class_name, *extra])
            )
    except RunnerError as error:
        print(str(error), file=sys.stderr)
        return error.code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
