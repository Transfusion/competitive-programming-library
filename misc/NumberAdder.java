package misc;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.Objects;

/** Dummy library class for testing the Java amalgamation: adds two {@link Number}s. */
public class NumberAdder {
    /**
     * Adds two numbers of the same concrete type and returns that type.
     * Supports the standard primitive wrappers, {@link BigInteger}, and {@link BigDecimal}.
     */
    @SuppressWarnings("unchecked")
    public static <T extends Number> T add(T a, T b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (!a.getClass().equals(b.getClass())) {
            throw new IllegalArgumentException("operands must have the same concrete Number type");
        }
        Number result = switch (a) {
            case Integer value -> value + b.intValue();
            case Long value -> value + b.longValue();
            case Double value -> value + b.doubleValue();
            case Float value -> value + b.floatValue();
            case Short value -> (short) (value + b.shortValue());
            case Byte value -> (byte) (value + b.byteValue());
            case BigInteger value -> value.add((BigInteger) b);
            case BigDecimal value -> value.add((BigDecimal) b);
            default -> throw new IllegalArgumentException(
                    "unsupported Number type: " + a.getClass().getName());
        };
        return (T) result;
    }
}
