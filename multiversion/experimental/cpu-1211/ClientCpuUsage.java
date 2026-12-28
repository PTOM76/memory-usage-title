package net.pitan76.memoryusagetitle;

import java.lang.management.ManagementFactory;
import java.util.Locale;
import com.sun.management.OperatingSystemMXBean;

/** Client JVM CPU usage, normalized across available logical processors. */
public final class ClientCpuUsage {
    static final long SAMPLE_INTERVAL = 1_000_000_000L;
    private static final String UNAVAILABLE = "CPU: N/A";
    private static final Sampler SAMPLER = new Sampler();

    private ClientCpuUsage() {}

    public static synchronized String getUsageString() {
        long now = System.nanoTime();
        if (SAMPLER.shouldSample(now)) {
            long cpu = -1;
            int processors = 0;
            try {
                java.lang.management.OperatingSystemMXBean os =
                        ManagementFactory.getOperatingSystemMXBean();
                if (os instanceof OperatingSystemMXBean) {
                    cpu = ((OperatingSystemMXBean) os).getProcessCpuTime();
                    processors = Runtime.getRuntime().availableProcessors();
                }
            } catch (RuntimeException | LinkageError ignored) {
                cpu = -1;
            }
            SAMPLER.update(now, cpu, processors);
        }
        return SAMPLER.cached;
    }

    /** Package-private for deterministic tests without native calls or sleeps. */
    static final class Sampler {
        private boolean attempted;
        private long lastTime;
        private long lastCpu = -1;
        private int lastProcessors;
        private String cached = UNAVAILABLE;

        boolean shouldSample(long now) {
            return !attempted || now - lastTime >= SAMPLE_INTERVAL;
        }

        String update(long now, long cpu, int processors) {
            if (!shouldSample(now)) return cached;
            long elapsed = now - lastTime;
            cached = UNAVAILABLE;
            if (attempted && elapsed > 0 && lastCpu >= 0 && cpu >= lastCpu
                    && processors > 0 && processors == lastProcessors) {
                double load = (cpu - lastCpu) / ((double) elapsed * processors);
                // CPU time is quantized on some platforms; bound transient overshoots.
                cached = formatLoad(Math.min(1.0, load));
            }
            attempted = true;
            lastTime = now;
            lastCpu = cpu >= 0 && processors > 0 ? cpu : -1;
            lastProcessors = processors;
            return cached;
        }
    }

    static String formatLoad(double load) {
        if (!Double.isFinite(load) || load < 0.0 || load > 1.0) {
            return UNAVAILABLE;
        }
        return String.format(Locale.ROOT, "CPU: %.1f%%", load * 100.0);
    }
}
