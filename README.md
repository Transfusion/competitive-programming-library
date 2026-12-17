# Competitive Programming Library Generator

Online judges accept a single source file. The tools here take a solution file
that uses code from this library and produce one self-contained file by pasting
the library code it uses in place of its `#include`s / imports.

- [Common](#common) - layout, `generate_new.py`, runner scripts, rules shared by all languages
- [C++](#c) - `cpcpp.py` and the rules for `#include`s
- [Python](#python) - `cppy.py` and the rules for imports
- [Java](#java) - `cpjava.py` and the rules for imports

---

## Common

### Layout

| Path | Purpose |
|---|---|
| `<algorithm>/` (`union_find/`, `quicksort/`, `segtree/`, ...) | Library code, one folder per algorithm, `.cpp`, `.py` and/or `.java` |
| `generate_new.py` | Amalgamates one solution file and prints the result to stdout |
| `amalgamater.py` | `CPPAmalgamater`, `PythonAmalgamater` and `JavaAmalgamater`, used by `generate_new.py` |
| `java_ast_parser.py` | Compiles and invokes the JavaParser helper for Java amalgamation |
| `scripts/` | Runner scripts that amalgamate and run in one step |
| `tools/javaparser/`, `third_party/javaparser/` | Java 21 AST helper and its vendored JavaParser dependency |
| `ac-library/`, `generate_atcoder.py`, `atcoder/` | AtCoder Library submodule and its generated self-contained headers (see [C++](#atcoder-library)) |

### `generate_new.py`

```sh
python generate_new.py --main <solution file>
```

The language is chosen from the file extension (`.cpp`, `.py` or `.java`). The
amalgamated source goes to stdout; nothing is compiled or run.

### Putting `scripts/` on PATH

**From bash (MinGW / Git Bash)** - source `add_scripts_to_path.sh`:

```sh
# current shell only
source ./add_scripts_to_path.sh

# current shell + append the export to ~/.bashrc (~/.zshrc under zsh)
source ./add_scripts_to_path.sh --permanent
```

**From PowerShell** - `add_scripts_to_path.ps1` does the same for Windows.
Because MSYS2 inherits and translates the Windows `PATH`, an entry added here
also shows up in later MinGW shells as `/c/Users/...`:

```powershell
# current session only (note the leading dot - it must be dot-sourced)
. .\add_scripts_to_path.ps1

# current session + permanently for the current user
. .\add_scripts_to_path.ps1 -Permanent

# permanently only, leaving the current session untouched
.\add_scripts_to_path.ps1 -Permanent
```

### Runner scripts

`scripts/cpcpp.py` (C++), `scripts/cppy.py` (Python) and `scripts/cpjava.py`
(Java) share the same shape:

```sh
cpcpp.py  [-E|--emit] <solution.cpp> [extra g++ args...]
cppy.py   [-E|--emit] <solution.py>  [program args...]
cpjava.py [-E|--emit] <solution.java> [program args...]
```

- `-E` / `--emit` prints the amalgamated source instead of running it - this is
  what you submit.
- The solution path may be relative or absolute; it is made absolute before
  being handed to `generate_new.py`, so the result does not depend on your
  current directory.
- The interpreter running `generate_new.py` (and, for `cppy.py`, the
  amalgamated program) is chosen in this order: `CPCPP_PYTHON` / `CPPY_PYTHON` /
  `CPJAVA_PYTHON` if set, otherwise the active virtualenv's
  `Scripts/python.exe` or `bin/python`, otherwise the interpreter running the
  script. It must be Python 3.10 or newer.
- Temporary files are created with Python's `tempfile` module and removed on
  exit. The runners have a `python3` shebang, so run them from Git Bash on
  Windows or a POSIX shell / WSL on Linux, not `cmd`.

### Rules for the file to be amalgamated (all languages)

1. **Only reference library code through the language's include / import
   mechanism** described in the language section. Anything else is copied
   verbatim, so a library file referenced any other way is not pasted.
2. **Standard library includes / imports are left untouched** (`#include
   <vector>`, `from collections import deque`).
3. **Everything ends up in one file, so top-level names must not clash** across
   the solution and the library files it pulls in. In C++ a clash is a
   redefinition error; in Python the later definition silently wins.
4. **Pasted library files are copied as-is**, comments and all. Keep library
   files free of anything that should not be submitted (debug output, local
   file I/O).

---

## C++

`CPPAmalgamater` replaces every `#include "..."` line with the (recursively
amalgamated) contents of that file. Roughly, `cpcpp.py` does:

```sh
python3 scripts/cpcpp.py -E <file> | g++ -std=c++17 -x c++ -o <tmp> - && <tmp>
```

### Prerequisite: Git Bash and the UCRT64 toolchain (Windows)

Run the scripts from Git Bash. `g++` and `python3` must be on `PATH`; on this
setup they come from the MSYS2 UCRT64 environment (the plain MSYS shell has
neither, so use `C:\msys64\ucrt64.exe` or add its `bin` directory to `PATH` in
Git Bash).

Install the toolchain if needed:

```sh
pacman -S mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-python
```

Verify:

```sh
$ which g++ python3
/ucrt64/bin/g++
/ucrt64/bin/python3
```

### Running it

```sh
$ cd ~/competitive_programming/codeforces/itmo-pilot-course
$ cpcpp.py ./segment_tree_part_1_c_fix.cpp
$ cpcpp.py ./segment_tree_part_1_c_fix.cpp -O2 -DLOCAL   # extra args go to g++
$ cpcpp.py -E ./segment_tree_part_1_c_fix.cpp > submit.cpp
```

| Variable | Default | Meaning |
|---|---|---|
| `CXX` | `g++` | Compiler |
| `CPCPP_STD` | `-std=c++17` | Language standard flag |
| `CPCPP_PYTHON` | auto-detected | Override interpreter for `generate_new.py` |

### AtCoder Library

`ac-library/` is a git submodule whose headers include each other through the
`ac-library/` include path. `generate_atcoder.py` expands each public header
into a self-contained file in `atcoder/` (plus an `atcoder/all` header), so a
solution can include them by relative path like any other library file:

```sh
git submodule update --init
python generate_atcoder.py   # re-run after every submodule update
```

### Rules for the file to be amalgamated

1. **Write library includes exactly as `#include "relative/path"`**: at the very
   start of the line, one space, double quotes, nothing after the closing
   quote (no trailing comment or whitespace). Two spaces or a trailing comment
   fail with `cannot resolve include`; an indented `#include` is copied
   verbatim and not pasted.
2. **Paths are relative to the file containing the `#include`**, e.g. from
   `~/competitive_programming/codeforces/round_1/a.cpp`:

   ```cpp
   #include "../../../competitive_programming_library/union_find/dsu.cpp"
   #include "../../../competitive_programming_library/atcoder/segtree.hpp"
   ```

   There is no include search path, so a path that does not exist relative to
   the including file is an error.
3. **`#include <...>` is never pasted** - system headers stay as they are. The
   line must end with `>`: `#include <vector> // comment` is mistaken for a
   library include and fails.

### Rules for library files

1. **The same rules apply recursively**: `#include "..."` lines inside a pasted
   library file are pasted too, relative to that library file.
2. **There is no "include once"**: a file reached twice is pasted twice. Library
   bodies here are not wrapped in include guards, so make sure each library
   file is reached only once (directly or through other library files), or wrap
   its body in `#ifndef` / `#define` / `#endif`. `#pragma once` does not help -
   after amalgamation everything is one file. (The generated `atcoder/` headers
   keep ac-library's own guards, so including those twice is fine.)
3. **Follow the existing convention for standard headers**, wrapping each in a
   guard named after it:

   ```cpp
   #ifndef __STD_VECTOR__
   #define __STD_VECTOR__
   #include <vector>
   #endif
   ```

---

## Python

`PythonAmalgamater` replaces each `from <package>.<module> import <names>` that
refers to a file in this library with that file's contents (pasted once, after
the modules it imports itself), then deletes the import. The library root is
the directory containing `amalgamater.py`.

### Setup: put the library root on the interpreter's path

So that solutions also run unamalgamated with a plain interpreter, add a `.pth`
file containing the library root to the site-packages of the interpreter you
use, e.g. the virtualenv at `~/competitive_programming/.venv`:

```sh
echo "C:/Users/admin/competitive_programming_library" > ~/competitive_programming/.venv/Lib/site-packages/cplib.pth
```

or, for whichever interpreter `python` currently is:

```sh
echo "C:/Users/admin/competitive_programming_library" > "$(python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')/cplib.pth"
```

A `.pth` file works for every way of starting that interpreter (terminal, IDE
run button, debugger). It is per interpreter - each Python install or venv
needs its own. Verify:

```sh
$ python -c "import union_find.dsu as m; print(m.__file__)"
C:\Users\admin\competitive_programming_library\union_find\dsu.py
```

### Running it

```sh
$ source ~/competitive_programming/.venv/Scripts/activate
$ cd ~/competitive_programming/misc
$ cppy.py test_cplib.py < input.txt
$ cppy.py test_cplib.py foo bar        # extra args go to the program (sys.argv)
$ cppy.py -E test_cplib.py > submit.py
```

- With a virtualenv active, `cppy.py` prefers `$VIRTUAL_ENV/Scripts/python.exe`
  (or `bin/python`) - a Windows venv only ships `python.exe`, so otherwise a
  system `python3` would win. `CPPY_PYTHON` overrides it.
- The amalgamated program is run with the same interpreter, from a temporary
  file, so it reads your stdin normally.
- The output is self-contained: it does not need the `.pth` file or this
  repository to run.

### Rules for the file to be amalgamated

1. **Import library code as `from <folder>.<module> import <names>`**, starting
   from the library root:

   ```python
   from union_find.dsu import DIS
   from quicksort.qs import q_sort as qs   # aliases become `qs = q_sort`
   ```

2. **No other import forms for library code.** `import union_find.dsu`,
   `from union_find import dsu` and `from union_find.dsu import *` are left in
   place and fail on a judge.
3. **Imports must be at the top level of the file** - not inside functions,
   `if` or `try` blocks, which are left untouched.
4. **No `sys.path` changes are needed.** If present (e.g. a
   `__file__`-relative append of the library root for an interpreter without
   the `.pth`), every top-level `sys.path.*(...)` call is deleted.
5. **No relative imports** in the solution itself - it is run as a script, not
   as part of a package, so they are an error.

### Rules for library modules

1. **Import siblings with relative imports** (`from .dsu import
   DSU_Iterative_By_Size`) or the same absolute form as solutions
   (`from union_find.dsu import ...`). Both are resolved the way the
   interpreter resolves them.
2. **Relative imports must name a module**: `from .module import name`, not
   `from . import module`. An unresolvable relative import, or one going above
   the top-level package (`from ...x import y` in `union_find/dsu.py`), is an
   error.
3. **No `sys.path` changes** in library modules.
4. **Folder names must be importable and must not shadow standard modules**:
   valid identifiers (no hyphens) and not `random`, `queue`, `heapq`, etc.
   `__init__.py` files are optional.
5. **Module-level code should only define things.** Each module is pasted
   once, in place of its first import, after the modules it imports. Import
   cycles work as long as they work under the plain interpreter.
6. **Self-tests go under `if __name__ == "__main__":`** - such blocks are
   dropped from pasted library modules (but kept in the solution).
7. **`from __future__` imports are allowed**; they are moved to the top of the
   output.
8. **Files are read as UTF-8.**

---

## Java

`JavaAmalgamater` turns a solution that imports library classes into one
default-package source file: every `import <package>.<Class>;` that resolves to
a file under the library root is replaced by that file (recursively, each file
pasted once), the remaining imports (JDK, third-party) are hoisted above all
types, package declarations are dropped, and each library's top-level `public`
class becomes package-private so it can coexist with your solution's public
entry class.

Java source is parsed as **Java 21** by the vendored JavaParser AST parser, not
by regular expressions. Package/import declarations and type modifiers may span
lines, and comments, literals and text blocks need no special treatment. The
parser helper is compiled automatically on each generator invocation. A JDK 21+
is required even for `-E`; Maven and network access are not required.

```java
// competitive_programming_library/misc/NumberAdder.java
package misc;

public class NumberAdder {
    public static <T extends Number> T add(T a, T b) {
        // Returns the same concrete standard Number type as its operands.
        // See misc/NumberAdder.java for the supported-type implementation.
        throw new UnsupportedOperationException("example abbreviated");
    }
}
```

```java
// competitive_programming/.../Main.java
import java.util.Scanner;
import misc.NumberAdder;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        System.out.println(NumberAdder.add(sc.nextDouble(), sc.nextDouble()));
    }
}
```

### IDE resolution of imports

Each algorithm folder is a Java package, so any IDE can resolve the imports
once the library root is a source root next to your solutions:

- **IntelliJ**: Project Structure → Modules → *Add Content Root* →
  `competitive_programming_library`, then mark it *Sources*.
- **VS Code**: install the Extension Pack for Java and junction the library
  folders containing `.java` files into your solutions workspace
  (`New-Item -ItemType Junction -Path <ws>\segtree -Target <lib>\segtree`),
  so they are packages under the workspace's default source root. (The
  extension is not currently installed in this setup.) Add the junctions to
  `.git/info/exclude` so git does not see the library twice.

### Running it

```sh
$ cd ~/competitive_programming/codeforces/round_1
$ cpjava.py ./Main.java
$ cpjava.py ./Main.java arg1 arg2     # extra args go to the program
$ cpjava.py -E ./Main.java > submit/Main.java   # keep the original file name!
```

| Variable | Default | Meaning |
|---|---|---|
| `CPJAVA_PYTHON` | auto-detected | Override interpreter for `generate_new.py` |
| `CPJAVA_JAVAC` | `javac` | Compiler |
| `CPJAVA_JAVA` | `java` | Runtime |
| `CPJAVA_RELEASE` | `21` | `--release` level used to compile the solution |

- The amalgamated source is compiled as `<basename>.java`, because Java
  requires the file name to match the public top-level class. Solutions for
  judges that require `Main` should be `Main.java` containing
  `public class Main`, and `-E` output must be saved under the original file
  name.
- The output is in the default package: the solution's `package` declaration is
  dropped, so imports of the solution's own package (`import mypkg.Helper;`
  where `mypkg` is declared by the solution) are dropped too - same-package
  access needs no import.

### Rules for the file to be amalgamated

1. **Import library classes as `import <folder>.<Class>;`** starting from the
   library root (`import misc.NumberAdder;`). Each library file is pasted once,
  after the files it imports.
2. **The entry class must match the file name** - `Main.java` must declare
   `class Main` - and at most one top-level type may be `public`, namely that
   entry class. Everything else keeps its visibility.
3. **No wildcard or static imports of library code**: `import misc.*;` and
   `import static misc.NumberAdder.add;` are errors; import the class and use
   its simple name. JDK wildcard/static imports are kept.
4. **Unresolved imports under a library package are errors**, e.g.
   `import misc.Missing;` - they would fail on the judge. Imports whose first
   segment is not a library folder (JDK, third-party) are kept as-is, so
   library folder names must not shadow package roots you import.
5. **Static imports of the solution's own package are errors** - the output is
   in the default package, which Java cannot import from. Qualify the reference
   instead (`Util.CONST`, not `import static mypkg.Util.CONST;`).
6. **References to library types by fully qualified name are unsupported** -
   the pasted code lives in the default package. Import the class.
7. **Source must be valid Java 21**. Newer language syntax is rejected by the
   parser; set `CPJAVA_RELEASE` only to choose an older compilation target, not
   to change the parser's Java 21 baseline.

### Rules for library files

1. **`package` must match the path** from the library root:
   `misc/NumberAdder.java` declares `package misc;`.
2. **Exactly one public top-level type, named after the file**: `public class
   NumberAdder` in `NumberAdder.java`. It is pasted as package-private; public
   members keep their visibility. Additional non-public top-level types are
   allowed but must not clash with names from other pasted files or the
   solution.
3. **Import library dependencies explicitly, even same-package ones** - a
   same-package reference without an import works in the IDE but the dependency
   is not detected and would be missing from the pasted output. Diamond and
   cyclic imports are fine; each file is pasted once.
4. **Files are read as UTF-8.**

---

## Maintaining this library

The generator and runner scripts use a Poetry-managed virtualenv, separate from
the virtualenv used to run your solutions. From the repository root, install or
update the environment and activate it.

**Git Bash / WSL / Linux:**

```sh
poetry install
eval "$(poetry env activate)"
```

**PowerShell:**

```powershell
poetry install
Invoke-Expression (poetry env activate)
```

Poetry 2.0+ no longer ships `poetry shell` by default, so use
`poetry env activate` as shown above. After activation, `which python` (or
`Get-Command python` in PowerShell) should point at the Poetry virtualenv; leave
it with `deactivate`. To run a single command without changing the current
shell, use `poetry run <command>` instead.
