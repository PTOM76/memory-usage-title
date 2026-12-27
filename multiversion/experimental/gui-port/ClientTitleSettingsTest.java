package net.pitan76.memoryusagetitle;

import java.nio.file.Files;
import java.nio.file.Path;
import net.pitan76.memoryusagetitle.ClientTitleSettings.Preferences;

public final class ClientTitleSettingsTest {
    private static void check(boolean test) {
        if (!test) throw new AssertionError("Client display selection test failed");
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("mut-client-settings");
        Path file = dir.resolve("memoryusagetitle-client.properties");
        try {
            ClientTitleSettings.load(file);
            check(ClientTitleSettings.current().equals(new Preferences(true, true)));
            for (boolean ram : new boolean[]{true, false}) {
                for (boolean cpu : new boolean[]{true, false}) {
                    Preferences p = new Preferences(ram, cpu);
                    check(ClientTitleSettings.save(p));
                    ClientTitleSettings.load(file);
                    check(ClientTitleSettings.current().equals(p));
                    String title = ClientTitleSettings.append("Minecraft");
                    check(title.startsWith("Minecraft"));
                    check(title.contains(" | RAM: ") == ram);
                    check(title.contains(" | CPU: ") == cpu);
                    if (!ram && !cpu) check(title.equals("Minecraft"));
                }
            }
            Files.write(file, "showRam=invalid\nshowCpu=false\n".getBytes(java.nio.charset.StandardCharsets.UTF_8));
            ClientTitleSettings.load(file);
            check(ClientTitleSettings.current().equals(new Preferences(true, false)));
            System.out.println("All four title combinations, default behavior and saved preferences passed.");
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(dir);
        }
    }
}
