import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


class JavaAstParser:
    """Compiles and runs the vendored JavaParser helper once per generator run."""

    def __init__(self):
        library_root = Path(__file__).resolve().parent
        jar = library_root / "third_party" / "javaparser" / "javaparser-core-3.28.2.jar"
        helper = library_root / "tools" / "javaparser" / "JavaAst.java"
        digest = hashlib.sha256(jar.read_bytes()).hexdigest()
        expected = "b5499a3b1c40b16c0671fabe478c9aafeab38160c6fde74a6c13f42d86716ecd"
        if digest != expected:
            raise RuntimeError(f"JavaParser JAR checksum mismatch: {jar}")
        javac = os.environ.get("CPJAVA_JAVAC", "javac")
        java = os.environ.get("CPJAVA_JAVA", "java")
        if shutil.which(javac) is None or shutil.which(java) is None:
            raise RuntimeError("Java amalgamation requires a JDK 21+; set CPJAVA_JAVAC and CPJAVA_JAVA")
        self._temp = tempfile.TemporaryDirectory(prefix="cpjava-parser-")
        classes = Path(self._temp.name) / "classes"
        classes.mkdir()
        compiled = subprocess.run(
            [javac, "--release", "21", "-proc:none", "-encoding", "UTF-8", "-cp", str(jar),
             "-d", str(classes), str(helper)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
        )
        if compiled.returncode:
            self._temp.cleanup()
            raise RuntimeError(f"could not compile the Java 21 parser helper:\n{compiled.stderr}")
        self._command = [java, "-cp", os.pathsep.join((str(classes), str(jar))), "JavaAst"]

    def close(self):
        self._temp.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def parse(self, path: Path) -> dict:
        parsed = subprocess.run(
            [*self._command, str(path)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
        )
        if parsed.returncode:
            raise ValueError(f"cannot parse {path} as Java 21:\n{parsed.stderr}")
        return json.loads(parsed.stdout)
