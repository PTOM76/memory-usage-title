#!/usr/bin/env python3
"""Generate isolated NeoForge projects from shared Early Fix sources."""
from pathlib import Path
import argparse
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.2-early-fix"
TARGETS = {
    "1.20.2": ("20.2.93", 17),
    "1.20.4": ("20.4.253", 17),
    "1.20.5": ("20.5.21-beta", 21),
    "1.20.6": ("20.6.144", 21),
    "1.21": ("21.0.167", 21),
    "1.21.1": ("21.1.268", 21),
    "1.21.2": ("21.2.1-beta", 21),
    "1.21.3": ("21.3.100", 21),
    "1.21.4": ("21.4.161", 21),
    "1.21.5": ("21.5.101", 21),
    "1.21.6": ("21.6.20-beta", 21),
    "1.21.7": ("21.7.25-beta", 21),
    "1.21.8": ("21.8.57", 21),
    "1.21.9": ("21.9.16-beta", 21),
    "1.21.10": ("21.10.64", 21),
    "1.21.11": ("21.11.48", 21),
    "26.1": ("26.1.0.19-beta", 25),
    "26.1.1": ("26.1.1.15-beta", 25),
    "26.1.2": ("26.1.2.130", 25),
    "26.2": ("26.2.0.95", 25),
    "26.3": ("26.3.0.119", 25),
}
CLUSTERS = [
    ["1.20.2", "1.20.4"],
    ["1.20.5", "1.20.6"],
    ["1.21", "1.21.1"],
    ["1.21.2", "1.21.3", "1.21.4"],
    ["1.21.5", "1.21.6", "1.21.7", "1.21.8"],
    ["1.21.9", "1.21.10", "1.21.11"],
    ["26.1", "26.1.1", "26.1.2"],
    ["26.2", "26.3"],
]

def generate(mc, dest):
    neo, java = TARGETS[mc]
    old = mc == "1.20.2"
    modern = mc.startswith("26.")
    dest.mkdir(parents=True, exist_ok=True)
    def write(path, data):
        p = dest / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data, encoding="utf-8")
    write("settings.gradle", """pluginManagement {
    repositories {
        gradlePluginPortal()
        maven { url = 'https://maven.neoforged.net/releases' }
    }
}
rootProject.name = 'memory-usage-title-neoforge'
""")
    use_neogradle = old or mc == "1.20.5"
    plugin = ("id 'net.neoforged.gradle.userdev' version '7.0.116'" if old else
              "id 'net.neoforged.gradle.userdev' version '7.1.39'" if mc == "1.20.5" else
              "id 'net.neoforged.moddev' version '2.0.149'")
    legacy_manifest = "jar { manifest { attributes('MixinConfigs': 'memoryusagetitle-common.mixins.json') } }" if old else ""
    setup = f"""dependencies {{ implementation 'net.neoforged:neoforge:{neo}' }}
runs {{
    configureEach {{ modSource project.sourceSets.main }}
    client {{ }}
}}
{legacy_manifest}
""" if use_neogradle else f"""neoForge {{
    version = '{neo}'
    runs {{ client {{ client() }} }}
    mods {{ memoryusagetitle {{ sourceSet(sourceSets.main) }} }}
}}
"""
    write("build.gradle", f"""plugins {{
    id 'java-library'
    {plugin}
}}
group = 'net.pitan76'
version = '{VERSION}'
base {{ archivesName = 'memory-usage-title-neoforge-{mc}' }}
java {{ toolchain.languageVersion = JavaLanguageVersion.of({java}); withSourcesJar() }}
{setup}
tasks.withType(JavaCompile).configureEach {{
    options.encoding = 'UTF-8'
    options.release = {java}
}}
""")
    write("gradle.properties", "org.gradle.jvmargs=-Xmx3G\norg.gradle.daemon=false\n")
    shutil.copytree(ROOT / "multiversion/shared/src/main/java", dest / "src/main/java", dirs_exist_ok=True)
    resource = dest / "src/main/resources"
    logo = resource / "assets/memoryusagetitle/logo.png"
    logo.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "common/src/main/resources/assets/memoryusagetitle/logo.png", logo)
    shutil.copy2(ROOT / "LICENSE", resource / "LICENSE")
    header = "" if modern else 'modLoader="javafml"\nloaderVersion="[1,)"\n'
    required = 'mandatory=true' if old else 'type="required"'
    mixins = "" if old else '\n[[mixins]]\nconfig="memoryusagetitle-common.mixins.json"\n'
    metadata = header + f'''license="MIT"
issueTrackerURL="https://github.com/PTOM76/memory-usage-title/issues"
[[mods]]
modId="memoryusagetitle"
version="{VERSION}"
displayName="Memory Usage Title"
displayURL="https://www.curseforge.com/minecraft/mc-mods/memory-usage-title"
logoFile="assets/memoryusagetitle/logo.png"
authors="Pitan, DraconiaLegends"
description="Displays JVM heap usage and its maximum in the Minecraft title bar."

[[dependencies.memoryusagetitle]]
modId="neoforge"
{required}
versionRange="[{neo},)"
ordering="NONE"
side="BOTH"

[[dependencies.memoryusagetitle]]
modId="minecraft"
{required}
versionRange="[{mc}]"
ordering="NONE"
side="BOTH"
''' + mixins
    name = "mods.toml" if mc in ("1.20.2", "1.20.4") else "neoforge.mods.toml"
    write("src/main/resources/META-INF/" + name, metadata)
    config = {"required": True, "minVersion": "0.8",
              "package": "net.pitan76.memoryusagetitle.mixin",
              "compatibilityLevel": "JAVA_" + str(min(java,21)),
              "client": ["MinecraftClientMixin"], "injectors": {"defaultRequire": 1}}
    write("src/main/resources/memoryusagetitle-common.mixins.json", json.dumps(config, indent=2) + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=TARGETS)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--matrix", action="store_true")
    args = parser.parse_args()
    if args.matrix:
        print(json.dumps({"include": [{"mc": mc, "java": java, "gradle": "8.14.5" if mc == "1.20.2" else "9.2.1"} for mc, (neo,java) in TARGETS.items()]}))
    elif args.target and args.output:
        generate(args.target, args.output)
    else:
        parser.error("provide --matrix or --target and --output")
