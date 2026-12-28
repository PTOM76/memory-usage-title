#!/usr/bin/env python3
"""Build-plan and conservative bundle validation for the NeoForge GUI alpha."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import tomllib
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import generate

VERSION = "0.1.5-alpha"
TARGETS = dict(generate.TARGETS, **{"26.4": ("26.4.0.0-beta", 25)})
PACKAGE = "net/pitan76/memoryusagetitle/"
METADATA = {"META-INF/mods.toml", "META-INF/neoforge.mods.toml"}
REQUIRED = {"LICENSE", "memoryusagetitle-common.mixins.json",
            PACKAGE+"MemoryUsageTitle.class", PACKAGE+"ClientCpuUsage.class",
            PACKAGE+"mixin/MinecraftClientMixin.class",
            PACKAGE+"neoforge/MemoryUsageTitleNeoForge.class", PACKAGE+"ClientTitleSettings.class", PACKAGE+"client/TitleSettingsScreen.class", PACKAGE+"mixin/TitleOptionsMixin.class"}

def family(mc):
    return "26.x" if mc.startswith("26.") else ".".join(mc.split(".")[:2])+".x"

def filename(label):
    return f"memory-usage-title-neoforge-{label}-{VERSION}.jar"

def generate_cpu(mc, dest):
    generate.TARGETS.update(TARGETS)
    generate.VERSION = VERSION
    generate.generate(mc, dest)
    pkg = dest/"src/main/java"/PACKAGE
    shutil.copyfile(Path(__file__).with_name("cpu-1211")/"ClientCpuUsage.java", pkg/"ClientCpuUsage.java")
    mixin = pkg/"mixin/MinecraftClientMixin.java"
    s = mixin.read_text()
    old = 'ci.setReturnValue(ci.getReturnValue() + " | " + MemoryUsageTitle.getUsageString());'
    assert s.count(old) == 1
    mixin.write_text(s.replace(old, 'ci.setReturnValue(ci.getReturnValue() + " | " + MemoryUsageTitle.getUsageString() + " | " + net.pitan76.memoryusagetitle.ClientCpuUsage.getUsageString());'))
    from gui_port_bridge import attach
    attach(pkg, dest/"src/main/resources", mc, TARGETS[mc][1], False)
    if mc == "1.21.1":
        shutil.copyfile(Path(__file__).with_name("gui-1211")/"ClientGuiEntrypoint.java",pkg/"client/ClientGuiEntrypoint.java")
    meta = dest/"src/main/resources/META-INF"/("mods.toml" if mc in ("1.20.2","1.20.4") else "neoforge.mods.toml")
    s = meta.read_text()
    old = "Displays JVM heap usage and its maximum in the Minecraft title bar."
    assert s.count(old) == 1
    meta.write_text(s.replace(old,"Displays configurable local Minecraft JVM RAM and CPU usage in the window title."))

def metadata(z):
    paths = METADATA & set(z.namelist())
    assert len(paths) == 1, paths
    path = paths.pop()
    return path, tomllib.loads(z.read(path).decode())

def verify(z, targets, neo_range):
    names = set(z.namelist())
    assert len(names) == len(z.namelist()) and z.testzip() is None
    assert REQUIRED <= names and "fabric.mod.json" not in names
    assert not any(re.match(r"META-INF/[^/]+\.(SF|RSA|DSA|EC)$", n, re.I) for n in names)
    java = TARGETS[targets[0]][1]
    assert all(TARGETS[v][1] == java for v in targets)
    assert all(struct.unpack(">H", z.read(n)[6:8])[0] == java+44 for n in names if n.endswith(".class"))
    mixin = z.read(PACKAGE+"mixin/MinecraftClientMixin.class")
    assert b"ClientTitleSettings" in mixin and b"ClientCpuUsage" in z.read(PACKAGE+"ClientTitleSettings.class")
    assert b"Coming soon" in z.read(PACKAGE+"client/TitleSettingsScreen.class")
    assert b"getProcessCpuTime" in z.read(PACKAGE+"ClientCpuUsage.class")
    assert b"getProcessCpuLoad" not in z.read(PACKAGE+"ClientCpuUsage.class")
    cfg = json.loads(z.read("memoryusagetitle-common.mixins.json"))
    assert cfg["client"] == ["MinecraftClientMixin","TitleOptionsMixin"] and cfg["compatibilityLevel"] == "JAVA_"+str(min(java,21))
    path,m = metadata(z)
    assert m["mods"][0]["modId"] == "memoryusagetitle" and m["mods"][0]["version"] == VERSION
    deps = {d["modId"]:d["versionRange"] for d in m["dependencies"]["memoryusagetitle"]}
    assert deps == {"minecraft":",".join(f"[{v}]" for v in targets),"neoforge":neo_range}, deps
    if "1.20.2" in targets:
        assert b"MixinConfigs: memoryusagetitle-common.mixins.json" in z.read("META-INF/MANIFEST.MF")
    else:
        assert m["mixins"] == [{"config":"memoryusagetitle-common.mixins.json"}]
    return path,m

def identity(z):
    path,m = metadata(z)
    for d in m["dependencies"]["memoryusagetitle"]:
        assert d["modId"] in ("minecraft","neoforge")
        d["versionRange"] = "<version range>"
    # Include metadata schema, all classes, manifest, mixins, and other resources.
    hashes = [(n,hashlib.sha256(z.read(n)).hexdigest()) for n in sorted(z.namelist())
              if not n.endswith("/") and n != path]
    return json.dumps([path,m,hashes],sort_keys=True)

def neo_range(targets):
    if len(targets) == 1:
        return f"[{TARGETS[targets[0]][0]},)"
    ranges = []
    for mc in targets:
        lower = TARGETS[mc][0]
        parts = lower.split("-")[0].split(".")
        # NeoForge 20/21 use major.minor; 26.x adds the MC patch component.
        prefix = parts[:3] if mc.startswith("26.") else parts[:2]
        upper = ".".join(prefix[:-1]+[str(int(prefix[-1])+1)])
        ranges.append(f"[{lower},{upper})")
    return ",".join(ranges)

def bundle(root, dest):
    dest.mkdir(parents=True,exist_ok=True)
    groups = {}
    inputs = {}
    for mc,(neo,java) in TARGETS.items():
        p = root/f"neo-gui-{mc}-unpublished"/filename(mc)
        with zipfile.ZipFile(p) as z:
            verify(z,[mc],f"[{neo},)")
            groups.setdefault((family(mc),identity(z)),[]).append(mc)
        inputs[mc] = p
    manifest = []
    for (fam,ident),targets in groups.items():
        first = targets[0]
        all_family = [v for v in TARGETS if family(v)==fam]
        label = fam if targets==all_family else (first if len(targets)==1 else "+".join(targets))
        out = dest/filename(label)
        assert not out.exists(),out
        rng = neo_range(targets)
        with zipfile.ZipFile(inputs[first]) as src,zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as dst:
            path,_ = metadata(src)
            for item in src.infolist():
                data = src.read(item)
                if item.filename == path and len(targets)>1:
                    s = data.decode()
                    for old,new in ((f'[{first}]',",".join(f"[{v}]" for v in targets)),
                                    (f'[{TARGETS[first][0]},)',rng)):
                        key = f'versionRange="{old}"'
                        assert s.count(key)==1,key
                        s=s.replace(key,f'versionRange="{new}"')
                    data=s.encode()
                dst.writestr(item,data)
        with zipfile.ZipFile(out) as z:
            verify(z,targets,rng)
            assert identity(z)==ident
        manifest.append({"file":out.name,"minecraft":targets,"java":TARGETS[first][1],
                         "neoforge_range":rng,"sha256":hashlib.sha256(out.read_bytes()).hexdigest()})
        print(label, "validated bundle:", ", ".join(targets), flush=True)
    covered=[v for entry in manifest for v in entry["minecraft"]]
    assert sorted(covered)==sorted(TARGETS) and len(covered)==len(set(covered))
    (dest/"release-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(f"{len(TARGETS)} exact targets -> {len(manifest)} validated candidate JARs. Runtime tests pending.")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--matrix",action="store_true")
    p.add_argument("--target",choices=TARGETS)
    p.add_argument("--output",type=Path)
    p.add_argument("--verify",type=Path)
    p.add_argument("--bundle",type=Path)
    a=p.parse_args()
    if a.matrix:
        print(json.dumps({"include":[{"mc":mc,"java":java,"gradle":"8.14.5" if mc=="1.20.2" else "9.2.1"} for mc,(neo,java) in TARGETS.items()]}))
    elif a.target and a.verify:
        with zipfile.ZipFile(a.verify) as z:
            verify(z,[a.target],neo_range([a.target]))
        print(a.target,"validated")
    elif a.target and a.output:
        generate_cpu(a.target,a.output)
    elif a.bundle and a.output:
        bundle(a.bundle,a.output)
    else:
        p.error("choose --matrix, --target with --output/--verify, or --bundle with --output")
