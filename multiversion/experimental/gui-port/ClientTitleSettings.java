package net.pitan76.memoryusagetitle;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Properties;
import java.util.logging.Logger;

/** Local display preferences. No network or server state. */
public final class ClientTitleSettings {
    private static final Logger LOG = Logger.getLogger("MemoryUsageTitle");
    private static volatile Preferences preferences = new Preferences(true, true);
    private static Path file;
    private ClientTitleSettings() {}

    public record Preferences(boolean ram, boolean cpu) {}

    public static Preferences current() { return preferences; }

    public static synchronized void load(Path path) {
        file = path;
        preferences = new Preferences(true, true);
        if (!Files.isRegularFile(path)) return;
        try (InputStream in = Files.newInputStream(path)) {
            Properties p = new Properties();
            p.load(in);
            preferences = new Preferences(read(p, "showRam"), read(p, "showCpu"));
        } catch (IOException | RuntimeException e) {
            LOG.warning("Could not read local title preferences; using defaults: " + e);
        }
    }

    private static boolean read(Properties p, String key) {
        return !"false".equalsIgnoreCase(p.getProperty(key, "true").trim());
    }

    public static synchronized boolean save(Preferences next) {
        if (file == null) return false;
        Path tmp = null;
        try {
            Files.createDirectories(file.toAbsolutePath().getParent());
            tmp = Files.createTempFile(file.toAbsolutePath().getParent(), "mut-", ".tmp");
            Properties p = new Properties();
            p.setProperty("showRam", Boolean.toString(next.ram()));
            p.setProperty("showCpu", Boolean.toString(next.cpu()));
            try (OutputStream out = Files.newOutputStream(tmp)) { p.store(out, "Local title display preferences"); }
            try {
                Files.move(tmp, file, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            } catch (java.nio.file.AtomicMoveNotSupportedException ignored) {
                Files.move(tmp, file, StandardCopyOption.REPLACE_EXISTING);
            }
            preferences = next;
            return true;
        } catch (IOException | RuntimeException e) {
            LOG.warning("Could not save local title preferences: " + e);
            return false;
        } finally {
            if (tmp != null) {
                try { Files.deleteIfExists(tmp); } catch (IOException ignored) {}
            }
        }
    }

    public static String append(String original) {
        Preferences p = current();
        String result = original;
        if (p.ram()) result += " | " + MemoryUsageTitle.getUsageString();
        if (p.cpu()) result += " | " + ClientCpuUsage.getUsageString();
        return result;
    }
}
