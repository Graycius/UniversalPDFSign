#!/usr/bin/env python3
"""One-time, resumable import of only Universal PDF Sign history and releases."""
import base64, hashlib, json, os, re, subprocess, sys, tempfile, time
from urllib.parse import quote
from pathlib import Path

SOURCE="Graycius/IPTM"
TARGET="Graycius/UniversalPDFSign"
FIRST="b76a7e7ad31e4f043020e67f98f112646b921c55"
LAST="e983fd15dac2f99db9825f6782eb48aaf51e1d07"
PREFIX="universal-pdf-sign-"
BRANCH="history/universal-pdf-sign"
ROOTS=set(".gitattributes .gitignore README.md app.py bridge_client.py card_detection.py dependency_paths.py dll_guard.py driver_manager.py eu_trust.py historical_validation.py middleware.py middleware_discovery.py operation_flow.py pdf_engine.py preview.py raw_bridge.py requirements.txt runtime_guard.py scroll_ui.py ui_shell.py windows_store.py worker.py".split())
ENV=dict(os.environ,GIT_LFS_SKIP_SMUDGE="1",GIT_TERMINAL_PROMPT="0",GH_PROMPT_DISABLED="1")
def call(*args,cwd=None,env=None,check=True,capture=False,input_text=None):
    return subprocess.run(list(args),cwd=cwd,env=env or ENV,check=check,
                          text=True,input=input_text,capture_output=capture)
def out(*args,cwd=None,env=None):
    return call(*args,cwd=cwd,env=env,capture=True).stdout.strip()
def pages(endpoint):
    return [x for page in json.loads(out("gh","api","--paginate","--slurp",endpoint)) for x in page]
def git(cwd,*args):
    return out("git",*args,cwd=cwd)
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def get_asset(repo,asset,path):
    with path.open("wb") as stream:
        subprocess.run(["gh","api","-H","Accept: application/octet-stream",
                        "repos/"+repo+"/releases/assets/"+str(asset["id"])],
                       env=ENV,stdout=stream,check=True)
    if path.stat().st_size!=asset["size"]: raise RuntimeError("Asset size mismatch: "+asset["name"])
    digest=sha(path)
    if asset.get("digest") and asset["digest"]!="sha256:"+digest:
        raise RuntimeError("Asset API digest mismatch: "+asset["name"])
    return digest
def assets_by_name(items):
    result={}
    for a in items:
        n=a["name"]
        if not n or n in (".","..") or "/" in n or "\\" in n or ":" in n or n in result:
            raise RuntimeError("Unsafe or duplicate asset name")
        result[n]=a
    return result
def release_by_id(repo,release_id):
    return json.loads(out("gh","api","repos/"+repo+"/releases/"+str(release_id)))
def find_release(repo,tag):
    rows=[r for r in pages("repos/"+repo+"/releases?per_page=100") if r["tag_name"]==tag]
    if len(rows)>1: raise RuntimeError("Duplicate release: "+tag)
    return rows[0] if rows else None
def check_paths(cwd,commit):
    paths=git(cwd,"ls-tree","-r","--name-only",commit).splitlines()
    if not {"app.py","middleware.py","README.md"}.issubset(paths):
        raise RuntimeError("Not a PDF Sign tree: "+commit)
    for p in paths:
        if p in ROOTS or re.fullmatch(r"AUDIT-[0-9.]+\.md",p) or p.startswith(("build/","tests/",".github/workflows/")): continue
        raise RuntimeError("Unexpected path in historical tree: "+p)
def hydrate_lfs(cwd,commits):
    pointers={}
    visited=set()
    for commit in commits:
        for line in git(cwd,"ls-tree","-r","-l",commit).splitlines():
            meta,name=line.split("\t",1)
            mode,typ,blob,size=meta.split()
            if typ!="blob" or int(size)>512 or blob in visited: continue
            visited.add(blob)
            data=git(cwd,"cat-file","-p",blob)
            if not data.startswith("version https://git-lfs.github.com/spec/v1\n"): continue
            match=re.search(r"^oid sha256:([a-f0-9]{64})$",data,re.M)
            length=re.search(r"^size ([0-9]+)$",data,re.M)
            if not match or not length: raise RuntimeError("Invalid LFS pointer: "+name)
            oid=match.group(1); size=int(length.group(1))
            pointers[oid]=(Path(name).name,size)
    releases=[r for r in pages("repos/"+SOURCE+"/releases?per_page=100") if r["tag_name"].startswith(PREFIX)]
    objects=Path(git(cwd,"rev-parse","--absolute-git-dir"))/"lfs"/"objects"
    missing=[]
    for oid,(name,size) in pointers.items():
        dest=objects/oid[:2]/oid[2:4]/oid
        if dest.is_file() and dest.stat().st_size==size and sha(dest)==oid: continue
        candidates=[a for r in releases for a in r["assets"] if a["name"]==name and a["size"]==size and (not a.get("digest") or a["digest"]=="sha256:"+oid)]
        dest.parent.mkdir(parents=True,exist_ok=True)
        for a in candidates:
            tmp=dest.with_suffix(".tmp")
            try:
                if get_asset(SOURCE,a,tmp)==oid:
                    os.replace(tmp,dest); break
            finally:
                tmp.unlink(missing_ok=True)
        if not dest.is_file(): missing.append((oid,size))
    if missing:
        # Official source LFS for any object not also available as a release asset.
        call("git","lfs","fetch","--all","origin","refs/heads/"+BRANCH,cwd=cwd)
    for oid,(name,size) in pointers.items():
        p=objects/oid[:2]/oid[2:4]/oid
        if not p.is_file() or p.stat().st_size!=size or sha(p)!=oid:
            raise RuntimeError("Missing or corrupt LFS object: "+name)
    print("Verified LFS objects:",len(pointers),flush=True)

def archive_workflow_tree(cwd,old):
    # GITHUB_TOKEN cannot introduce historical executable workflow files.
    # Preserve their exact blobs and modes as inert documents, not active workflows.
    original=git(cwd,"ls-tree","-r","--full-tree",old).splitlines()
    mapped=[]
    seen=set()
    for line in original:
        meta,path=line.split("\t",1)
        mode,kind,blob=meta.split()
        if kind!="blob" or mode not in ("100644","100755"):
            raise RuntimeError("Unexpected historical file mode: "+path)
        if path.startswith(".github/workflows/"):
            path="docs/archive/workflows/"+path.removeprefix(".github/workflows/")
        if path in seen: raise RuntimeError("Historical archive path collision: "+path)
        seen.add(path); mapped.append((path,mode,blob))
    with tempfile.TemporaryDirectory(prefix="pdfsign-index-") as tmp:
        env=dict(ENV,GIT_INDEX_FILE=str(Path(tmp)/"index"))
        call("git","read-tree","--empty",cwd=cwd,env=env)
        payload="".join(f"{mode} {blob}\t{path}\n" for path,mode,blob in mapped)
        call("git","update-index","--index-info",cwd=cwd,env=env,input_text=payload)
        tree=out("git","write-tree",cwd=cwd,env=env)
    actual=git(cwd,"ls-tree","-r","--full-tree",tree).splitlines()
    if set(actual)!={f"{mode} blob {blob}\t{path}" for path,mode,blob in mapped}:
        raise RuntimeError("Archived tree differs beyond workflow relocation")
    return tree

def history(cwd):
    call("git","clone","--depth=36","--no-checkout","--single-branch","--no-tags",
         "--branch","universal-pdf-sign","https://github.com/"+SOURCE+".git",str(cwd))
    git(cwd,"config","credential.helper","")
    git(cwd,"config","--add","credential.helper","!gh auth git-credential")
    git(cwd,"lfs","install","--local")
    git(cwd,"remote","add","target","https://github.com/"+TARGET+".git")
    if git(cwd,"rev-parse","origin/universal-pdf-sign")!=LAST:
        raise RuntimeError("Source branch changed since verified snapshot")
    old_parent=git(cwd,"rev-parse",FIRST+"^")
    commits=git(cwd,"rev-list","--reverse","--ancestry-path",old_parent+".."+LAST).splitlines()
    if not commits or commits[0]!=FIRST or commits[-1]!=LAST:
        raise RuntimeError("Unexpected history boundary")
    mapping={}
    previous=None
    for old in commits:
        if git(cwd,"show","-s","--format=%P",old)!=old_parent:
            raise RuntimeError("Non-linear history requires separate review")
        check_paths(cwd,old)
        tree=archive_workflow_tree(cwd,old)
        meta=git(cwd,"show","-s","--format=%an%x00%ae%x00%aI%x00%cn%x00%ce%x00%cI",old).split("\0")
        if len(meta)!=6: raise RuntimeError("Invalid commit metadata")
        keys=("GIT_AUTHOR_NAME","GIT_AUTHOR_EMAIL","GIT_AUTHOR_DATE","GIT_COMMITTER_NAME","GIT_COMMITTER_EMAIL","GIT_COMMITTER_DATE")
        env=dict(ENV,**dict(zip(keys,meta)))
        msg=call("git","show","-s","--format=%B",old,cwd=cwd,capture=True).stdout
        args=["git","-c","commit.gpgsign=false","commit-tree",tree]
        if previous: args+=["-p",previous]
        new=call(*args,cwd=cwd,env=env,capture=True,input_text=msg).stdout.strip()
        if git(cwd,"show","-s","--format=%T",new)!=tree:
            raise RuntimeError("Rewritten tree differs")
        mapping[old]=new
        previous=new
        old_parent=old
    if len(git(cwd,"rev-list",previous).splitlines())!=len(commits):
        raise RuntimeError("Unexpected ancestors in rewritten history")
    git(cwd,"update-ref","refs/heads/"+BRANCH,previous)
    tags={}
    for line in git(cwd,"ls-remote","--tags","--refs","origin","refs/tags/"+PREFIX+"*").splitlines():
        _,ref=line.split("\t")
        tag=ref.removeprefix("refs/tags/")
        if not re.fullmatch(r"universal-pdf-sign-v[0-9]+(?:\.[0-9]+)+",tag):
            raise RuntimeError("Unexpected historical tag: "+tag)
        tmpref="refs/original-pdf-tags/"+tag
        git(cwd,"fetch","--depth=1","--no-tags","origin",ref+":"+tmpref)
        old=git(cwd,"rev-parse",tmpref+"^{commit}")
        if old not in mapping: raise RuntimeError("Tag outside PDF Sign history: "+tag)
        new=mapping[old]
        git(cwd,"update-ref",ref,new)
        tags[tag]={"original":old,"migrated":new}
    # All selected trees are materialised (no promisor/partial clone).
    # Resolve pointers from verified original release assets, not unrelated IPTM history.
    info={"source_head":LAST,"first_project_commit":FIRST,"history_head":previous,"commits":mapping,"tags":tags}
    report=Path("migration-report")
    report.mkdir(exist_ok=True)
    (report/"history-map.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
    hydrate_lfs(cwd,list(mapping.values()))
    call("git","lfs","push","--all","target","refs/heads/"+BRANCH,cwd=cwd)
    specs=["refs/heads/"+BRANCH+":refs/heads/"+BRANCH]+["refs/tags/"+t+":refs/tags/"+t for t in tags]
    call("git","push","--atomic","target",*specs,cwd=cwd)
    for ref,expected in [("refs/heads/"+BRANCH,previous)]+[("refs/tags/"+t,v["migrated"]) for t,v in tags.items()]:
        if git(cwd,"ls-remote","--refs","target",ref).split("\t")[0]!=expected:
            raise RuntimeError("Remote ref mismatch: "+ref)
    return {"source_head":LAST,"first_project_commit":FIRST,"history_head":previous,"commits":mapping,"tags":tags}
def copy_release(r,work,tags):
    tag=r["tag_name"]
    if tag not in tags: raise RuntimeError("Missing mapped tag: "+tag)
    src=assets_by_name(r["assets"])
    folder=work/tag
    folder.mkdir()
    manifest={name:get_asset(SOURCE,a,folder/name) for name,a in src.items()}
    for n in src:
        if n.endswith(".sha256") and n[:-7] in manifest:
            expected=(folder/n).read_text(encoding="utf-8-sig").split()[0].lower()
            if expected!=manifest[n[:-7]]: raise RuntimeError("Original checksum mismatch: "+n)
    dst=find_release(TARGET,tag)
    if dst is None:
        body=(r.get("body") or "")+"\n\nOriginal release: "+r["html_url"]+"\nOriginal publication: "+str(r.get("published_at"))+"\nOriginal commit: "+tags[tag]["original"]+"\n"
        payload={"tag_name":tag,"name":r.get("name") or tag,"body":body,
                 "draft":True,"prerelease":r["prerelease"],"make_latest":"false"}
        response=call("gh","api","-X","POST","repos/"+TARGET+"/releases","--input","-",capture=True,input_text=json.dumps(payload))
        dst=json.loads(response.stdout)
        if dst.get("tag_name")!=tag: raise RuntimeError("Draft tag mismatch")
    if dst is None: raise RuntimeError("New draft not found")
    existing=assets_by_name(dst["assets"])
    if set(existing)-set(src): raise RuntimeError("Destination has unrelated assets: "+tag)
    missing=set(src)-set(existing)
    if missing and not dst["draft"]: raise RuntimeError("Published destination release is incomplete")
    release_id=dst["id"]
    for n in sorted(missing):
        endpoint="https://uploads.github.com/repos/"+TARGET+"/releases/"+str(release_id)+"/assets?name="+quote(n,safe="")
        call("gh","api","-X","POST","-H","Content-Type: application/octet-stream",endpoint,"--input",str(folder/n))
    dst=release_by_id(TARGET,release_id)
    remote=assets_by_name(dst["assets"])
    if set(remote)!=set(src): raise RuntimeError("Release asset names differ")
    for n,a in remote.items():
        if a["size"]!=src[n]["size"]: raise RuntimeError("Destination size mismatch: "+n)
        if a.get("digest")=="sha256:"+manifest[n]: continue
        if get_asset(TARGET,a,folder/("verified-"+n))!=manifest[n]:
            raise RuntimeError("Destination asset bytes differ: "+n)
    if dst["draft"] and not r["draft"]:
        response=call("gh","api","-X","PATCH","repos/"+TARGET+"/releases/"+str(release_id),"--input","-",capture=True,input_text=json.dumps({"draft":False,"make_latest":"false"}))
        if json.loads(response.stdout).get("draft") is not False: raise RuntimeError("Release not published")
    import shutil
    shutil.rmtree(folder)
    final=release_by_id(TARGET,release_id)
    if final is None or (not r["draft"] and final["draft"]): raise RuntimeError("Destination release not published: "+tag)
    return {"tag":tag,"assets":manifest,"original_url":r["html_url"],"source_release_id":r["id"],"target_release_id":final["id"]}
def main():
    if os.environ.get("GITHUB_REPOSITORY")!=TARGET or os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise RuntimeError("Only run in the new repository's main workflow")
    report=Path("migration-report")
    report.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pdfsign-migrate-") as tmp:
        work=Path(tmp)
        info=history(work/"repo")
        (report/"history-map.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
        releases=[r for r in pages("repos/"+SOURCE+"/releases?per_page=100") if r["tag_name"].startswith(PREFIX)]
        result=[]
        for r in reversed(releases):
            print("Migrating "+r["tag_name"],flush=True)
            result.append(copy_release(r,work,info["tags"]))
            (report/"release-checksums.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        summary={"commits":len(info["commits"]),"tags":len(info["tags"]),"releases":len(result),
                 "assets":sum(len(r["assets"]) for r in result)}
        (report/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
        if len(result)!=14 or summary["assets"]!=64 or len(info["tags"])!=14:
            raise RuntimeError("Unexpected historic inventory; cleanup must not proceed")
        receipt={"schema":1,"verified":True,"source":SOURCE,"target":TARGET,
                 "source_head":LAST,"history_head":info["history_head"],"commits":info["commits"],
                 "tags":info["tags"],"releases":result,"summary":summary,
                 "workflow_relocation":"docs/archive/workflows",
                 "run_id":os.environ.get("GITHUB_RUN_ID")}
        archive=Path("docs/archive")
        archive.mkdir(parents=True,exist_ok=True)
        (archive/"migration-verified.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
        print(json.dumps(summary))
if __name__=="__main__":
    main()
