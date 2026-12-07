
import ast
import importlib.util
import os
from pathlib import Path

from java_ast_parser import JavaAstParser


def resolve_path(path, *paths) -> str:
    return Path(os.path.join(path, *paths)).resolve()

class CPPAmalgamater(object):
    def __init__(self, include_paths: list[str] = None):
        self._include_paths = [str(Path(p).resolve()) for p in (include_paths or [])]

    def _is_not_stl(self, include_path: str):
        return not include_path.startswith('<') and not include_path.endswith('>')
        # return "competitive-programming-library" in include_path and not include_path.startswith('<') and not include_path.endswith('>')

    def _is_include(self, line: str):
        return line.startswith("#include")

    def get_include_path(self, line: str) -> str | None:
        if not self._is_include(line) or not self._is_not_stl(line):
            return None
        return line.replace("#include", "")[2:-1]

    def _resolve_include(self, base_dir: str, include_path: str) -> str:
        local = resolve_path(base_dir, include_path)
        if os.path.isfile(local):
            return local
        for search_dir in self._include_paths:
            candidate = resolve_path(search_dir, include_path)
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

    def amalgamate(self, abs_path: str):
        return "\n".join(self._amalgamate(abs_path))

class PythonAmalgamater(object):
    """Inlines library modules imported with `from <package>.<module> import <names>`.

    Modules resolve against the library root (this file's directory, which is also
    on the interpreter's sys.path via a .pth file); relative imports inside the
    library are resolved the way the interpreter does. Each module is inlined once,
    after the modules it imports, in place of its first import; resolved imports are
    deleted and `as` aliases become assignments. Other imports (stdlib, third party)
    are kept.
    """

    def __init__(self):
        self._root = Path(__file__).resolve().parent
        self._visited = set()
        self._future = []

    def amalgamate(self, abs_path: str) -> str:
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


class JavaAmalgamater(object):
    """Inlines explicitly imported library classes into one default-package file.

    JavaParser identifies packages, imports, top-level types and source ranges;
    this class only resolves library files and edits the original source. The
    vendored helper targets Java 21 and requires no network access or Maven.
    """

    def __init__(self, root: str | Path | None = None):
        self._root = Path(root).resolve() if root is not None else Path(__file__).resolve().parent
        self._reset()

    def amalgamate(self, abs_path: str) -> str:
        self._reset()
        with JavaAstParser() as parser:
            body = self._process(Path(abs_path).resolve(), is_solution=True, parser=parser)
        res = list(self._retained)
        for library_body in self._bodies:
            res.append("")
            res.extend(library_body)
        if self._bodies:
            res.append("")
        res.extend(body)
        return "\n".join(res)

    def _reset(self):
        self._visited = set()
        self._retained = []
        self._retained_keys = set()
        self._bodies = []
        self._names = {}

    def _library_file(self, dotted: str) -> Path | None:
        candidate = self._root.joinpath(*dotted.split("."))
        java_file = candidate.with_name(candidate.name + ".java")
        return java_file.resolve() if java_file.is_file() else None

    def _retain(self, statement: str):
        key = " ".join(statement.split())
        if key not in self._retained_keys:
            self._retained_keys.add(key)
            self._retained.append(statement)

    def _paste_library(self, path: Path, parser: JavaAstParser):
        if path in self._visited:
            return
        self._visited.add(path)
        self._bodies.append(self._process(path, is_solution=False, parser=parser))

    def _process(self, path: Path, is_solution: bool, parser: JavaAstParser) -> list[str]:
        # Preserve CRLF and Unicode exactly; AST ranges refer to the original file.
        source = path.read_bytes().decode("utf-8")
        tree = parser.parse(path)
        positions = self._Positions(source)

        package = tree["package"]
        package_name = package["name"] if package else None
        if not is_solution:
            rel = path.parent.relative_to(self._root)
            expected = ".".join(rel.parts) if rel.parts else None
            if package_name != expected:
                raise ValueError(
                    f"{path}: package declaration {package_name!r} does not match its path "
                    f"{expected!r} relative to the library root"
                )

        types = tree["types"]
        public_types = [t for t in types if t["publicRange"] is not None]
        stem = path.stem
        if is_solution:
            if len(public_types) > 1:
                raise ValueError(
                    f"{path}: more than one public top-level type: "
                    + ", ".join(t["name"] for t in public_types)
                )
            if public_types and public_types[0]["name"] != stem:
                raise ValueError(
                    f"{path}: public top-level type {public_types[0]['name']} does not match "
                    f"the file name {stem}.java"
                )
            if not any(t["name"] == stem for t in types):
                raise ValueError(f"{path}: no top-level type named {stem} (the entry class to run)")
        elif len(public_types) != 1 or public_types[0]["name"] != stem:
            raise ValueError(
                f"{path}: library files must declare exactly one public top-level type named after the file"
            )
        for declaration in types:
            name = declaration["name"]
            if name in self._names:
                raise ValueError(f"top-level type {name} is declared in both {self._names[name]} and {path}")
            self._names[name] = path

        edits = []
        if package:
            edits.append((*positions.span(package["range"]), ""))
        if not is_solution:
            edits.append((*positions.span(public_types[0]["publicRange"]), ""))

        for declaration in tree["imports"]:
            start, end = positions.span(declaration["range"])
            edits.append((start, end, ""))
            original = source[start:end]
            spec = declaration["name"]
            base = spec
            wildcard = declaration["wildcard"]
            is_static = declaration["static"]
            line = declaration["range"]["begin"][0]

            own_package = (
                package_name is not None
                and (base == package_name or base.startswith(package_name + "."))
            )
            if is_solution and own_package:
                if is_static:
                    raise ValueError(
                        f"{path}:{line}: cannot amalgamate static import {spec!r} of the solution's own "
                        f"package: Java cannot import from the output's default package; "
                        f"qualify the reference instead"
                    )
                continue

            target = self._library_file(base)
            in_library_namespace = (self._root / base.split(".")[0]).is_dir()
            if wildcard or is_static:
                if target is not None or in_library_namespace:
                    kind = "wildcard" if wildcard else "static"
                    raise ValueError(
                        f"{path}:{line}: cannot amalgamate {kind} import {spec!r} of library code; "
                        f"import library classes explicitly and use their simple names"
                    )
                self._retain(original.strip())
            elif target is not None:
                self._paste_library(target, parser)
            elif in_library_namespace:
                expected_file = self._root.joinpath(*base.split("."))
                expected_file = expected_file.with_name(expected_file.name + ".java")
                raise ValueError(f"{path}:{line}: cannot resolve import {spec!r} (expected {expected_file})")
            else:
                self._retain(original.strip())

        for start, end, replacement in sorted(edits, reverse=True):
            source = source[:start] + replacement + source[end:]
        return source.splitlines()

    class _Positions:
        """Converts JavaParser's one-based UTF-16 line/columns to Python offsets."""

        def __init__(self, source: str):
            self._source = source
            self._lines = source.splitlines(keepends=True)

        def _offset(self, position: list[int]) -> int:
            line, column = position
            text = self._lines[line - 1]
            start = sum(len(line_text) for line_text in self._lines[:line - 1])
            body = text.rstrip("\r\n")
            remaining = column - 1
            index = 0
            while remaining:
                if index >= len(body):
                    raise ValueError(f"invalid JavaParser source position {position}")
                units = 2 if ord(body[index]) > 0xFFFF else 1
                if units > remaining:
                    raise ValueError(f"JavaParser position splits a surrogate pair: {position}")
                remaining -= units
                index += 1
            return start + index

        def span(self, source_range: dict) -> tuple[int, int]:
            end_line, end_column = source_range["end"]
            return (
                self._offset(source_range["begin"]),
                self._offset([end_line, end_column + 1]),  # JavaParser's end is inclusive.
            )

