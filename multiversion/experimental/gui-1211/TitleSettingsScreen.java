package net.pitan76.memoryusagetitle.client;

import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import net.pitan76.memoryusagetitle.ClientTitleSettings;
import net.pitan76.memoryusagetitle.ClientTitleSettings.Preferences;

/** Only client RAM/CPU switches are active. Future controls cannot perform actions. */
public final class TitleSettingsScreen extends Screen {
    private final Screen parent;
    private Preferences draft;
    private boolean saveFailed;
    private int top;
    private Button ramButton;
    private Button cpuButton;

    public TitleSettingsScreen(Screen parent) {
        super(Component.literal("Memory Usage Title"));
        this.parent = parent;
        this.draft = ClientTitleSettings.current();
    }

    private Component toggle(String name, boolean on) {
        return Component.literal(name + ": " + (on ? "ON" : "OFF"));
    }

    private Button button(Component text, int x, int y, int w, Button.OnPress action) {
        return addRenderableWidget(Button.builder(text, action).bounds(x, y, w, 20).build());
    }

    private void disabled(String name, int x, int y, int w) {
        Button b = button(Component.literal(name + " - Coming soon"), x, y, w, ignored -> {});
        b.active = false;
    }

    @Override protected void init() {
        int w = Math.min(290, width - 12);
        int x = (width - w) / 2;
        int half = (w - 4) / 2;
        top = Math.max(2, (height - 216) / 2);
        ramButton = button(toggle("My RAM", draft.ram()), x, top + 32, half, b -> {
            draft = new Preferences(!draft.ram(), draft.cpu());
            b.setMessage(toggle("My RAM", draft.ram()));
        });
        cpuButton = button(toggle("My CPU", draft.cpu()), x + half + 4, top + 32, half, b -> {
            draft = new Preferences(draft.ram(), !draft.cpu());
            b.setMessage(toggle("My CPU", draft.cpu()));
        });
        disabled("Receive server statistics", x, top + 70, w);
        disabled("Server RAM", x, top + 92, half);
        disabled("Server CPU", x + half + 4, top + 92, half);
        disabled("Server settings", x, top + 114, w);
        disabled("Advanced settings", x, top + 151, w);
        button(Component.literal("Save & Done"), x, top + 190, half, b -> {
            saveFailed = !ClientTitleSettings.save(draft);
            if (!saveFailed) {
                Minecraft.getInstance().updateTitle();
                onClose();
            }
        });
        button(Component.literal("Cancel"), x + half + 4, top + 190, half, b -> onClose());
    }

    @Override public void render(GuiGraphics graphics, int mouseX, int mouseY, float delta) {
        renderBackground(graphics, mouseX, mouseY, delta);
        graphics.drawCenteredString(font, title, width / 2, top + 2, 0xFFFFFF);
        graphics.drawCenteredString(font, "Client - your own Minecraft process", width / 2, top + 19, 0xDDDDDD);
        graphics.drawCenteredString(font, "Server", width / 2, top + 57, 0xAAAAAA);
        graphics.drawCenteredString(font, "Advanced", width / 2, top + 138, 0xAAAAAA);
        if (saveFailed) graphics.drawCenteredString(font, "Could not save settings. Try again.", width / 2, top + 176, 0xFF7777);
        super.render(graphics, mouseX, mouseY, delta);
    }

    @Override public void onClose() {
        Minecraft.getInstance().setScreen(parent);
    }
}
