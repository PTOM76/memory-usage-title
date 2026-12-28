#!/usr/bin/env python3
"""Issue #3: replace only the loader-independent CPU classes in validated artifacts."""
import hashlib, json, os, re, subprocess, sys, tomllib, urllib.request, zipfile
from pathlib import Path
from copy import copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"gui-port"))
import release_gui as layout

PKG="net/pitan76/memoryusagetitle/"
CPU=PKG+"ClientCpuUsage"
ROOT=Path("originals")
DEST=Path("candidate")
STABLE="0.1.4.2"
ALPHA="0.1.5.1-alpha"
NEO=["1.20.2","1.20.4","1.20.5","1.20.6","1.21"]+[f"1.21.{i}" for i in range(1,12)]+["26.1","26.1.1","26.1.2","26.2","26.3","26.4"]
FABRIC=[v for vs,_ in layout.FABRIC.values() for v in vs]
FORGE=[v for _,vs in layout.FORGE.values() for v in vs]
EXPECTED={"neoforge":NEO,"fabric":FABRIC,"forge":FORGE}
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def inspect(z,loader):
    names=set(z.namelist())
    assert len(names)==len(z.namelist()) and z.testzip() is None
    assert not any(re.match(r"META-INF/[^/]+\.(SF|RSA|DSA|EC)$",n,re.I) for n in names)
    assert "LICENSE" in names and CPU+".class" in names and PKG+"MemoryUsageTitle.class" in names
    paths=names&{"fabric.mod.json","META-INF/mods.toml","META-INF/neoforge.mods.toml"}
    assert len(paths)==1
    path=paths.pop()
    if loader=="fabric":
        assert path=="fabric.mod.json"
        m=json.loads(z.read(path))
        assert m["id"]=="memoryusagetitle" and m["environment"]=="client"
        return path,m,m["version"],[v.removeprefix("=") for v in m["depends"]["minecraft"]]
    assert path!="fabric.mod.json"
    m=tomllib.loads(z.read(path).decode())
    assert m["mods"][0]["modId"]=="memoryusagetitle"
    deps={d["modId"]:d["versionRange"] for d in m["dependencies"]["memoryusagetitle"]}
    assert set(deps)=={"minecraft",loader}
    targets=re.findall(r"\[([^\],]+)\]",deps["minecraft"])
    assert deps["minecraft"]==",".join("["+v+"]" for v in targets)
    return path,m,m["mods"][0]["version"],targets

def read_batch(folder,loader):
    root=ROOT/folder
    entries=json.loads((root/"release-manifest.json").read_text())
    assert {e["file"] for e in entries}=={p.name for p in root.glob("*.jar")}
    for e in entries:
        p=root/e["file"]
        assert sha(p)==e["sha256"]
        targets=e.get("targets",e.get("minecraft"))
        with zipfile.ZipFile(p) as z:
            _,_,_,actual=inspect(z,loader)
            assert targets==actual
        yield p,targets,e["java"]

def compile_cpu():
    base=Path("multiversion/experimental/cpu")
    classes={}
    for java in (8,16,17,21,25):
        out=Path("compiled")/str(java)
        out.mkdir(parents=True,exist_ok=True)
        subprocess.run(["javac","--release",str(java),"-d",str(out),str(base/"ClientCpuUsage.java"),str(base/"ClientCpuUsageTest.java")],check=True)
        subprocess.run(["java","-cp",str(out),"net.pitan76.memoryusagetitle.ClientCpuUsageTest"],check=True)
        dis=subprocess.check_output(["javap","-p","-c","-classpath",str(out),"net.pitan76.memoryusagetitle.ClientCpuUsage"],text=True)
        assert "getProcessCpuTime" in dis and "getProcessCpuLoad" not in dis
        new={str(p.relative_to(out)):p.read_bytes() for p in (out/PKG).glob("ClientCpuUsage*.class") if not p.name.startswith("ClientCpuUsageTest")}
        assert CPU+".class" in new and CPU+"$Sampler.class" in new
        assert all(int.from_bytes(b[6:8],"big")==java+44 for b in new.values())
        classes[java]=new
    return classes

def patch(src,loader,targets,java,version,classes,label=None,forge_range=None):
    with zipfile.ZipFile(src) as z:
        path,m,old,actual=inspect(z,loader)
        assert old in {"0.1.4-alpha","0.1.4.1-alpha","0.1.5-alpha"}
        assert (version==ALPHA)==(old=="0.1.5-alpha")
        assert (PKG+"ClientTitleSettings.class" in z.namelist())==(version==ALPHA)
        before=z.read(CPU+".class")
        assert b"getProcessCpuLoad" in before
        assert int.from_bytes(before[6:8],"big")==java+44
        assert not any(n.startswith(CPU+"$") for n in z.namelist())
        assert actual==targets or (loader=="forge" and forge_range and actual==targets[:1])
        if label is None:
            label=src.name.removeprefix("memory-usage-title-"+loader+"-").removesuffix("-"+old+".jar")
        name=f"memory-usage-title-{loader}-{label}-{version}.jar"
        out=DEST/name
        assert not out.exists()
        changes={}
        raw=z.read(path)
        if loader=="fabric":
            m["version"]=version
            changes[path]=(json.dumps(m,indent=2)+"\n").encode()
        else:
            key=f'version="{old}"'.encode()
            assert raw.count(key)==1
            raw=raw.replace(key,f'version="{version}"'.encode())
            m["mods"][0]["version"]=version
            if forge_range:
                for d in m["dependencies"]["memoryusagetitle"]:
                    oldrange=d["versionRange"]
                    newrange=forge_range if d["modId"]=="forge" else ",".join("["+v+"]" for v in targets)
                    token=f'versionRange="{oldrange}"'.encode()
                    assert raw.count(token)==1
                    raw=raw.replace(token,f'versionRange="{newrange}"'.encode())
                    d["versionRange"]=newrange
            assert tomllib.loads(raw.decode())==m
            changes[path]=raw
        mf="META-INF/MANIFEST.MF"
        if mf in z.namelist():
            raw=z.read(mf)
            key=f"Implementation-Version: {old}".encode()
            if key in raw:
                assert raw.count(key)==1
                changes[mf]=raw.replace(key,f"Implementation-Version: {version}".encode())
        offsets = {i.filename:i.header_offset for i in z.infolist()}
        with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as dst:
            for info in z.infolist():
                if info.filename!=CPU+".class":
                    # ZipFile.writestr mutates ZipInfo, including its source header offset.
                    data = changes[info.filename] if info.filename in changes else z.read(info)
                    dst.writestr(copy(info), data)
            for n,data in classes[java].items():
                dst.writestr(n,data)
        assert offsets == {i.filename:i.header_offset for i in z.infolist()}, "Source ZIP offsets mutated"
        assert z.testzip() is None, "Source archive became unreadable"
        with zipfile.ZipFile(out) as dst:
            _,after,actual_version,actual_targets=inspect(dst,loader)
            assert after==m and actual_version==version and actual_targets==targets
            assert set(dst.namelist())==set(z.namelist())|set(classes[java])
            for n in z.namelist():
                if n!=CPU+".class" and n not in changes:
                    assert dst.read(n)==z.read(n),n
            for n,data in classes[java].items():
                assert dst.read(n)==data
            assert b"getProcessCpuLoad" not in dst.read(CPU+".class")
            assert b"getProcessCpuTime" in dst.read(CPU+".class")
            if loader=="forge" and any(v in {"1.20","1.20.1","1.20.2","1.20.3","1.20.4"} for v in targets):
                assert "pack.mcmeta" in dst.namelist()
    # Execute the regression test against the actual replacement classes in the JAR.
    subprocess.run(["java","-cp",str(out)+os.pathsep+str(Path("compiled")/str(java)),"net.pitan76.memoryusagetitle.ClientCpuUsageTest"],check=True)
    print("Validated hotfix",name,targets,flush=True)
    return dict(file=name,loader=loader,targets=targets,java=java,version=version,sha256=sha(out),source=src.name)

def coverage(entries):
    for loader,expected in EXPECTED.items():
        for version in (STABLE,ALPHA):
            targets=[v for e in entries if e["loader"]==loader and e["version"]==version for v in e["targets"]]
            want=set(expected)-({"1.16.1"} if loader=="forge" and version==ALPHA else set())
            assert set(targets)==want and len(targets)==len(want),(loader,version,targets)
    assert len({e["file"] for e in entries})==len(entries)
    assert sum(len(e["targets"]) for e in entries)==197

def build():
    DEST.mkdir(exist_ok=False)
    classes=compile_cpu()
    entries=[]
    for loader in ("neoforge","fabric","forge"):
        for src,targets,java in read_batch(loader+"-cpu",loader):
            if loader=="forge" and "1.20.1" in targets:
                src=ROOT/"forge-resource"/"memory-usage-title-forge-1.20-1.20.4-0.1.4.1-alpha.jar"
            entries.append(patch(src,loader,targets,java,STABLE,classes))
    for loader in ("neoforge","fabric"):
        for src,targets,java in read_batch(loader+"-gui",loader):
            if loader=="neoforge" and targets==["1.21.1"]:
                src=ROOT/"neo-gui-original"/src.name
            entries.append(patch(src,loader,targets,java,ALPHA,classes))
    paths={}
    for p in (ROOT/"forge-gui").rglob("*.jar"):
        assert p.name not in paths
        paths[p.name]=p
    assert set(paths)=={f"memory-usage-title-forge-{v}-0.1.5-alpha.jar" for v in FORGE if v!="1.16.1"}
    for family,(java,versions) in layout.FORGE.items():
        groups={}
        for mc,forge in versions.items():
            if mc=="1.16.1": continue
            src=paths[f"memory-usage-title-forge-{mc}-0.1.5-alpha.jar"]
            with zipfile.ZipFile(src) as z:
                _,m,old,targets=inspect(z,"forge")
                assert targets==[mc] and old=="0.1.5-alpha"
                deps={d["modId"]:d["versionRange"] for d in m["dependencies"]["memoryusagetitle"]}
                assert deps["forge"]==f"[{forge},)"
                groups.setdefault(layout.identity(z),[]).append(mc)
        for group in groups.values():
            label=family if group==list(versions) else "+".join(group)
            entries.append(patch(paths[f"memory-usage-title-forge-{group[0]}-0.1.5-alpha.jar"],"forge",group,java,ALPHA,classes,label,layout.forge_range(versions,group)))
    coverage(entries)
    (DEST/"release-manifest.json").write_text(json.dumps(entries,indent=2)+"\n")
    print(f"{len(entries)} validated hotfix JARs, 99 stable and 98 GUI targets.",flush=True)

def publish():
    entries=json.loads((DEST/"release-manifest.json").read_text())
    coverage(entries)
    assert {e["file"] for e in entries}=={p.name for p in DEST.glob("*.jar")}
    for e in entries:
        p=DEST/e["file"]
        assert sha(p)==e["sha256"]
        with zipfile.ZipFile(p) as z:
            _,_,v,targets=inspect(z,e["loader"])
            assert v==e["version"] and targets==e["targets"]
            assert b"getProcessCpuTime" in z.read(CPU+".class") and b"getProcessCpuLoad" not in z.read(CPU+".class")
            assert CPU+"$Sampler.class" in z.namelist()
    token=os.environ["CURSEFORGE_API_TOKEN"]
    assert token and os.environ["GITHUB_RUN_ATTEMPT"]=="1"
    base="https://minecraft.curseforge.com"
    def get(path):
        with urllib.request.urlopen(urllib.request.Request(base+path,headers={"X-Api-Token":token,"User-Agent":"MemoryUsageTitle-CI"}),timeout=60) as r:
            return json.load(r)
    versions=get("/api/game/versions")
    types=get("/api/game/version-types")
    categories={"1.20":75125,"1.21":77784,"26.1":83806,"26.2":86297}
    def tag(name,cats):
        ids={x["id"] for x in versions if x["name"].casefold()==name.casefold() and x.get("gameVersionTypeID") in cats}
        assert len(ids)==1,(name,ids)
        return ids.pop()
    loadercats={x["gameVersionTypeID"] for x in versions if x["id"]==10150 and x["name"].casefold()=="neoforge"}
    assert len(loadercats)==1
    assert any(x["id"]==9638 and x["name"].casefold()=="client" for x in versions)
    def mc_tag(mc):
        family=".".join(mc.split(".")[:2])
        cats={categories[family]} if family in categories else {x["id"] for x in types if re.fullmatch(r"(?:Minecraft(?: Java(?: Edition)?)?\s+)?"+re.escape(family)+r"(?:\.x)?",x.get("name",""),re.I)}
        return tag(mc,cats)
    prepared=[]
    for e in entries:
        loader=e["loader"]; version=e["version"]; targets=e["targets"]
        tags=[mc_tag(v) for v in targets]+[tag(loader,loadercats),9638]
        assert len(tags)==len(set(tags))
        label=e["file"].removeprefix("memory-usage-title-"+loader+"-").removesuffix("-"+version+".jar")
        loader_name={"neoforge":"NeoForge","fabric":"Fabric","forge":"Forge"}[loader]
        channel="alpha" if version==ALPHA else "release"
        meta={"displayName":f"Memory Usage Title - {loader_name} {label} - {version.removesuffix('-alpha')} {'Alpha' if channel=='alpha' else 'Release'}",
              "gameVersions":tags,"releaseType":channel,"isMarkedForManualRelease":False,"changelogType":"markdown",
              "changelog":f"CPU performance hotfix (GitHub issue #3).\n\n- Replace getProcessCpuLoad() with process CPU time deltas, avoiding the reported expensive Windows CPU query on the render thread.\n- Keep one-second sampling, normalized CPU percentage, and RAM monitoring. First sample or unsupported readings show CPU: N/A.\n- Preserve existing GUI behavior where included, existing resources, and compatible version coverage.\n- Sampler regression tests passed on Windows and Linux with Java 8, 16, 17, 21 and 25. Patched archives retain other compiled classes and resources. In-game verification remains pending.\n- Minecraft: {', '.join(targets)}.\n\nThanks to DarkXFast for the detailed profiling and proposed fix.\n\nOriginal developer: Pitan. Additional maintainer: DraconiaLegends."}
        prepared.append((DEST/e["file"],meta))
        print("Preflight:",e["file"],tags,flush=True)
    for jar,meta in prepared:
        r=subprocess.run(["curl","--silent","--show-error","--fail","--max-time","180","--header","X-Api-Token: "+token,"--form-string","metadata="+json.dumps(meta),"--form",f"file=@{jar}",base+"/api/projects/973764/upload-file"],capture_output=True,text=True)
        if r.returncode: raise SystemExit(f"{jar.name}: upload uncertain; inspect author dashboard before retrying")
        fid=json.loads(r.stdout)["id"]
        assert isinstance(fid,int) and fid>0
        print(f"Uploaded {jar.name}; CurseForge file ID {fid}",flush=True)
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out: out.write(f"- {jar.name}: CurseForge file ID {fid}\n")

if __name__=="__main__":
    assert sys.argv[1:] in (["build"],["publish"])
    (build if sys.argv[1]=="build" else publish)()
