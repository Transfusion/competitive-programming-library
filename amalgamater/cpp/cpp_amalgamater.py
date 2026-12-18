import os
from pathlib import Path

from ..base import Amalgamater


def _resolve_path(path, *paths) -> str:
    return Path(os.path.join(path, *paths)).resolve()


class CPPAmalgamater(Amalgamater):
    def __init__(self, include_paths: list[str] | None = None):
        self._include_paths = [str(Path(p).resolve()) for p in (include_paths or [])]

    def _is_not_stl(self, include_path: str):
        return not include_path.startswith('<') and not include_path.endswith('>')

    def _is_include(self, line: str):
        return line.startswith("#include")

    def get_include_path(self, line: str) -> str | None:
        if not self._is_include(line) or not self._is_not_stl(line):
            return None
        return line.replace("#include", "")[2:-1]

    def _resolve_include(self, base_dir: str, include_path: str) -> str:
        local = _resolve_path(base_dir, include_path)
        if os.path.isfile(local):
            return local
        for search_dir in self._include_paths:
            candidate = _resolve_path(search_dir, include_path)
            if os.path.isfile(candidate):
                return candidate
        raise FileNotFoundError(f"cannot resolve include: {include_path} from {base_dir}")

    def _amalgamate(self, abs_path: str):
        base_dir = os.path.dirname(abs_path)
        contents = open(os.path.join(abs_path), encoding="utf-8").read()
        split_lines = contents.splitlines()

        res = []

        for line in split_lines:
            include_path = self.get_include_path(line)
            if include_path is not None:
                res.extend(self._amalgamate(self._resolve_include(base_dir, include_path)))
            else:
                res.append(line)
        return res

    def amalgamate(self, abs_path: str | Path) -> str:
        return "\n".join(self._amalgamate(str(abs_path)))
