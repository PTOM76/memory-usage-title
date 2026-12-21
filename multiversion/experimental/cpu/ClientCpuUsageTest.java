package net.pitan76.memoryusagetitle;

import java.util.Locale;

public final class ClientCpuUsageTest {
    private static void eq(String expected, String actual) {
        if (!expected.equals(actual)) throw new AssertionError(expected + " != " + actual);
    }

    public static void main(String[] args) {
        Locale.setDefault(Locale.GERMANY);
        eq("CPU: 0.0%", ClientCpuUsage.formatLoad(0));
        eq("CPU: 25.5%", ClientCpuUsage.formatLoad(0.255));
        eq("CPU: 100.0%", ClientCpuUsage.formatLoad(1));
        for (double invalid : new double[]{-1, Double.NaN, Double.POSITIVE_INFINITY, 1.01}) {
            eq("CPU: N/A", ClientCpuUsage.formatLoad(invalid));
        }
        String sampled = ClientCpuUsage.getUsageString();
        if (!sampled.matches("CPU: (N/A|[0-9]+\\.[0-9]%)")) throw new AssertionError(sampled);
        eq(sampled, ClientCpuUsage.getUsageString());
        System.out.println("CPU formatting, fallback, live sampling and cache checks passed");
    }
}
