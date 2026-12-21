package net.pitan76.memoryusagetitle;

import java.lang.management.ManagementFactory;
import java.util.Locale;
import com.sun.management.OperatingSystemMXBean;

/** Client JVM CPU usage, normalized across available logical processors. */
public final class ClientCpuUsage {
    private static final long SAMPLE_INTERVAL = 1_000_000_000L;
    private static final java.lang.management.OperatingSystemMXBean OS =
            ManagementFactory.getOperatingSystemMXBean();
    private static long lastSample;
    private static boolean sampled;
    private static String cached = "CPU: N/A";

    private ClientCpuUsage() {}

    public static synchronized String getUsageString() {
        long now = System.nanoTime();
        if (!sampled || now - lastSample >= SAMPLE_INTERVAL) {
            sampled = true;
            lastSample = now;
            cached = "CPU: N/A";
            try {
                if (OS instanceof OperatingSystemMXBean) {
                    OperatingSystemMXBean bean = (OperatingSystemMXBean) OS;
                    cached = formatLoad(bean.getProcessCpuLoad());
                }
            } catch (RuntimeException | LinkageError ignored) {
                // CPU reporting is optional; never interrupt the title or RAM display.
            }
        }
        return cached;
    }

    static String formatLoad(double load) {
        if (!Double.isFinite(load) || load < 0.0 || load > 1.0) {
            return "CPU: N/A";
        }
        return String.format(Locale.ROOT, "CPU: %.1f%%", load * 100.0);
    }
}
