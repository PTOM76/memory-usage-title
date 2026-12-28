#!/usr/bin/env python3
"""Verify GUI Alpha artifacts, consolidate Forge, and submit only the approved target set."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tomllib
import urllib.request
import zipfile

VERSION = "0.1.5-alpha"
PKG = "net/pitan76/memoryusagetitle/"
FABRIC = {
    "1.16.x": (["1.16"]+[f"1.16.{i}" for i in range(1,6)],8),
    "1.17.x": (["1.17","1.17.1"],16),
    "1.18.x": (["1.18","1.18.1","1.18.2"],17),
    "1.19.x": (["1.19"]+[f"1.19.{i}" for i in range(1,5)],17),
    "1.20.x": (["1.20"]+[f"1.20.{i}" for i in range(1,7)],17),
    "1.21.x": (["1.21"]+[f"1.21.{i}" for i in range(1,12)],21),
    "26.x": (["26.1","26.1.1","26.1.2","26.2","26.3","26.4"],25),
}
FORGE = {
    "1.16.x": (8, {"1.16.1":"32.0.108","1.16.2":"33.0.61","1.16.3":"34.1.42","1.16.4":"35.1.37","1.16.5":"36.2.42"}),
    "1.17.1": (16, {"1.17.1":"37.1.1"}),
    "1.18.x": (17, {"1.18":"38.0.17","1.18.1":"39.1.0","1.18.2":"40.3.0"}),
    "1.19.x": (17, {"1.19":"41.1.0","1.19.1":"42.0.9","1.19.2":"43.5.0","1.19.3":"44.1.0","1.19.4":"45.4.0"}),
    "1.20-1.20.4": (17, {"1.20":"46.0.14","1.20.1":"47.4.28","1.20.2":"48.1.0","1.20.3":"49.0.2","1.20.4":"49.2.8"}),
    "1.20.6": (21, {"1.20.6":"50.2.14"}),
    "1.21.x": (21, {"1.21":"51.0.33","1.21.1":"52.1.16","1.21.3":"53.1.12","1.21.4":"54.1.18","1.21.5":"55.1.12","1.21.6":"56.0.9","1.21.7":"57.0.3","1.21.8":"58.1.21","1.21.9":"59.0.5","1.21.10":"60.1.13","1.21.11":"61.2.0"}),
    "26.x": (25, {"26.1":"62.0.9","26.1.1":"63.0.2","26.1.2":"64.1.6","26.2":"65.1.7","26.3":"66.1.8"}),
}

def filename(loader,label):
    return f"memory-usage-title-{loader}-{label}-{VERSION}.jar"

def range_mc(versions):
    return ",".join(f"[{v}]" for v in versions)

def common(z,java):
    names=set(z.namelist())
    assert len(names)==len(z.namelist()) and z.testzip() is None
    assert {"LICENSE","memoryusagetitle-common.mixins.json",PKG+"MemoryUsageTitle.class",PKG+"ClientCpuUsage.class",PKG+"ClientTitleSettings.class",PKG+"client/TitleSettingsScreen.class",PKG+"mixin/TitleOptionsMixin.class"} <= names
    assert "META-INF/neoforge.mods.toml" not in names
    assert not any(re.match(r"META-INF/[^/]+\.(SF|RSA|DSA|EC)$",n,re.I) for n in names)
    for n in (n for n in names if n.startswith(PKG) and n.endswith(".class")):
        data=z.read(n)
        assert data[:4]==b"\xca\xfe\xba\xbe" and struct.unpack(">H",data[6:8])[0]==java+44,(n,java)
    assert b"ClientCpuUsage" in z.read(PKG+"ClientTitleSettings.class")
    assert b"ClientTitleSettings" in z.read(PKG+"mixin/MinecraftClientMixin.class")
    assert b"Coming soon" in z.read(PKG+"client/TitleSettingsScreen.class")
    assert b"getProcessCpuTime" in z.read(PKG+"ClientCpuUsage.class")
    assert b"getProcessCpuLoad" not in z.read(PKG+"ClientCpuUsage.class")
    cfg=json.loads(z.read("memoryusagetitle-common.mixins.json"))
    assert cfg.get("client")==["MinecraftClientMixin","TitleOptionsMixin"] and cfg.get("required",False)
    return names

def verify_fabric(jar,targets,java):
    with zipfile.ZipFile(jar) as z:
        names=common(z,java)
        assert "META-INF/mods.toml" not in names
        m=json.loads(z.read("fabric.mod.json"))
        assert m["id"]=="memoryusagetitle" and m["version"]==VERSION and m["environment"]=="client"
        assert m["depends"]["minecraft"]==["="+v for v in targets],m["depends"]
        assert m["depends"]["java"]==f">={java}",m["depends"]

def verify_forge(z,targets,java,forge_range):
    names=common(z,java)
    assert "fabric.mod.json" not in names
    assert PKG+"mixin/MinecraftClientMixin.class" in names and PKG+"forge/MemoryUsageTitleForge.class" in names
    assert b"MixinConfigs: memoryusagetitle-common.mixins.json" in z.read("META-INF/MANIFEST.MF")
    m=tomllib.loads(z.read("META-INF/mods.toml").decode())
    assert m["mods"][0]["modId"]=="memoryusagetitle" and m["mods"][0]["version"]==VERSION
    deps={d["modId"]:d["versionRange"] for d in m["dependencies"]["memoryusagetitle"]}
    assert deps=={"minecraft":range_mc(targets),"forge":forge_range},deps
    if java<21:
        cfg=json.loads(z.read("memoryusagetitle-common.mixins.json"))
        assert cfg["refmap"]=="memoryusagetitle.refmap.json"
        assert json.loads(z.read(cfg["refmap"]))["mappings"]
    return m

def identity(z):
    m=tomllib.loads(z.read("META-INF/mods.toml").decode())
    m["loaderVersion"]="<loader>"
    for d in m["dependencies"]["memoryusagetitle"]:
        d["versionRange"]="<range>"
    hashes=[(n,hashlib.sha256(z.read(n)).hexdigest()) for n in sorted(z.namelist()) if not n.endswith("/") and n!="META-INF/mods.toml"]
    return json.dumps([m,hashes],sort_keys=True)

def forge_range(versions,targets):
    # Use disjoint major-version intervals rather than a single permissive lower bound.
    # Multiple Minecraft versions sharing a Forge major necessarily share one interval.
    bounds={}
    for v in targets:
        lower=versions[v]
        major=int(lower.split(".")[0])
        if major not in bounds or tuple(map(int,lower.split(".")))<tuple(map(int,bounds[major].split("."))):
            bounds[major]=lower
    return ",".join(f"[{lo},{major+1})" for major,lo in sorted(bounds.items()))

def entry(jar,targets,java,forge=None):
    return {"file":jar.name,"targets":targets,"java":java,"forge":forge,"sha256":hashlib.sha256(jar.read_bytes()).hexdigest()}

def build(loader,root,dest):
    dest.mkdir(parents=True,exist_ok=True)
    inputs=list(root.rglob("*.jar"))
    assert len(inputs)==len({p.name for p in inputs}),"Duplicate inputs"
    paths={p.name:p for p in inputs}
    manifest=[]
    if loader=="fabric":
        all_targets=[v for vs,_ in FABRIC.values() for v in vs]
        assert set(paths)=={filename(loader,v) for v in all_targets},paths.keys()
        def target_java(v,base):
            return 21 if v in ("1.20.5","1.20.6") else base
        def fabric_identity(z, targets):
            meta=json.loads(z.read("fabric.mod.json"))
            assert meta["depends"]["minecraft"]==["="+v for v in targets]
            meta["depends"]["minecraft"]="<range>"
            config_path="memoryusagetitle-common.mixins.json"
            config=json.loads(z.read(config_path))
            refmap=config.get("refmap")
            reference=None
            if refmap is not None:
                assert refmap in {"memory-usage-title-fabric-"+v+"-refmap.json" for v in targets},refmap
                reference=json.loads(z.read(refmap))
                config["refmap"]="<verified refmap filename>"
            manifest_path="META-INF/MANIFEST.MF"
            mf=z.read(manifest_path).decode("utf-8")
            # Ignore only the exact build-target marker; all other manifest attributes remain significant.
            pattern=r"^Fabric-Minecraft-Version: ([^\r\n]+)\r?\n"
            versions=re.findall(pattern,mf,re.M)
            assert len(versions)==1 and versions[0] in targets,versions
            mf=re.sub(pattern,"",mf,flags=re.M)
            hashes=[(n,hashlib.sha256(z.read(n)).hexdigest()) for n in sorted(z.namelist())
                    if not n.endswith("/") and n not in {"fabric.mod.json",config_path,manifest_path,refmap}]
            return json.dumps([meta,config,reference,mf,hashes],sort_keys=True)
        for label,(targets,base) in FABRIC.items():
            groups={}
            for mc in targets:
                java=target_java(mc,base)
                jar=paths[filename(loader,mc)]
                verify_fabric(jar,[mc],java)
                with zipfile.ZipFile(jar) as z:
                    groups.setdefault((java,fabric_identity(z,[mc])),[]).append(mc)
            for (java,ident),group in groups.items():
                out=dest/filename(loader,label if group==targets else "+".join(group))
                with zipfile.ZipFile(paths[filename(loader,group[0])]) as src,zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as dst:
                    for item in src.infolist():
                        data=src.read(item)
                        if item.filename=="fabric.mod.json":
                            m=json.loads(data)
                            m["depends"]["minecraft"]=["="+v for v in group]
                            data=(json.dumps(m,indent=2)+"\n").encode()
                        dst.writestr(item,data)
                verify_fabric(out,group,java)
                with zipfile.ZipFile(out) as z:
                    assert fabric_identity(z,group)==ident
                manifest.append(entry(out,group,java))
    else:
        all_targets=[v for _,versions in FORGE.values() for v in versions]
        assert set(paths)=={filename(loader,v) for v in all_targets},paths.keys()
        for label,(java,versions) in FORGE.items():
            groups={}
            for mc,forge in versions.items():
                with zipfile.ZipFile(paths[filename(loader,mc)]) as z:
                    verify_forge(z,[mc],java,f"[{forge},)")
                    groups.setdefault(identity(z),[]).append(mc)
            for ident,targets in groups.items():
                first=targets[0]
                out=dest/filename(loader,label if targets==list(versions) else "+".join(targets))
                rng=forge_range(versions,targets)
                with zipfile.ZipFile(paths[filename(loader,first)]) as src,zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as dst:
                    for item in src.infolist():
                        data=src.read(item)
                        if item.filename=="META-INF/mods.toml":
                            s=data.decode()
                            for old,new in ((f"[{first}]",range_mc(targets)),(f"[{versions[first]},)",rng)):
                                key=f'versionRange="{old}"'
                                assert s.count(key)==1,key
                                s=s.replace(key,f'versionRange="{new}"')
                            data=s.encode()
                        dst.writestr(item,data)
                with zipfile.ZipFile(out) as z:
                    verify_forge(z,targets,java,rng)
                    assert identity(z)==ident
                manifest.append(entry(out,targets,java,rng))
    targets=[v for e in manifest for v in e["targets"]]
    expected=[v for vs,_ in FABRIC.values() for v in vs] if loader=="fabric" else [v for _,vs in FORGE.values() for v in vs]
    assert len(targets)==len(set(targets)) and set(targets)==set(expected)
    if loader=="fabric":
        assert len(manifest)<len(expected),"No Fabric consolidation achieved; refusing publication"
    (dest/"release-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    for e in manifest:
        print("Validated",e["file"],e["targets"],flush=True)
    print(f"{loader}: {len(targets)} Minecraft targets in {len(manifest)} validated JARs.",flush=True)

def publish(loader,root):
    manifest=json.loads((root/"release-manifest.json").read_text())
    assert manifest and len(manifest)==len({e["file"] for e in manifest})
    assert {e["file"] for e in manifest}=={p.name for p in root.glob("*.jar")}
    expected={v for vs,_ in FABRIC.values() for v in vs} if loader=="fabric" else {v for _,vs in FORGE.values() for v in vs}
    covered=[v for e in manifest for v in e["targets"]]
    assert set(covered)==expected and len(covered)==len(set(covered))
    if loader=="fabric":
        assert len(manifest)<len(expected),"Unconsolidated Fabric batch; refusing publication"
    for e in manifest:
        jar=root/e["file"]
        assert hashlib.sha256(jar.read_bytes()).hexdigest()==e["sha256"]
        if loader=="fabric":
            targets=e["targets"]
            label,base=next((k,j) for k,(vs,j) in FABRIC.items() if set(targets)<=set(vs))
            assert all(e["java"]==(21 if v in ("1.20.5","1.20.6") else base) for v in targets)
            assert e["file"]==filename(loader,label if targets==FABRIC[label][0] else "+".join(targets))
            verify_fabric(jar,e["targets"],e["java"])
        else:
            java,versions=next((j,vs) for j,vs in FORGE.values() if set(e["targets"])<=set(vs))
            assert e["java"]==java and e["forge"]==forge_range(versions,e["targets"])
            with zipfile.ZipFile(jar) as z:
                verify_forge(z,e["targets"],java,e["forge"])
    token=os.environ.get("CURSEFORGE_API_TOKEN")
    if not token:
        raise SystemExit("Missing CurseForge token")
    base="https://minecraft.curseforge.com"
    headers={"X-Api-Token":token,"User-Agent":"MemoryUsageTitle-CI"}
    def get_json(path):
        with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers),timeout=60) as r:
            return json.load(r)
    versions=get_json("/api/game/versions")
    types=get_json("/api/game/version-types")
    def tag(name,cats):
        ids={x["id"] for x in versions if x["name"].casefold()==name.casefold() and x.get("gameVersionTypeID") in cats}
        assert len(ids)==1,(name,ids)
        return ids.pop()
    loader_cats={x["gameVersionTypeID"] for x in versions if x["id"]==10150 and x["name"].casefold()=="neoforge"}
    assert len(loader_cats)==1
    assert any(x["id"]==9638 and x["name"].casefold()=="client" for x in versions)
    loader_id=tag(loader,loader_cats)
    categories={"1.20":75125,"1.21":77784,"26.1":83806,"26.2":86297}
    def mc_tag(mc):
        family=".".join(mc.split(".")[:2])
        cats={categories[family]} if family in categories else {x["id"] for x in types if re.fullmatch(r"(?:Minecraft(?: Java(?: Edition)?)?\s+)?"+re.escape(family)+r"(?:\.x)?",x.get("name",""),re.I)}
        return tag(mc,cats)
    prepared=[]
    for e in manifest:
        jar=root/e["file"]
        label=jar.name.removeprefix(f"memory-usage-title-{loader}-").removesuffix(f"-{VERSION}.jar")
        targets=e["targets"]
        if loader=="fabric" and os.environ.get("FABRIC_REBUNDLE_EXISTING_264")=="1" and targets==["26.4"]:
            print("Keeping already uploaded standalone Fabric 26.4: CurseForge file ID 10651901",flush=True)
            continue
        tags=[mc_tag(v) for v in targets]+[loader_id,9638]
        assert len(tags)==len(set(tags))
        evidence=("Compiled and remapped against the designated Forge versions; merged only matching code, mappings, and resources. Forge dependency ranges are bounded by the compiled Forge major versions." if loader=="forge" else "Compiled against every declared Fabric target; bundled only identical compiled code and resource metadata.")
        notice="\n- A Forge 1.20.1 compatibility report remains under investigation; this GUI update is not a confirmed fix." if loader=="forge" and "1.20.1" in targets else ""
        metadata={
            "displayName":f"Memory Usage Title - {loader.title()} {label} - 0.1.5 Alpha",
            "gameVersions":tags,"releaseType":"alpha","isMarkedForManualRelease":False,"changelogType":"markdown",
            "changelog":f"Client GUI — {loader.title()} 0.1.5 Alpha.\n\n- Supports Minecraft {', '.join(targets)}.\n- Open Options > Memory Usage Title to independently enable or disable your own RAM and CPU display. Both enabled by default; local selections persist.\n- Server and advanced controls are visible, disabled and marked Coming soon.\n- Existing RAM usage, maximum heap and percentage calculation are unchanged.\n- No new commands, keybinds, external dependencies, GPU or server-wide monitoring.\n- {evidence}\n- Compiled for Java {e['java']}; newer Minecraft versions may require newer Java.\n- In-game testing remains pending.{notice}\n\nOriginal developer: Pitan. Additional maintainer: DraconiaLegends."
        }
        prepared.append((jar,metadata))
        print("Preflight passed:",jar.name,tags,flush=True)
    if loader=="fabric" and os.environ.get("FABRIC_REBUNDLE_EXISTING_264")=="1":
        assert len(prepared)==12,"Unexpected replacement bundle count"
    assert os.environ.get("GITHUB_RUN_ATTEMPT")=="1","Live upload retries disabled"
    for jar,meta in prepared:
        result=subprocess.run(["curl","--silent","--show-error","--fail","--max-time","180","--header","X-Api-Token: "+token,"--form-string","metadata="+json.dumps(meta),"--form",f"file=@{jar}",base+"/api/projects/973764/upload-file"],capture_output=True,text=True)
        if result.returncode:
            raise SystemExit(f"{jar.name}: upload failed or response uncertain. Check Author Console before retrying.")
        fid=json.loads(result.stdout)["id"]
        assert isinstance(fid,int) and fid>0
        print(f"Uploaded {jar.name}; CurseForge file ID {fid}",flush=True)
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:
            out.write(f"- {jar.name}: CurseForge file ID {fid}\n")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("loader",choices=["fabric","forge"])
    p.add_argument("--inputs",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--publish",type=Path)
    a=p.parse_args()
    if a.inputs and a.output and not a.publish:
        build(a.loader,a.inputs,a.output)
    elif a.publish and not a.inputs and not a.output:
        publish(a.loader,a.publish)
    else:
        p.error("choose --inputs and --output, or --publish")
