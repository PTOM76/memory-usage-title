package net.pitan76.memoryusagetitle.mixin;

import net.minecraft.client.Minecraft;
import net.pitan76.memoryusagetitle.MemoryUsageTitle;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = Minecraft.class, remap = false)
public abstract class MinecraftClientMixin {
    @Unique private long mut$lastTitleUpdateNanos;
    @Inject(method = "createTitle()Ljava/lang/String;", at = @At("RETURN"), cancellable = true, remap = false, require = 1)
    private void mut$getWindowTitle(CallbackInfoReturnable<String> ci) {
        ci.setReturnValue(ci.getReturnValue() + " | " + MemoryUsageTitle.getUsageString());
    }
    @Inject(method = "runTick(Z)V", at = @At("TAIL"), remap = false, require = 1)
    private void mut$refreshTitle(boolean tick, CallbackInfo ci) {
        long now = System.nanoTime();
        if (mut$lastTitleUpdateNanos == 0L || now - mut$lastTitleUpdateNanos >= 1_000_000_000L) {
            mut$lastTitleUpdateNanos = now;
            ((Minecraft)(Object)this).updateTitle();
        }
    }
}
