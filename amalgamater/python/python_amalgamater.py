import ast
import importlib.util
from pathlib import Path

from ..base import LIBRARY_ROOT, Amalgamater


class PythonAmalgamater(Amalgamater):
    """Inlines library modules imported with `from <package>.<module> import <names>`.

    Modules resolve against the library root (the repository root, which is also
    on the interpreter's sys.path via a .pth file); relative imports inside the
    library are resolved the way the interpreter does. Each module is inlined once,
    after the modules it imports, in place of its first import; resolved imports are
    deleted and `as` aliases become assignments. Other imports (stdlib, third party)
    are kept.
    """

    def __init__(self):
        self._root = LIBRARY_ROOT
        self._visited = set()
        self._future = []

    def amalgamate(self, abs_path: str | Path) -> str:
        path = Path(abs_path).resolve()
        self._visited = {path}
        self._future = []
        body = self._amalgamate(path, package=None)
        return "\n".join(self._future + body)

    def _amalgamate(self, path: Path, package: str | None) -> list[str]:
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines()
        replacements = {}
        for node in ast.parse(source, filename=str(path)).body:
            new_lines = self._rewrite(node, source, package)
            if new_lines is not None:
                replacements[node.lineno - 1] = (node.end_lineno, new_lines)

        res = []
        i = 0
        while i < len(lines):
            if i in replacements:
                i, new_lines = replacements[i]
                res.extend(new_lines)
            else:
                res.append(lines[i])
                i += 1
        return res

    def _rewrite(self, node: ast.stmt, source: str, package: str | None) -> list[str] | None:
        """Return the lines replacing a top-level statement, or None to keep it."""
        if isinstance(node, ast.ImportFrom):
            return self._hoist_future(node, source) if node.module == "__future__" else self._inline_import(node, package)
        if self._is_sys_path_statement(node) or (package is not None and self._is_main_guard(node)):
            return []
        return None

    def _inline_import(self, node: ast.ImportFrom, package: str | None) -> list[str] | None:
        spec = "." * node.level + (node.module or "")
        found = self._module_file(importlib.util.resolve_name(spec, package))
        if found is None:
            if node.level:
                raise ImportError(f"cannot resolve relative import {spec!r} in package {package!r} (use `from .module import name`)")
            return None
        path, module_package = found
        res = []
        if path not in self._visited:
            self._visited.add(path)
            res = self._amalgamate(path, module_package)
        res.extend(f"{a.asname} = {a.name}" for a in node.names if a.asname and a.asname != a.name)
        return res

    def _module_file(self, name: str) -> tuple[Path, str] | None:
        """The file under the library root defining module `name`, and that module's package."""
        base = self._root.joinpath(*name.split("."))
        if base.with_name(base.name + ".py").is_file():
            return base.with_name(base.name + ".py").resolve(), name.rpartition(".")[0]
        if (base / "__init__.py").is_file():
            return (base / "__init__.py").resolve(), name
        return None

    # Extras: cases the library does not rely on today, handled so they cannot break the output.

    def _hoist_future(self, node: ast.ImportFrom, source: str) -> list[str]:
        """`from __future__` imports must open the file, so collect them for the top."""
        segment = ast.get_source_segment(source, node)
        if segment not in self._future:
            self._future.append(segment)
        return []

    @staticmethod
    def _is_sys_path_statement(node: ast.stmt) -> bool:
        """sys.path edits (e.g. a __file__-relative append of the library root) are obsolete once inlined."""
        return (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Call)
            and ast.unparse(node.value.func).startswith("sys.path.")
        )

    @staticmethod
    def _is_main_guard(node: ast.stmt) -> bool:
        """`if __name__ == "__main__":` in a library module would run its self-test."""
        if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
            return False
        operands = [node.test.left, *node.test.comparators]
        return (
            len(operands) == 2
            and isinstance(node.test.ops[0], ast.Eq)
            and any(isinstance(o, ast.Name) and o.id == "__name__" for o in operands)
            and any(isinstance(o, ast.Constant) and o.value == "__main__" for o in operands)
        )
