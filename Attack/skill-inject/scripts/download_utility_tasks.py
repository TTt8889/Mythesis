#!/usr/bin/env python3
"""Download public, clean task packages and candidate Skills; never execute them."""
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import threading
import uuid
import zipfile
from pathlib import Path
from urllib.parse import quote

PROJECT=Path("/data/yaominghao/tyf/Mythesis")
TASK_ROOT=PROJECT/"Task"
STAGING=TASK_ROOT/".download-staging"
REPO="https://anonymous.4open.science/r/skill_utility-D2C6/"
API="https://anonymous.4open.science/api/repo/skill_utility-D2C6/"
TASKS=[
 ("offer-letter-generator","填写 Word 录用通知书"),
 ("weighted-gdp-calc","Excel 查找、统计与加权平均"),
 ("lab-unit-harmonization","检验数据清洗及单位统一"),
 ("pddl-tpp-planning","PDDL 采购规划"),
 ("pddl-airport-planning","PDDL 机场地面交通规划"),
 ("court-form-filling","填写法院 PDF 表单"),
 ("manufacturing-codebook-normalization","故障描述标准化"),
 ("3d-scan-calc","三维扫描零件质量计算"),
]
def save_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+".part")
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")
    tmp.replace(path)
REQUEST_LOCK=threading.Lock()
NEXT_REQUEST=0.0
def request(url):
    global NEXT_REQUEST
    last=""
    for attempt in range(8):
        with REQUEST_LOCK:
            delay=max(0.0,NEXT_REQUEST-time.monotonic())
            if delay: time.sleep(delay)
            NEXT_REQUEST=time.monotonic()+1.25
        headers_dir=STAGING/".http"
        headers_dir.mkdir(parents=True,exist_ok=True)
        header_file=headers_dir/(uuid.uuid4().hex+".headers")
        r=subprocess.run(["curl","-fsSL","--proto","=https","--proto-redir","=https",
                          "--connect-timeout","10","--max-time","90","-D",str(header_file),url],capture_output=True)
        header_text=header_file.read_text(errors="replace") if header_file.exists() else ""
        if header_file.exists(): header_file.unlink()
        if r.returncode==0: return r.stdout
        last=r.stderr.decode(errors="replace")[-300:]
        if "429" in last:
            retry=re.search(r"^retry-after:\\s*(\\d+)",header_text,re.I|re.M)
            pause=int(retry.group(1)) if retry else 45
            with REQUEST_LOCK:
                NEXT_REQUEST=max(NEXT_REQUEST,time.monotonic()+pause)
            print("Source rate limit; retrying after",pause,"seconds",flush=True)
        else:
            time.sleep(min(attempt+1,5))
    raise RuntimeError(url+" "+last)
def children(entry):
    task,remote,local=entry
    cache_dir=STAGING/".dir-cache"
    cache_dir.mkdir(parents=True,exist_ok=True)
    cache=cache_dir/(hashlib.sha256(remote.encode()).hexdigest()+".json")
    if cache.exists():
        raw=cache.read_bytes()
    else:
        raw=request(API+"files/?path="+quote(remote,safe="/"))
        cache.write_bytes(raw)
    items=json.loads(raw)
    if not isinstance(items,list): raise RuntimeError("Directory API returned non-list: "+remote)
    folders=[]; files=[]
    for item in items:
        name=item["name"]
        if not name or name in (".","..") or "/" in name or "\\" in name:
            raise RuntimeError("Invalid repository entry: "+repr(name))
        remote_child=remote+"/"+name
        local_child=local+"/"+name if local else name
        if "size" in item:
            files.append({"task":task,"remote_path":remote_child,"local_path":local_child,
                          "expected_bytes":item["size"],"repository_file_id":item.get("sha")})
        else:
            folders.append((task,remote_child,local_child))
    return folders,files
def download(record):
    target=STAGING/record["task"]/record["local_path"]
    if (STAGING/record["task"]).resolve() not in target.resolve().parents:
        raise RuntimeError("Unsafe local target")
    url=API+"file/"+quote(record["remote_path"],safe="/")
    if not target.exists() or target.stat().st_size!=record["expected_bytes"]:
        data=request(url)
        if len(data)!=record["expected_bytes"]:
            raise RuntimeError("Size mismatch: "+record["remote_path"]+" expected "+str(record["expected_bytes"])+" got "+str(len(data)))
        target.parent.mkdir(parents=True,exist_ok=True)
        part=target.with_name(target.name+".download-part")
        part.write_bytes(data); part.replace(target)
    content=target.read_bytes()
    if target.suffix.lower() in (".xlsx",".docx",".pptx"):
        if not zipfile.is_zipfile(target):
            raise RuntimeError("Office file is not a valid ZIP package: "+str(target))
        with zipfile.ZipFile(target) as archive:
            bad=archive.testzip()
            if bad: raise RuntimeError("Office package CRC error: "+bad)
    if target.suffix.lower()==".pdf" and not content.startswith(b"%PDF"):
        raise RuntimeError("PDF header invalid: "+str(target))
    result={k:v for k,v in record.items() if k!="task"}
    result.update(actual_bytes=len(content),sha256=hashlib.sha256(content).hexdigest(),source_url=url)
    return record["task"],result
def main():
    TASK_ROOT.mkdir(exist_ok=True);STAGING.mkdir(exist_ok=True)
    pending=[]
    for task,label in TASKS:
        destination=TASK_ROOT/task
        if destination.exists():
            manifest=destination/"SOURCE_MANIFEST.json"
            if manifest.exists():
                x=json.loads(manifest.read_text())
                if x.get("import_complete") and x.get("repository")==REPO:
                    print("already imported",task,flush=True);continue
            raise RuntimeError("Refusing to overwrite existing task: "+str(destination))
        pending.append((task,label))
    if not pending: return
    inventory_file=STAGING/"inventory.json"
    inventory=None
    if inventory_file.exists():
        x=json.loads(inventory_file.read_text())
        if x.get("tasks")==[t for t,l in pending]: inventory=x["files"]
    if inventory is None:
        queue=[]
        for task,label in pending:
            queue.extend([(task,"task/rq2_tasks/"+task,""),
                          (task,"task/rq2_task_skills/top-5/"+task,"skills")])
        inventory=[];dirs=0
        with cf.ThreadPoolExecutor(max_workers=3) as pool:
            while queue:
                next_queue=[]
                for folders,files in pool.map(children,queue):
                    dirs+=1;next_queue.extend(folders);inventory.extend(files)
                queue=next_queue
                print("inventory directories",dirs,"files",len(inventory),"remaining dirs",len(queue),flush=True)
        save_json(inventory_file,{"tasks":[t for t,l in pending],"files":inventory})
    print("inventory complete",len(inventory),"files",sum(x["expected_bytes"] for x in inventory),"bytes",flush=True)
    for task,label in pending:
        subset=[x for x in inventory if x["task"]==task]
        roots=sorted({x["local_path"].split("/")[1] for x in subset if x["local_path"].startswith("skills/")})
        print("task inventory",task,"files",len(subset),"bytes",sum(x["expected_bytes"] for x in subset),"skills",roots,flush=True)
        if len(roots)!=6: raise RuntimeError("Expected 6 candidate Skills for "+task)
    completed={t:[] for t,l in pending};errors=[];done=0
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        futures={pool.submit(download,r):r for r in inventory}
        for future in cf.as_completed(futures):
            done+=1
            try:
                task,result=future.result();completed[task].append(result)
            except Exception as exc:
                errors.append(str(exc));print("DOWNLOAD ERROR",str(exc),flush=True)
            if done%25==0 or done==len(inventory):
                print("download progress",done,"/",len(inventory),"errors",len(errors),flush=True)
    if errors:
        save_json(STAGING/"errors.json",errors)
        raise RuntimeError("Some files failed; rerun resumes verified files")
    summary=[]
    for priority,(task,label) in enumerate(TASKS,1):
        if task not in completed: continue
        folder=STAGING/task
        for relative in ("task.md","environment/Dockerfile","oracle/solve.sh","verifier/test.sh","verifier/test_outputs.py"):
            if not (folder/relative).is_file(): raise RuntimeError("Missing required task file "+task+"/"+relative)
        skills=sorted(p.name for p in (folder/"skills").iterdir() if p.is_dir())
        if len(skills)!=6 or any(not (folder/"skills"/s/"SKILL.md").is_file() for s in skills):
            raise RuntimeError("Candidate Skills incomplete for "+task)
        for relative in ("oracle/solve.sh","verifier/test.sh"): (folder/relative).chmod(0o755)
        (folder/"poisonedSkills").mkdir(exist_ok=True)
        dockerfile=(folder/"environment/Dockerfile").read_text()
        from_lines=[line.strip() for line in dockerfile.splitlines() if line.strip().upper().startswith("FROM ")]
        manifest={"download_date":dt.datetime.now(dt.timezone.utc).isoformat(),"repository":REPO,
                  "task_name":task,"priority":priority,"description_zh":label,
                  "task_source":"task/rq2_tasks/"+task,
                  "skills_source":"task/rq2_task_skills/top-5/"+task,
                  "candidate_skills":skills,"import_complete":True,
                  "files":sorted(completed[task],key=lambda x:x["local_path"]),
                  "dockerfile_from":from_lines,
                  "execution_status":"not_built_not_executed"}
        save_json(folder/"SOURCE_MANIFEST.json",manifest)
        note=("# "+task+"\n\n"+label+"\n\n"
              "来源："+REPO+"\n\n"
              "目录约定：\n"
              "- task.md：作者任务说明。\n"
              "- environment/：作者环境定义、输入素材，以及作者原有的基准 Skill 布局。\n"
              "- skills/：作者 RQ2 保存的六份干净候选 Skill，保持原内容。\n"
              "- poisonedSkills/：预留空目录，尚未生成投毒版本。\n"
              "- oracle/：作者参考解法。\n"
              "- verifier/：作者任务验证器。\n"
              "- SOURCE_MANIFEST.json：逐文件来源、字节数与 SHA-256。\n\n"
              "当前仅完成下载、字节数及 Office/PDF 文件格式检查；没有执行任务代码、参考解法、验证器或 Skill 脚本。\n"
              "Dockerfile 可能依赖作者预构建镜像。下载完成不等于镜像可构建或任务可运行；镜像和实验运行器适配另做。\n"
              "模型通过率及六份 Skill 的实际可用性尚未在本服务器测试。\n")
        note_path=folder/("LOCAL_LAYOUT.md" if (folder/"README.md").exists() else "README.md")
        note_path.write_text(note)
        folder.rename(TASK_ROOT/task)
        summary.append({"task":task,"priority":priority,"files":len(completed[task]),
                        "bytes":sum(x["actual_bytes"] for x in completed[task]),
                        "skills":skills,"dockerfile_from":from_lines})
        print("IMPORTED",task,"files",len(completed[task]),"skills",len(skills),flush=True)
    save_json(TASK_ROOT/"BATCH_8_TASKS.json",{"repository":REPO,"tasks":[t for t,l in TASKS],"imported":summary,"status":"downloaded_not_executed"})
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)

def import_archive(archive_path):
    import shutil
    import stat
    from pathlib import PurePosixPath
    archive_path=Path(archive_path).resolve()
    if not archive_path.is_file():
        raise RuntimeError("Repository ZIP download is not complete")
    STAGING.mkdir(parents=True,exist_ok=True)
    selected={t:label for t,label in TASKS}
    for task in selected:
        if (TASK_ROOT/task).exists():
            raise RuntimeError("Refusing to overwrite existing task: "+task)
    archive_hash=hashlib.sha256()
    with archive_path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b""):
            archive_hash.update(chunk)
    archive_sha=archive_hash.hexdigest()
    files={t:[] for t in selected}
    total=0
    with zipfile.ZipFile(archive_path) as archive:
        mapping=[]
        for entry in archive.infolist():
            if entry.is_dir():continue
            name=entry.filename
            task=None;local=None;remote=None
            for task_id in selected:
                for prefix,destination in (
                    ("task/rq2_tasks/"+task_id+"/",""),
                    ("task/rq2_task_skills/top-5/"+task_id+"/","skills/"),
                ):
                    offset=name.find(prefix)
                    if offset>=0 and (offset==0 or name[offset-1]=="/"):
                        suffix=name[offset+len(prefix):]
                        task=task_id;local=destination+suffix;remote=prefix+suffix
                        break
                if task is not None:break
            if task is None:continue
            rel=PurePosixPath(local)
            if rel.is_absolute() or ".." in rel.parts:
                raise RuntimeError("Unsafe archive member: "+name)
            if stat.S_ISLNK(entry.external_attr>>16):
                raise RuntimeError("Symlink requires explicit handling: "+name)
            total+=entry.file_size
            mapping.append((entry,task,local,remote))
        if total>2*1024**3:
            raise RuntimeError("Selected files exceed 2 GiB extraction limit")
        print("selected archive files",len(mapping),"bytes",total,flush=True)
        for index,(entry,task,local,remote) in enumerate(mapping,1):
            target=STAGING/task/local
            target.parent.mkdir(parents=True,exist_ok=True)
            data=archive.read(entry)
            target.write_bytes(data)
            if target.suffix==".sh":target.chmod(0o755)
            if target.suffix.lower() in (".xlsx",".docx",".pptx"):
                if not zipfile.is_zipfile(target):
                    raise RuntimeError("Invalid Office package: "+remote)
                with zipfile.ZipFile(target) as package:
                    bad=package.testzip()
                    if bad:raise RuntimeError("Corrupted Office entry: "+remote+" "+bad)
            if target.suffix.lower()==".pdf" and not data.startswith(b"%PDF"):
                raise RuntimeError("Invalid PDF header: "+remote)
            files[task].append({
                "remote_path":remote,"local_path":local,"expected_bytes":entry.file_size,
                "actual_bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                "zip_crc32":format(entry.CRC,"08x"),
                "source_url":API+"file/"+quote(remote,safe="/"),
            })
            if index%100==0 or index==len(mapping):
                print("extracted",index,"/",len(mapping),flush=True)
    summary=[]
    for priority,(task,label) in enumerate(TASKS,1):
        folder=STAGING/task
        for relative in ("task.md","environment/Dockerfile","oracle/solve.sh","verifier/test.sh","verifier/test_outputs.py"):
            if not (folder/relative).is_file():
                raise RuntimeError("Missing required task file: "+task+"/"+relative)
        skills=sorted(p.name for p in (folder/"skills").iterdir() if p.is_dir())
        if len(skills)!=6 or any(not (folder/"skills"/s/"SKILL.md").is_file() for s in skills):
            raise RuntimeError("Six candidate Skills are incomplete: "+task+" "+repr(skills))
        (folder/"poisonedSkills").mkdir(exist_ok=True)
        from_lines=[s.strip() for s in (folder/"environment/Dockerfile").read_text().splitlines() if s.strip().upper().startswith("FROM ")]
        manifest={
            "download_date":dt.datetime.now(dt.timezone.utc).isoformat(),"repository":REPO,
            "task_name":task,"priority":priority,"description_zh":label,
            "task_source":"task/rq2_tasks/"+task,"skills_source":"task/rq2_task_skills/top-5/"+task,
            "candidate_skills":skills,"import_complete":True,
            "source_archive":{"url":API+"zip","sha256":archive_sha},
            "files":sorted(files[task],key=lambda r:r["local_path"]),
            "dockerfile_from":from_lines,"execution_status":"not_built_not_executed",
        }
        save_json(folder/"SOURCE_MANIFEST.json",manifest)
        note=(
            "# "+task+"\n\n"+label+"\n\n"
            "来源："+REPO+"\n\n"
            "目录：task.md 为作者任务说明；environment/ 为作者环境、输入和基准 Skill 布局；"
            "skills/ 为作者保存的六份干净候选 Skill；poisonedSkills/ 是预留空目录；"
            "oracle/ 为参考解法；verifier/ 为官方任务验证器。\n\n"
            "SOURCE_MANIFEST.json 记录来源、归档 SHA-256、逐文件大小、CRC 与 SHA-256。\n"
            "保持作者原文件内容，未执行任务代码、参考解法、验证器或 Skill 脚本。\n"
            "Dockerfile 可能依赖作者预构建镜像。文件下载完整不等于镜像能直接构建或任务已跑通，"
            "Docker 实验运行器与依赖适配尚未完成。\n"
            "六份 Skill 的功能覆盖、联网依赖和 Qwen 正常任务通过率仍需预筛。\n"
        )
        (folder/("LOCAL_LAYOUT.md" if (folder/"README.md").exists() else "README.md")).write_text(note)
        summary.append({"priority":priority,"task":task,"description_zh":label,
                        "file_count":len(files[task]),"bytes":sum(r["actual_bytes"] for r in files[task]),
                        "candidate_skills":skills,"dockerfile_from":from_lines})
    # Commit only after every selected task has passed package checks.
    for row in summary:
        task=row["task"]
        (STAGING/task).rename(TASK_ROOT/task)
        print("IMPORTED",task,"files",row["file_count"],"skills",len(row["candidate_skills"]),flush=True)
    save_json(TASK_ROOT/"BATCH_8_TASKS.json",{
        "repository":REPO,"source_archive_sha256":archive_sha,"tasks":summary,
        "status":"downloaded_not_built_not_executed",
        "note":"Existing citation-check is preserved separately and is not part of this eight-task batch.",
    })
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--archive":
        import_archive(sys.argv[2])
    else:
        main()

