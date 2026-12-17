from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent.parent
MIN_PYTHON = (3, 10)


class RunnerError(Exception):
    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def exit_code(returncode: int) -> int:
    # Match a POSIX shell: a process killed by signal N exits with 128 + N.
    return returncode if returncode >= 0 else 128 - returncode


class _ArgumentParser(argparse.ArgumentParser):
    def print_help(self, file=None):
        # Match the old wrappers: usage goes to stderr, including for -h.
        super().print_help(file=sys.stderr if file is None else file)


def parse_cli(
    argv: list[str], prog: str, usage: str
) -> tuple[bool, Path, list[str]]:
    parser = _ArgumentParser(
        prog=f"{prog}.py",
        usage=usage,
        add_help=False,
        allow_abbrev=False,
    )
    parser.add_argument("-E", "--emit", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    # REMAINDER stops option parsing at the first positional argument, so
    # compiler/program arguments after the source are passed through verbatim.
    parser.add_argument("rest", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    parsed = parser.parse_args(argv)

    remaining = parsed.rest
    if remaining and remaining[0] == "--":
        remaining = remaining[1:]
    if not remaining:
        parser.print_usage(sys.stderr)
        raise SystemExit(2)

    src = Path(remaining[0])
    if not src.is_file():
        raise RunnerError(f"{prog}: no such file: {src}")
    return parsed.emit, src.resolve(), remaining[1:]


def _works(command: list[str]) -> bool:
    check = (
        "import sys; "
        f"sys.exit(0 if sys.version_info >= {MIN_PYTHON!r} else 1)"
    )
    try:
        result = subprocess.run(
            [*command, "-c", check],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def select_python(prog: str, env_var: str) -> list[str]:
    override = os.environ.get(env_var)
    if override:
        candidate = [override]
        if not _works(candidate):
            raise RunnerError(
                f"{prog}: {env_var}={override} is not a working "
                f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ interpreter"
            )
        return candidate

    candidates: list[list[str]] = []
    venv = os.environ.get("VIRTUAL_ENV")
    if venv:
        venv_dir = Path(venv)
        candidates.append([str(venv_dir / "Scripts" / "python.exe")])
        candidates.append([str(venv_dir / "bin" / "python")])
    if sys.executable:
        candidates.append([sys.executable])

    for candidate in candidates:
        if _works(candidate):
            return candidate

    raise RunnerError(
        f"{prog}: no working Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ "
        f"interpreter found; set {env_var} to choose one explicitly"
    )


def _generator_env() -> dict[str, str]:
    env = os.environ.copy()
    # generate_new.py emits UTF-8; keep its messages UTF-8 on Windows too.
    env["PYTHONUTF8"] = "1"
    return env


def generate(
    prog: str, python: list[str], src: Path, generated: Path
) -> None:
    command = [*python, str(LIB_DIR / "generate_new.py"), "--main", str(src)]
    try:
        with generated.open("wb") as output:
            result = subprocess.run(
                command,
                stdout=output,
                env=_generator_env(),
            )
    except OSError as error:
        raise RunnerError(f"{prog}: could not run Python: {error}")

    if result.returncode != 0:
        raise RunnerError(
            f"{prog}: code generation failed ({' '.join(python)})"
        )
    if generated.stat().st_size == 0:
        raise RunnerError(
            f"{prog}: code generation produced no output ({' '.join(python)})"
        )


def emit(generated: Path) -> None:
    data = generated.read_bytes()
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(data)
        buffer.flush()
    else:
        sys.stdout.write(data.decode("utf-8"))


def run(prog: str, command: list[str]) -> int:
    try:
        result = subprocess.run(command)
    except FileNotFoundError:
        raise RunnerError(f"{prog}: {command[0]} not found")
    except OSError as error:
        raise RunnerError(f"{prog}: could not run {command[0]}: {error}")
    return result.returncode
