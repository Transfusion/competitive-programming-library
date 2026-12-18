from pathlib import Path

from .base import LIBRARY_ROOT, Amalgamater
from .cpp import CPPAmalgamater
from .java import JavaAmalgamater
from .python import PythonAmalgamater


def create_amalgamater(path: str | Path) -> Amalgamater:
    extension = Path(path).suffix
    match extension:
        case ".cpp":
            return CPPAmalgamater()
        case ".py":
            return PythonAmalgamater()
        case ".java":
            return JavaAmalgamater()
        case _:
            raise ValueError(
                f"unsupported file extension {extension!r}: expected .cpp, .py or .java"
            )


__all__ = [
    "LIBRARY_ROOT",
    "Amalgamater",
    "CPPAmalgamater",
    "PythonAmalgamater",
    "JavaAmalgamater",
    "create_amalgamater",
]
