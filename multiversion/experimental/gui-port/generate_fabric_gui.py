#!/usr/bin/env python3
"""Generate a Fabric GUI build against each exact supported Minecraft version."""
import argparse,json,shutil,sys
from pathlib import Path
from attach_gui import attach
from release_gui import FABRIC

ROOT=Path(__file__).resolve().parents[3]
VERSION="0.1.5-alpha"
PKG="net/pitan76/memoryusagetitle"

def plan():
    rows=[]
    for _,(targets,base) in FABRIC.items():
        for mc in targets:
            java=21 if mc in ("1.20.5","1.20.6") else base
            native=mc.startswith("26.")
            newest=mc.startswith("1.21.") and int(mc.split(".")[2])>=6
            rows.append({"mc":mc,"java":java,"runner":max(17,java),
                         "loom":"1.19.7" if native else "1.14.10" if newest else "1.10.5" if java==21 else "1.9.2",
                         "gradle":"9.8.0" if native else "9.2.1" if newest else "8.12.1" if java==21 else "8.11.1",
                         "loader":"0.20.1" if mc.startswith("26.4") else "0.18.6" if native else "0.18.1" if newest else "0.16.10"})
    return rows

def generate(mc,p):
    row=next(x for x in plan() if x["mc"]==mc)
    java,runner,loom,loader=(row[k] for k in ("java","runner","loom","loader"))
    native=mc.startswith("26.")
    p.mkdir(parents=True,exist_ok=True)
    (p/"settings.gradle").write_text("""pluginManagement {
    repositories { maven { url = 'https://maven.fabricmc.net/' }; gradlePluginPortal(); mavenCentral() }
}
rootProject.name = 'memory-usage-title-fabric'
""")
    (p/"gradle.properties").write_text("org.gradle.jvmargs=-Xmx3G\n")
    plugin="net.fabricmc.fabric-loom" if native else "fabric-loom"
    mappings="" if native else "mappings loom.officialMojangMappings()"
    dep="implementation" if native else "modImplementation"
    (p/"build.gradle").write_text(f"""plugins {{
    id '{plugin}' version '{loom}'
}}
version = '{VERSION}'
group = 'net.pitan76'
base.archivesName = 'memory-usage-title-fabric-{mc}'
repositories {{ mavenCentral() }}
dependencies {{
    minecraft 'com.mojang:minecraft:{mc}'
    {mappings}
    {dep} 'net.fabricmc:fabric-loader:{loader}'
}}
java.toolchain.languageVersion = JavaLanguageVersion.of({runner})
tasks.withType(JavaCompile).configureEach {{
    options.encoding = 'UTF-8'
    options.release = {java}
}}
""")
    pkg=p/"src/main/java"/PKG
    (pkg/"mixin").mkdir(parents=True)
    shared=ROOT/"multiversion/shared/src/main/java"/PKG
    shutil.copyfile(shared/"MemoryUsageTitle.java",pkg/"MemoryUsageTitle.java")
    mixin=(shared/"mixin/MinecraftClientMixin.java").read_text()
    if not native:
        mixin=mixin.replace(", remap = false","")
    (pkg/"mixin/MinecraftClientMixin.java").write_text(mixin)
    res=p/"src/main/resources"
    (res/"assets/memoryusagetitle").mkdir(parents=True)
    shutil.copyfile(ROOT/"LICENSE",res/"LICENSE")
    shutil.copyfile(ROOT/"common/src/main/resources/assets/memoryusagetitle/logo.png",res/"assets/memoryusagetitle/logo.png")
    meta={
        "schemaVersion":1,"id":"memoryusagetitle","version":VERSION,
        "name":"Memory Usage Title","description":"Displays configurable Minecraft JVM RAM and CPU usage in the window title.",
        "authors":["Pitan","DraconiaLegends (maintenance)"],"license":"MIT",
        "contact":{"homepage":"https://www.curseforge.com/minecraft/mc-mods/memory-usage-title","sources":"https://github.com/PTOM76/memory-usage-title","issues":"https://github.com/PTOM76/memory-usage-title/issues"},
        "icon":"assets/memoryusagetitle/logo.png","environment":"client",
        "mixins":["memoryusagetitle-common.mixins.json"],
        "depends":{"minecraft":["="+mc],"fabricloader":">="+loader,"java":">="+str(java)}
    }
    (res/"fabric.mod.json").write_text(json.dumps(meta,indent=2))
    cfg={"required":True,"minVersion":"0.8","package":"net.pitan76.memoryusagetitle.mixin","compatibilityLevel":"JAVA_"+str(min(java,21)),"client":["MinecraftClientMixin"],"injectors":{"defaultRequire":1}}
    (res/"memoryusagetitle-common.mixins.json").write_text(json.dumps(cfg,indent=2))
    attach(pkg,res,mc,java,not native)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--matrix",action="store_true")
    p.add_argument("--target")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.matrix:
        print(json.dumps({"include":plan()}))
    elif a.target and a.output:
        generate(a.target,a.output)
    else:
        p.error("choose --matrix or --target and --output")
