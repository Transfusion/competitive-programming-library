# Vendored JavaParser

- Artifact: `com.github.javaparser:javaparser-core:3.28.2`
- Source: <https://repo1.maven.org/maven2/com/github/javaparser/javaparser-core/3.28.2/javaparser-core-3.28.2.jar>
- SHA-256: `b5499a3b1c40b16c0671fabe478c9aafeab38160c6fde74a6c13f42d86716ecd`
- License chosen for this distribution: Apache License 2.0; see `LICENSE` and `LICENSE.APACHE`.

The JAR is vendored so Java amalgamation works offline without Maven. The
helper in `tools/javaparser/JavaAst.java` is compiled with `javac --release 21
-proc:none`; `amalgamater.py` verifies the checksum before using it.
