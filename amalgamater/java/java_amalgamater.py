from pathlib import Path

from ..base import LIBRARY_ROOT, Amalgamater
from .ast_parser import JavaAstParser


class JavaAmalgamater(Amalgamater):
    """Inlines explicitly imported library classes into one default-package file.

    JavaParser identifies packages, imports, top-level types and source ranges;
    this class only resolves library files and edits the original source. The
    vendored helper targets Java 21 and requires no network access or Maven.
    """

    def __init__(self, root: str | Path | None = None):
        self._root = Path(root).resolve() if root is not None else LIBRARY_ROOT
        self._reset()

    def amalgamate(self, abs_path: str | Path) -> str:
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
