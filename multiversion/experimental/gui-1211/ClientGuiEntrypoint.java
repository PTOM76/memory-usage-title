package net.pitan76.memoryusagetitle.client;

import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.loading.FMLPaths;
import net.neoforged.neoforge.client.gui.IConfigScreenFactory;
import net.pitan76.memoryusagetitle.ClientTitleSettings;
import net.pitan76.memoryusagetitle.MemoryUsageTitle;

@Mod(value = MemoryUsageTitle.MOD_ID, dist = Dist.CLIENT)
public final class ClientGuiEntrypoint {
    public ClientGuiEntrypoint(ModContainer container) {
        ClientTitleSettings.load(FMLPaths.CONFIGDIR.get().resolve("memoryusagetitle-client.properties"));
        IConfigScreenFactory factory = (mod, parent) -> new TitleSettingsScreen(parent);
        container.registerExtensionPoint(IConfigScreenFactory.class, factory);
    }
}
