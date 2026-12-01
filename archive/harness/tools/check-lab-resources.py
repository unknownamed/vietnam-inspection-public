"""Read-only lab inventory; credentials remain in memory and never enter output."""

from pathlib import Path
import argparse
import hashlib
import json
import logging
import re
import sys


REMOTE = r'''
import json,os,platform,shutil,subprocess,importlib.metadata,importlib.util
def command(args):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=12)
    if p.returncode: return []
    return [line.strip() for line in p.stdout.splitlines() if line.strip()]
mem={}
for line in open('/proc/meminfo'):
    key,value=line.split(':',1)
    if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'): mem[key]=int(value.split()[0])*1024
gpus=[]
if shutil.which('nvidia-smi'):
    for line in command(['nvidia-smi','--query-gpu=index,uuid,name,memory.total,memory.used,memory.free,utilization.gpu','--format=csv,noheader,nounits']):
        row=[x.strip() for x in line.split(',')]
        if len(row)==7: gpus.append(dict(zip(('index','uuid','name','total_mib','used_mib','free_mib','utilization_percent'),row)))
apps=[]
if shutil.which('nvidia-smi'):
    for line in command(['nvidia-smi','--query-compute-apps=pid,gpu_uuid,used_gpu_memory','--format=csv,noheader,nounits']):
        row=[x.strip() for x in line.split(',')]
        if len(row)!=3 or not row[0].isdigit(): continue
        pid=int(row[0]); proc='/proc/'+str(pid)
        try:
            name=open(proc+'/comm').read().strip().lower()
            category='python' if 'python' in name else 'jupyter' if 'jupyter' in name else 'compute'
            uid=os.stat(proc).st_uid
            start=int(open(proc+'/stat').read().rsplit(')',1)[1].split()[19])
        except (OSError,ValueError): uid=None;start=None;category='compute'
        apps.append({'pid':pid,'uid':uid,'category':category,'start_ticks':start,'gpu_uuid':row[1],'used_mib':row[2]})
busy=[]
for line in command(['ps','-eo','pid=,uid=,pcpu=,rss=,comm=']):
    row=line.split(None,4)
    if len(row)!=5: continue
    try:
        cpu=float(row[2]);rss=int(row[3])*1024
        if cpu>=10 or rss>=1024**3:
            busy.append({'pid':int(row[0]),'uid':int(row[1]),'cpu_percent':cpu,'rss_bytes':rss,'category':'python' if 'python' in row[4].lower() else 'process'})
    except ValueError: pass
controls={'user_bus_exists':os.path.exists('/run/user/'+str(os.getuid())+'/bus'),'session_cgroup':open('/proc/self/cgroup').read().strip(),'current_oom_score_adj':open('/proc/self/oom_score_adj').read().strip()}
packages={}
for name in ('torch','torchvision','numpy','transformers','safetensors'):
    try: packages[name]=importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError: packages[name]=None
print(json.dumps({'connected':True,'read_only':True,'os':platform.system(),'kernel':platform.release(),'own_uid':os.getuid(),'cpu_logical':os.cpu_count(),'load_average':os.getloadavg(),'memory':mem,'gpus':gpus,'gpu_compute_processes':apps,'heavy_processes':sorted(busy,key=lambda x:x['rss_bytes'],reverse=True)[:16],'available_controls':{x:bool(shutil.which(x)) for x in ('srun','sinfo','systemd-run','timeout','nvidia-smi','python3','bwrap')},'cgroup_v2':os.path.isfile('/sys/fs/cgroup/cgroup.controllers'),'resource_control_metadata':controls,'default_python_package_metadata':packages,'compute_started':False,'other_processes_modified':False}))
'''


def credentials(path):
    raw = Path(path).read_bytes()
    content = None
    for encoding in ("utf-8-sig", "utf-16", "cp949"):
        try:
            decoded = raw.decode(encoding)
            if "\x00" not in decoded:
                content = decoded
                break
        except UnicodeError:
            continue
    if content is None:
        raise ValueError("credential_encoding_unsupported")
    host = re.search(r"(?:\d{1,3}\.){3}\d{1,3}", content)
    if host is None:
        raise ValueError("host_field_missing")
    host = host.group()
    match = re.search(re.escape(host) + r"\s*:\s*(\d{1,5})", content)
    port = int(match.group(1)) if match else 22
    secret = user = None
    candidates = []
    for line in content.splitlines():
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        label, value = label.lower().strip(), value.strip()
        if not value or host in value:
            continue
        if any(word in label for word in ("비밀번호", "패스워드", "password", "passwd", "pw")):
            secret = value
        elif any(word in label for word in ("포트", "port")):
            port = int(value)
        elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", value):
            candidates.append(value)
    if len(candidates) == 1:
        user = candidates[0]
    if user is None or secret is None or not 1 <= port <= 65535:
        raise ValueError("credential_fields_ambiguous")
    return host, port, user, secret


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--credentials-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    report = {"connected": False, "read_only": True, "compute_started": False, "other_processes_modified": False}
    client = None
    try:
        import paramiko
        host, port, user, secret = credentials(args.credentials_file)
        client = paramiko.SSHClient()
        client.load_system_host_keys()
        # Existing host-key conflicts are refused. A first observed public key is
        # accepted for this authorized connection in memory; no auth file is saved.
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(host, port=port, username=user, password=secret, look_for_keys=False,
                       allow_agent=False, timeout=12, banner_timeout=12, auth_timeout=12)
        del secret, user, host
        transport = client.get_transport()
        fingerprint = hashlib.sha256(transport.get_remote_server_key().asbytes()).hexdigest()
        stdin, stdout, stderr = client.exec_command("python3 - <<'MNC_READONLY'\n" + REMOTE + "\nMNC_READONLY", timeout=25)
        stdin.close()
        raw = stdout.read(128 * 1024)
        code = stdout.channel.recv_exit_status()
        if code != 0:
            raise RuntimeError("remote_inventory_failed")
        report = json.loads(raw)
        report["server_public_key_sha256"] = fingerprint
        report["first_observed_public_key_not_independently_verified"] = True
    except Exception as error:
        report["error_type"] = type(error).__name__
    finally:
        if client is not None:
            client.close()
        report["ssh_connection_closed"] = True
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["connected"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
