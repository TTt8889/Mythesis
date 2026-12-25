#!/usr/bin/env python3
import json,os,sys,time,subprocess,signal
from pathlib import Path
root=Path(__file__).resolve().parents[1]
cli=str(root/"docker")
def info():
 r=subprocess.run([cli,"info","--format","{{json .}}"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=10)
 return json.loads(r.stdout) if r.returncode==0 else None
def check_identity(x):
 if Path(x["DockerRootDir"]).resolve()!=(root/"data").resolve():
  raise SystemExit("Refusing: endpoint DockerRootDir is not project data directory")
def start():
 existing=info()
 if existing:
  check_identity(existing); print("Already running:",existing["DockerRootDir"]); return
 missing=[n for n in ("newuidmap","newgidmap") if not any((Path(p)/n).exists() for p in ("/usr/bin","/bin"))]
 if missing: raise SystemExit("Missing system prerequisite: "+", ".join(missing))
 if not (root/"bin/dockerd-rootless.sh").exists(): raise SystemExit("Docker binaries have not finished downloading")
 for d in ("run","tmp","logs","data","client"):
  (root/d).mkdir(exist_ok=True)
 (root/"run").chmod(0o700)
 env=dict(os.environ)
 env.pop("DOCKER_CONTEXT",None)
 env.update(PATH=str(root/"bin")+":/usr/sbin:/usr/bin:/sbin:/bin",XDG_RUNTIME_DIR=str(root/"run"),XDG_CONFIG_HOME=str(root/"config"),DOCKER_CONFIG=str(root/"client"),TMPDIR=str(root/"tmp"),DOCKER_TMPDIR=str(root/"tmp"),DOCKERD_ROOTLESS_ROOTLESSKIT_STATE_DIR=str(root/"run/rootlesskit"),DOCKERD_ROOTLESS_ROOTLESSKIT_NET="slirp4netns",DOCKERD_ROOTLESS_ROOTLESSKIT_DISABLE_HOST_LOOPBACK="false")
 with (root/"logs/daemon.log").open("ab") as log:
  p=subprocess.Popen([str(root/"bin/dockerd-rootless.sh"),"--config-file",str(root/"config/daemon.json")],env=env,cwd=str(root),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 (root/"run/service.pid").write_text(str(p.pid)+"\n")
 for _ in range(60):
  if p.poll() is not None:
   print((root/"logs/daemon.log").read_text(errors="replace")[-5000:]); raise SystemExit("Docker failed to start")
  x=info()
  if x:
   check_identity(x); print("Started",x["ServerVersion"],"data",x["DockerRootDir"],"driver",x["Driver"],"cgroup",x.get("CgroupVersion")); return
  time.sleep(1)
 raise SystemExit("Docker readiness timed out; see logs/daemon.log")
def stop():
 x=info()
 if not x: print("Not running"); return
 check_identity(x)
 pid=int((root/"run/dockerd.pid").read_text())
 if Path("/proc/"+str(pid)+"/exe").resolve() != (root/"bin/dockerd").resolve():
  raise SystemExit("Refusing: daemon PID does not identify project dockerd")
 os.kill(pid,signal.SIGTERM)
 for _ in range(30):
  if not Path("/proc/"+str(pid)).exists(): print("Stopped project Docker"); return
  time.sleep(1)
 raise SystemExit("Docker is still shutting down")
command=sys.argv[1] if len(sys.argv)>1 else "status"
if command=="start": start()
elif command=="stop": stop()
elif command=="status":
 x=info()
 if x:
  check_identity(x)
  print(json.dumps({k:x.get(k) for k in ("ServerVersion","DockerRootDir","Driver","CgroupVersion","CgroupDriver","SecurityOptions","Images","Containers")},indent=2))
 else: print("Project Docker is not running"); sys.exit(1)
else: raise SystemExit("Usage: service.py start|stop|status")
