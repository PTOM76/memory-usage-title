package net.pitan76.memoryusagetitle;

import java.util.Locale;

public final class ClientCpuUsageTest {
    private static void eq(String expected, String actual) {
        if (!expected.equals(actual)) throw new AssertionError(expected + " != " + actual);
    }

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Unexpected sampling interval");
    }

    public static void main(String[] args) {
        Locale.setDefault(Locale.GERMANY);
        eq("CPU: 0.0%", ClientCpuUsage.formatLoad(0));
        eq("CPU: 25.5%", ClientCpuUsage.formatLoad(0.255));
        eq("CPU: 100.0%", ClientCpuUsage.formatLoad(1));
        for (double invalid : new double[]{-1, Double.NaN, Double.POSITIVE_INFINITY, 1.01}) {
            eq("CPU: N/A", ClientCpuUsage.formatLoad(invalid));
        }
        final long s = 1_000_000_000L;
        ClientCpuUsage.Sampler p = new ClientCpuUsage.Sampler();
        check(p.shouldSample(-s));
        eq("CPU: N/A", p.update(-s, 2*s, 4));
        check(!p.shouldSample(-1));
        eq("CPU: N/A", p.update(-1, 3*s, 4)); // ignored sub-second call
        check(p.shouldSample(0));
        eq("CPU: 25.0%", p.update(0, 3*s, 4)); // one busy logical processor
        eq("CPU: 25.0%", p.update(s-1, 6*s, 4)); // cached result
        eq("CPU: 50.0%", p.update(2*s, 7*s, 4)); // actual two-second interval
        eq("CPU: 0.0%", p.update(3*s, 7*s, 4));
        eq("CPU: 100.0%", p.update(4*s, 11*s+100, 4)); // clamp quantization
        eq("CPU: N/A", p.update(5*s, -1, 4)); // unavailable
        eq("CPU: N/A", p.update(6*s, 12*s, 4)); // reset baseline
        eq("CPU: 50.0%", p.update(7*s, 14*s, 4));
        eq("CPU: N/A", p.update(8*s, 1, 4)); // counter rollback
        eq("CPU: N/A", p.update(9*s, s, 2)); // processor count changed
        eq("CPU: 50.0%", p.update(10*s, 2*s, 2));
        eq("CPU: N/A", p.update(11*s, 3*s, 0)); // invalid processor count
        eq("CPU: N/A", p.update(12*s, 4*s, 2));
        eq("CPU: 50.0%", p.update(13*s, 5*s, 2));

        String sampled = ClientCpuUsage.getUsageString();
        eq("CPU: N/A", sampled);
        eq(sampled, ClientCpuUsage.getUsageString());
        System.out.println("CPU delta, cache, elapsed-time normalization, reset and fallback checks passed");
    }
}
