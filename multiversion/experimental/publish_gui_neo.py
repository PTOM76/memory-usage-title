#!/usr/bin/env python3
"""Publish exact validated GUI artifacts, preserving prior Alpha and Release files."""
import hashlib,json,os,re,subprocess,sys,urllib.request,zipfile
from pathlib import Path
import gui_bundles as b

root=Path(sys.argv[1])
manifest=json.loads((root/"release-manifest.json").read_text())
assert len(manifest)==len({e["file"] for e in manifest})
assert {e["file"] for e in manifest}=={p.name for p in root.glob("*.jar")}
covered=[v for e in manifest for v in e["minecraft"]]
assert sorted(covered)==sorted(b.TARGETS) and len(covered)==len(set(covered))
for e in manifest:
    jar=root/e["file"]
    assert hashlib.sha256(jar.read_bytes()).hexdigest()==e["sha256"]
    assert e["neoforge_range"]==b.neo_range(e["minecraft"])
    with zipfile.ZipFile(jar) as z:
        b.verify(z,e["minecraft"],e["neoforge_range"])
token=os.environ.get("CURSEFORGE_API_TOKEN")
if not token: raise SystemExit("Missing CurseForge token")
base="https://minecraft.curseforge.com"
def get(path):
    with urllib.request.urlopen(urllib.request.Request(base+path,headers={"X-Api-Token":token}),timeout=60) as r: return json.load(r)
versions=get("/api/game/versions")
types=get("/api/game/version-types")
assert any(x["id"]==10150 and x["name"].casefold()=="neoforge" for x in versions)
assert any(x["id"]==9638 and x["name"].casefold()=="client" for x in versions)
categories={"1.20":75125,"1.21":77784,"26.1":83806,"26.2":86297}
def tag(mc):
    family=".".join(mc.split(".")[:2])
    cats={categories[family]} if family in categories else {x["id"] for x in types if re.fullmatch(r"(?:Minecraft(?: Java(?: Edition)?)?\s+)?"+re.escape(family)+r"(?:\.x)?",x.get("name",""),re.I)}
    ids={x["id"] for x in versions if x["name"]==mc and x.get("gameVersionTypeID") in cats}
    assert len(ids)==1,(mc,ids)
    return ids.pop()
prepared=[]
for e in manifest:
    targets=e["minecraft"]
    if targets==["1.21.1"]:
        print("Skipping existing 1.21.1 Alpha (CurseForge 10600339)",flush=True)
        continue
    label=e["file"].removeprefix("memory-usage-title-neoforge-").removesuffix("-0.1.5-alpha.jar")
    tags=[tag(v) for v in targets]+[10150,9638]
    assert len(tags)==len(set(tags))
    meta={"displayName":f"Memory Usage Title - NeoForge {label} - 0.1.5 Alpha","gameVersions":tags,"releaseType":"alpha","isMarkedForManualRelease":False,"changelogType":"markdown","changelog":f"Client GUI 0.1.5 Alpha — Minecraft {', '.join(targets)}.\n\n- Open Options > Memory Usage Title.\n- Independently enable or disable your own RAM and CPU display; both on by default.\n- Local settings persist between sessions. All server and advanced controls are disabled and marked Coming soon.\n- No new dependencies, keybinds, commands or networking.\n- Exact-version compilation and archive validation passed; in-game testing is pending.\n\nOriginal developer: Pitan. Additional maintainer: DraconiaLegends."}
    prepared.append((root/e["file"],meta))
assert prepared and os.environ.get("GITHUB_RUN_ATTEMPT")=="1"
for jar,meta in prepared:
    r=subprocess.run(["curl","--silent","--show-error","--fail","--max-time","180","--header","X-Api-Token: "+token,"--form-string","metadata="+json.dumps(meta),"--form",f"file=@{jar}",base+"/api/projects/973764/upload-file"],capture_output=True,text=True)
    if r.returncode: raise SystemExit(f"{jar.name}: upload unconfirmed; inspect Author Console before retrying")
    fid=json.loads(r.stdout)["id"]
    assert isinstance(fid,int) and fid>0
    print(f"Uploaded {jar.name}; CurseForge file ID {fid}",flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out: out.write(f"- {jar.name}: CurseForge file ID {fid}\n")
