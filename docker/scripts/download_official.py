from pathlib import Path
import subprocess,concurrent.futures,re,tarfile,shutil,json,hashlib
root=Path(__file__).resolve().parents[1]
plan=json.loads((root/"config/download-plan.json").read_text())
records=[]
for name in ("docker-"+plan["version"]+".tgz","docker-rootless-extras-"+plan["version"]+".tgz"):
 url=plan["base_url"]+name
 dest=root/"downloads"/name
 if not dest.exists():
  headers=subprocess.check_output(["curl","-fsSL","--retry","3","--connect-timeout","10","--max-time","40","-r","0-0","-D","-","-o","/dev/null",url],text=True)
  total=int(re.search(r"content-range: bytes \d+-\d+/(\d+)",headers,re.I).group(1))
  chunk=1024*1024
  ranges=[(i,min(i+chunk-1,total-1)) for i in range(0,total,chunk)]
  def fetch(pair):
   start,end=pair
   target=root/"downloads"/(name+".segment-"+str(start))
   if not target.exists() or target.stat().st_size!=end-start+1:
    for attempt in range(6):
     r=subprocess.run(["curl","-fsSL","--connect-timeout","20","--max-time","120","-r",str(start)+"-"+str(end),"-o",str(target),url],capture_output=True)
     if r.returncode==0 and target.stat().st_size==end-start+1: break
    else: raise RuntimeError("failed segment "+str(pair)+" "+r.stderr.decode()[-200:])
   return target
  with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
   paths=list(pool.map(fetch,ranges))
  with dest.open("wb") as out:
   for p in paths:
    with p.open("rb") as src: shutil.copyfileobj(src,out)
  if dest.stat().st_size!=total: raise RuntimeError("size mismatch")
  for p in paths: p.unlink()
 print("downloaded",name,dest.stat().st_size,flush=True)
 with tarfile.open(dest,"r:gz") as archive:
  for member in archive.getmembers():
   if not member.isfile(): continue
   target=root/"bin"/Path(member.name).name
   with archive.extractfile(member) as src,target.open("wb") as out: shutil.copyfileobj(src,out)
   target.chmod(member.mode&0o777)
 records.append({"file":name,"url":url,"bytes":dest.stat().st_size,"sha256":hashlib.sha256(dest.read_bytes()).hexdigest()})
 print("installed",name,flush=True)
(root/"config/installation.json").write_text(json.dumps({"version":plan["version"],"source":"Docker official static stable repository","downloads":records},indent=2)+"\n")
print("binaries",sorted(p.name for p in (root/"bin").iterdir()),flush=True)
