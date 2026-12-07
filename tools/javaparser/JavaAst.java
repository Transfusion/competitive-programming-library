import com.github.javaparser.JavaParser;
import com.github.javaparser.ParseResult;
import com.github.javaparser.ParserConfiguration;
import com.github.javaparser.Range;
import com.github.javaparser.ast.CompilationUnit;
import com.github.javaparser.ast.ImportDeclaration;
import com.github.javaparser.ast.Modifier;
import com.github.javaparser.ast.PackageDeclaration;
import com.github.javaparser.ast.body.TypeDeclaration;

import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Emits the source ranges needed by amalgamater.py as JSON. */
public final class JavaAst {
    private JavaAst() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println("usage: JavaAst <source.java>");
            System.exit(2);
        }
        String source = Files.readString(Path.of(args[0]), StandardCharsets.UTF_8);
        JavaParser parser = new JavaParser(
                new ParserConfiguration().setLanguageLevel(ParserConfiguration.LanguageLevel.JAVA_21));
        ParseResult<CompilationUnit> result = parser.parse(source);
        if (!result.isSuccessful() || result.getResult().isEmpty()) {
            result.getProblems().forEach(System.err::println);
            System.exit(1);
        }
        StringBuilder json = new StringBuilder();
        appendUnit(json, result.getResult().get());
        PrintWriter out = new PrintWriter(new OutputStreamWriter(System.out, StandardCharsets.UTF_8));
        out.println(json);
        out.flush();
    }

    private static void appendUnit(StringBuilder json, CompilationUnit unit) {
        json.append("{\"package\":");
        if (unit.getPackageDeclaration().isPresent()) {
            PackageDeclaration declaration = unit.getPackageDeclaration().get();
            json.append("{\"name\":");
            quote(json, declaration.getNameAsString());
            json.append(",\"range\":");
            range(json, declaration.getRange().orElseThrow());
            json.append('}');
        } else {
            json.append("null");
        }
        json.append(",\"imports\":[");
        for (int i = 0; i < unit.getImports().size(); i++) {
            if (i > 0) {
                json.append(',');
            }
            ImportDeclaration declaration = unit.getImports().get(i);
            json.append("{\"name\":");
            quote(json, declaration.getNameAsString());
            json.append(",\"static\":").append(declaration.isStatic());
            json.append(",\"wildcard\":").append(declaration.isAsterisk());
            json.append(",\"range\":");
            range(json, declaration.getRange().orElseThrow());
            json.append('}');
        }
        json.append("],\"types\":[");
        for (int i = 0; i < unit.getTypes().size(); i++) {
            if (i > 0) {
                json.append(',');
            }
            TypeDeclaration<?> declaration = unit.getTypes().get(i);
            json.append("{\"name\":");
            quote(json, declaration.getNameAsString());
            Modifier publicModifier = declaration.getModifiers().stream()
                    .filter(modifier -> modifier.getKeyword() == Modifier.Keyword.PUBLIC)
                    .findFirst()
                    .orElse(null);
            json.append(",\"publicRange\":");
            if (publicModifier == null) {
                json.append("null");
            } else {
                range(json, publicModifier.getRange().orElseThrow());
            }
            json.append('}');
        }
        json.append("]}");
    }

    private static void range(StringBuilder json, Range range) {
        // JavaParser ranges are one-based and inclusive at both ends.
        json.append("{\"begin\":[")
                .append(range.begin.line).append(',').append(range.begin.column)
                .append("],\"end\":[")
                .append(range.end.line).append(',').append(range.end.column)
                .append("]}");
    }

    private static void quote(StringBuilder json, String value) {
        json.append('"');
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '"' -> json.append("\\\"");
                case '\\' -> json.append("\\\\");
                case '\b' -> json.append("\\b");
                case '\f' -> json.append("\\f");
                case '\n' -> json.append("\\n");
                case '\r' -> json.append("\\r");
                case '\t' -> json.append("\\t");
                default -> {
                    if (c < 0x20) {
                        json.append(String.format("\\u%04x", (int) c));
                    } else {
                        json.append(c);
                    }
                }
            }
        }
        json.append('"');
    }
}
