#!/usr/bin/env python3
"""Upload explicitly selected, verified NeoForge build artifacts to CurseForge."""
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib
import urllib.request
import zipfile
from generate import TARGETS

BASE = "https://minecraft.curseforge.com"
PROJECT = 973764
REQUEST = Path("multiversion/curseforge-release.json")

def get_json(url, headers):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
        return json.load(response)

def main():
    request = json.loads(REQUEST.read_text())
    dry = request["dry_run"]
    assert isinstance(dry, bool), "dry_run must be true or false"
    release = request["release_type"]
    assert release in ("alpha", "beta", "release")
    targets = request["targets"]
    assert isinstance(targets, list) and targets and len(set(targets)) == len(targets)
    assert all(t in TARGETS for t in targets), "Unknown or non-release target"
    version = request["mod_version"]
    assert re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.-]*", version)
    token = os.environ.get("CURSEFORGE_API_TOKEN")
    if not token:
        raise SystemExit("CURSEFORGE_API_TOKEN is missing or inaccessible")
    headers = {"X-Api-Token": token, "User-Agent": "MemoryUsageTitle-CI"}
    versions = get_json(BASE + "/api/game/versions", headers)
    # Version labels are not globally unique. Restrict known categories by ID.
    # Leave unknown ambiguous categories blocked until explicitly verified.
    def version_id(name):
        candidates = [x for x in versions if x["name"].casefold() == name.casefold()]
        if name == "NeoForge":
            candidates = [x for x in candidates if x["id"] == 10150]
        elif name == "Client":
            candidates = [x for x in candidates if x["id"] == 9638]
        elif name.startswith("1.20."):
            candidates = [x for x in candidates if x.get("gameVersionTypeID") == 75125]
        elif name == "1.21" or name.startswith("1.21."):
            candidates = [x for x in candidates if x.get("gameVersionTypeID") == 77784]
        elif name == "26.1" or name.startswith("26.1."):
            candidates = [x for x in candidates if x.get("gameVersionTypeID") == 83806]
        elif name == "26.2" or name.startswith("26.2."):
            candidates = [x for x in candidates if x.get("gameVersionTypeID") == 86297]
        elif name == "26.3" or name.startswith("26.3."):
            # Resolve the Minecraft Java release category from the API itself.
            types = get_json(BASE + "/api/game/version-types", headers)
            category_ids = {t["id"] for t in types if re.fullmatch(r"(?:Minecraft(?: Java(?: Edition)?)?\s+)?26\.3(?:\.x)?", t.get("name", ""), re.I)}
            print("26.3 category candidates:", [(t["id"], t.get("name"), t.get("slug")) for t in types if t["id"] in {x.get("gameVersionTypeID") for x in candidates}])
            candidates = [x for x in candidates if x.get("gameVersionTypeID") in category_ids]
        ids = {x["id"] for x in candidates}
        if len(ids) != 1:
            print("Matching tags:", [(x["id"], x.get("gameVersionTypeID"), x.get("slug")) for x in versions if x["name"].casefold() == name.casefold()])
            raise SystemExit(f"Cannot uniquely resolve CurseForge tag {name}: {len(ids)} matches")
        return ids.pop()
    neo = version_id("NeoForge")
    client = version_id("Client")
    prepared = []
    for mc in targets:
        name = f"memory-usage-title-neoforge-{mc}-{version}"
        jar = Path("release-artifacts") / name / (name + ".jar")
        if not jar.is_file():
            raise SystemExit(f"Missing selected artifact: {jar}")
        with zipfile.ZipFile(jar) as archive:
            assert archive.testzip() is None
            meta_path = next(p for p in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml") if p in archive.namelist())
            meta = tomllib.loads(archive.read(meta_path).decode("utf-8"))
            assert any(m["modId"] == "memoryusagetitle" and m["version"] == version for m in meta["mods"])
            deps = meta["dependencies"]["memoryusagetitle"]
            assert any(d["modId"] == "minecraft" and d["versionRange"] == f"[{mc}]" for d in deps)
            assert any(d["modId"] == "neoforge" for d in deps)
        metadata = {
            "displayName": f"Memory Usage Title - NeoForge {mc} - {version}",
            "gameVersions": [version_id(mc), neo, client],
            "releaseType": release,
            "isMarkedForManualRelease": release != "alpha",
            "changelogType": "markdown",
            "changelog": request["changelog"],
        }
        prepared.append((jar, metadata))
        print(f"Version IDs: {metadata['gameVersions']}")
        print(f"Validated {jar.name}; {release}; manual release={release != 'alpha'}")
    print(f"Preflight passed for {len(prepared)} JARs.")
    if dry:
        print(f"DRY RUN: validated {len(prepared)} selected file(s); no upload performed.")
        return
    if os.environ.get("GITHUB_RUN_ATTEMPT") != "1":
        raise SystemExit("Live re-runs disabled to prevent duplicate uploads; inspect CurseForge first")
    for jar, metadata in prepared:
        # No retry of POST: a timeout may mean the server already accepted the file.
        # Token stays in the runner environment; never print request headers or secrets.
        result = subprocess.run(
            ["curl", "--silent", "--show-error", "--fail", "--max-time", "180",
             "--header", "X-Api-Token: " + token,
             "--form-string", "metadata=" + json.dumps(metadata),
             "--form", f"file=@{jar}",
             f"{BASE}/api/projects/{PROJECT}/upload-file"],
            check=False, capture_output=True, text=True,
        )
        if result.returncode:
            raise SystemExit(f"Upload failed or response uncertain for {jar.name}; check Author Console before retrying")
        file_id = json.loads(result.stdout)["id"]
        print(f"Uploaded {jar.name}; CurseForge file ID {file_id}")
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            out.write(f"- {jar.name}: CurseForge file ID {file_id}\n")

if __name__ == "__main__":
    main()
