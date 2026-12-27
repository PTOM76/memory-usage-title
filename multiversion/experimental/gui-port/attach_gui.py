#!/usr/bin/env python3
"""Generate the client GUI against each exact game's screen API."""
import argparse,json,re,shutil,subprocess,tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
PKG="net/pitan76/memoryusagetitle"

def attach(pkg, res, mc, java, remap):
    minor=99 if mc.startswith("26.") else int(mc.split(".")[1])
    patch=int(mc.split(".")[2]) if len(mc.split("."))>2 else 0
    early=minor<=18
    old_button=minor<19 or (minor==19 and patch<3)
    old_screen=minor==16
    modern=minor==99
    later=modern and int(mc.split(".")[1])>=2
    open_method="setScreenAndShow" if later else "setScreen"
    settings=(HERE/"ClientTitleSettings.java").read_text()
    settings=settings.replace("public record Preferences(boolean ram, boolean cpu) {}", """public static final class Preferences {
        private final boolean ram, cpu;
        public Preferences(boolean ram, boolean cpu) { this.ram=ram; this.cpu=cpu; }
        public boolean ram() { return ram; }
        public boolean cpu() { return cpu; }
        @Override public boolean equals(Object other) {
            if (!(other instanceof Preferences)) return false;
            Preferences p=(Preferences)other;
            return p.ram==ram && p.cpu==cpu;
        }
        @Override public int hashCode() { return (ram?2:0)+(cpu?1:0); }
    }""")
    settings=settings.replace("    public static Preferences current() { return preferences; }","""    public static Preferences current() { return preferences; }
    public static synchronized void ensureLoaded(Path path) {
        if (file == null) load(path);
    }""")
    (pkg/"ClientTitleSettings.java").write_text(settings)
    cpu=(HERE/"ClientCpuUsage.java").read_text().replace("if (OS instanceof OperatingSystemMXBean bean) {","if (OS instanceof OperatingSystemMXBean) {\n                    OperatingSystemMXBean bean = (OperatingSystemMXBean) OS;")
    (pkg/"ClientCpuUsage.java").write_text(cpu)
    client=pkg/"client"; client.mkdir(exist_ok=True)
    s=(HERE/"TitleSettingsScreen.java").read_text()
    # Use vanilla widgets for the headers as well; no version-specific graphics renderer.
    s=s.replace("import net.minecraft.client.gui.GuiGraphics;\n","")
    start=s.index("    @Override public void render(")
    end=s.index("    @Override public void onClose()",start)
    s=s[:start]+s[end:]
    s=s.replace('        ramButton = button(', '        disabledHeader("Memory Usage Title", x, top, w);\n        disabledHeader("Client - your own Minecraft process", x, top + 20, w);\n        ramButton = button(')
    s=s.replace("top + 32","top + 40").replace("top + 70","top + 80").replace("top + 92","top + 100").replace("top + 114","top + 120").replace("top + 151","top + 160")
    s=s.replace('        disabled("Receive server statistics"', '        disabledHeader("Server", x, top + 60, w);\n        disabled("Receive server statistics"')
    s=s.replace('        disabled("Advanced settings"', '        disabledHeader("Advanced", x, top + 140, w);\n        disabled("Advanced settings"')
    s=s.replace("    private void disabled(String name", """    private void disabledHeader(String name, int x, int y, int w) {
        Button b = button(Component.literal(name), x, y, w, ignored -> {});
        b.active = false;
    }

    private void disabled(String name""")
    s=s.replace("if (!saveFailed) {\n                Minecraft.getInstance().updateTitle();\n                onClose();\n            }","if (!saveFailed) {\n                onClose();\n            } else {\n                b.setMessage(Component.literal(\"Save failed - retry\"));\n            }")
    # Compact layout on small windows, without cutting off buttons.
    s=s.replace("int w = Math.min(290, width - 12);","int w = Math.min(300, width - 12);").replace("top = Math.max(2, (height - 216) / 2);","top = Math.max(0, (height - 210) / 2);")
    # Old versions do not have a background in the base render.
    if minor<20:
        s=s.replace("    @Override public void onClose()", """    @Override public void render(com.mojang.blaze3d.vertex.PoseStack pose, int mouseX, int mouseY, float delta) {
        renderBackground(pose);
        super.render(pose, mouseX, mouseY, delta);
    }

    @Override public void onClose()""")
    elif minor==20 and patch<2:
        s=s.replace("    @Override public void onClose()", """    @Override public void render(net.minecraft.client.gui.GuiGraphics graphics, int mouseX, int mouseY, float delta) {
        renderBackground(graphics);
        super.render(graphics, mouseX, mouseY, delta);
    }

    @Override public void onClose()""")
    s=s.replace("Minecraft.getInstance().setScreen(parent)",f"Minecraft.getInstance().{open_method}(parent)")
    opt="net.minecraft.client.gui.screens."+("options." if minor>=21 else "")+"OptionsScreen"
    hook="""package net.pitan76.memoryusagetitle.mixin;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import OPT;
import net.minecraft.network.chat.Component;
import net.pitan76.memoryusagetitle.client.TitleSettingsScreen;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value=OptionsScreen.class, remap=REMAP)
public abstract class TitleOptionsMixin extends Screen {
    protected TitleOptionsMixin(Component title) { super(title); }
    @Inject(method="init()V", at=@At("TAIL"), remap=REMAP, require=1)
    private void mut$settingsButton(CallbackInfo ci) {
        addRenderableWidget(Button.builder(Component.literal("Memory Usage Title"),
            b -> Minecraft.getInstance().OPEN(new TitleSettingsScreen((Screen)(Object)this)))
            .bounds(4,4,110,20).build());
    }
}
""".replace("OPT",opt).replace("REMAP",str(remap).lower()).replace("OPEN",open_method)
    if old_button:
        s=s.replace("Button.builder(text, action).bounds(x, y, w, 20).build()","new Button(x, y, w, 20, text, action)")
        hook=hook.replace('Button.builder(Component.literal("Memory Usage Title"),\n            b -> Minecraft.getInstance().'+open_method+'(new TitleSettingsScreen((Screen)(Object)this)))\n            .bounds(4,4,110,20).build()', 'new Button(4,4,110,20,Component.literal("Memory Usage Title"), b -> Minecraft.getInstance().'+open_method+'(new TitleSettingsScreen((Screen)(Object)this)))')
    if early:
        s=s.replace("Component.literal(","new net.minecraft.network.chat.TextComponent(")
        hook=hook.replace("Component.literal(","new net.minecraft.network.chat.TextComponent(")
    if old_screen:
        s=s.replace("addRenderableWidget(","addButton(")
        hook=hook.replace("addRenderableWidget(","addButton(")
    # Forge 1.16.x official mappings retain the MCP class namespace.
    # Fabric uses Mojang class names, so leave that port unchanged.
    if old_screen and (pkg/"forge").is_dir():
        def legacy_names(source):
            replacements={
                "net.minecraft.client.gui.components.Button":"net.minecraft.client.gui.widget.button.Button",
                "net.minecraft.client.gui.screens.":"net.minecraft.client.gui.screen.",
                "net.minecraft.network.chat.Component":"net.minecraft.util.text.ITextComponent",
                "net.minecraft.network.chat.TextComponent":"net.minecraft.util.text.StringTextComponent",
                "com.mojang.blaze3d.vertex.PoseStack":"com.mojang.blaze3d.matrix.MatrixStack",
                "Button.OnPress":"Button.IPressable",
            }
            for before,after in replacements.items():
                source=source.replace(before,after)
            return re.sub(r"\bComponent\b","ITextComponent",source)
        s,hook=legacy_names(s),legacy_names(hook)
    (client/"TitleSettingsScreen.java").write_text(s)
    mixin=pkg/"mixin/MinecraftClientMixin.java"
    old=mixin.read_text()
    pattern=r'ci\.setReturnValue\(ci\.getReturnValue\(\) \+ " \| " \+ MemoryUsageTitle\.getUsageString\(\)(?: \+ " \| " \+ net\.pitan76\.memoryusagetitle\.ClientCpuUsage\.getUsageString\(\))?\);'
    new,n=re.subn(pattern,'ci.setReturnValue(net.pitan76.memoryusagetitle.ClientTitleSettings.append(ci.getReturnValue()));',old)
    assert n==1,old
    # Initialize on the client tick, not on a dedicated server or during construction.
    marker="long now = System.nanoTime();"
    assert new.count(marker)==1
    new=new.replace(marker,"net.pitan76.memoryusagetitle.ClientTitleSettings.ensureLoaded(Minecraft.getInstance().gameDirectory.toPath().resolve(\"config/memoryusagetitle-client.properties\"));\n        "+marker)
    mixin.write_text(new)
    (pkg/"mixin/TitleOptionsMixin.java").write_text(hook)
    cfg=res/"memoryusagetitle-common.mixins.json"
    c=json.loads(cfg.read_text()); c["client"].append("TitleOptionsMixin"); cfg.write_text(json.dumps(c,indent=2))
    if minor==20 and patch<=4:
        (res/"pack.mcmeta").write_text(json.dumps({"pack":{"description":"Memory Usage Title resources","pack_format":15,"supported_formats":{"min_inclusive":15,"max_inclusive":26}}}))
    # Test the shared settings code with exactly the configured Java bytecode target.
    with tempfile.TemporaryDirectory() as t:
        test=HERE/"ClientTitleSettingsTest.java"
        subprocess.run(["javac","--release",str(java),"-d",t,str(pkg/"MemoryUsageTitle.java"),str(pkg/"ClientCpuUsage.java"),str(pkg/"ClientTitleSettings.java"),str(test)],check=True)
        subprocess.run(["java","-cp",t,"net.pitan76.memoryusagetitle.ClientTitleSettingsTest"],check=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("project",type=Path);p.add_argument("mc");p.add_argument("java",type=int)
    p.add_argument("--remap",action="store_true");a=p.parse_args()
    attach(a.project/"src/main/java"/PKG,a.project/"src/main/resources",a.mc,a.java,a.remap)
