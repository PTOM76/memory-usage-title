package net.pitan76.memoryusagetitle;

import java.util.Locale;

/** Original Memory Usage Title by Pitan; maintenance by DraconiaLegends. */
public class MemoryUsageTitle {
    public static final String MOD_ID = "memoryusagetitle";
    public static String getUsageString() {
        Runtime runtime = Runtime.getRuntime();
        return formatUsage(Math.max(0L, runtime.totalMemory() - runtime.freeMemory()), runtime.maxMemory());
    }
    public static String formatUsage(long used, long max) {
        if (max <= 0) return "Memory: unavailable";
        double gib = 1024.0 * 1024 * 1024;
        return String.format(Locale.ROOT, "RAM: %.2f / %.2f GiB (%.1f%%)",
                used / gib, max / gib, 100.0 * used / max);
    }
}
