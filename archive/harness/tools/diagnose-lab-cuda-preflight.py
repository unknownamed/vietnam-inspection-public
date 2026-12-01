"""Fixed read-only diagnostics for the first CUDA metadata failure; no launch."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
JOB = "00000000-0000-4000-8000-a53a74c8ae06"
SOURCE_SHA = "4fdd857ae3d5493a4b319a015f78866e8e1237951a07b4d1a3e9f8b9e7ae7f13"


def main():
    source = PROJECT / "qa-output/lab-cuda-smoke" / (JOB + "-source/run-lab-cuda-smoke.py")
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("reviewed_client_snapshot_changed")
    loader = importlib.util.spec_from_file_location("reviewed_failed_cuda_client", source)
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    module.PROJECT = PROJECT
    module.QA = PROJECT / "qa-output/lab-cuda-smoke"
    parent = module.load_preparation_success()
    evidence = module.installer_evidence(parent, module.read_json(PROJECT / "requirements/model-runtime-lab.lock.json"))
    finalizer = module.finalizer_evidence(module.read_json(PROJECT / "qa-output/lab-guard/runtime-permissions-finalization.json"))
    cwd = module.ROOT + "/" + JOB
    constants = {"guard_path": cwd + "/lab_guard.py", "guard_sha256": module.GUARD_SHA,
        "runtime": module.RUNTIME, "evidence": evidence, "finalizer": finalizer,
        "lock_sha256": module.LOCK_SHA, "input_sha256": module.INPUT_SHA,
        "installer_sha256": module.INSTALLER_SHA, "python_sha256": module.PYTHON_SHA,
        "pins": [[cwd + "/lab_guard.py", module.GUARD_SHA], [cwd + "/lab-cuda-smoke.py", module.SMOKE_SHA],
                 [module.PYTHON, module.PYTHON_SHA], *evidence["preparation_pins"]]}

    def wrapped(script):
        return "source=" + repr(script) + r'''
import contextlib,io,json,re,traceback
capture=io.StringIO()
try:
 with contextlib.redirect_stdout(capture):exec(compile(source,'reviewed_fixed_probe','exec'))
 value=json.loads(capture.getvalue())
 print(json.dumps({'ok':True,'value':value}))
except Exception as error:
 message=str(error)
 print(json.dumps({'ok':False,'error_type':type(error).__name__,
  'code':message if re.fullmatch('[a-z][a-z0-9_]{2,95}',message) else None,
  'lines':[frame.lineno for frame in traceback.extract_tb(error.__traceback__)]}))
'''
    client = module.connect()
    try:
        setup = module.remote_json(client, wrapped(module.SETUP))
        with client.open_sftp() as sftp:
            try:
                info = sftp.lstat(cwd)
                staged = {"exists": True, "uid": info.st_uid, "mode": oct(info.st_mode & 0o777)}
            except FileNotFoundError:
                staged = {"exists": False}
        result = {"read_only": True, "job_id": JOB, "setup": setup, "staged_directory": staged,
                  "gpu_job_launched": False, "model_loaded": False}
        if setup.get("ok") and staged.get("exists"):
            result["preflight"] = module.remote_json(client, wrapped(module.PREFLIGHT), constants)
        path = PROJECT / "qa-output/lab-cuda-smoke" / (JOB + "-diagnostics.json")
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"setup_ok": setup.get("ok"), "directory": staged,
                          "preflight": {key: result.get("preflight", {}).get(key) for key in ("ok", "error_type", "code", "lines")}}))
    finally:
        client.close()


if __name__ == "__main__":
    main()
