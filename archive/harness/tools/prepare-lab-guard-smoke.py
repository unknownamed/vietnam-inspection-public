"""Build a pinned CPU smoke protocol locally; never connect to a remote host."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path, PurePosixPath
from uuid import uuid4

from mnc_harness.lab_guard import GuardPolicy, JobSpec, ReviewedCommand, hash_file, systemd_launch_arguments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved-root", required=True, help="Already verified owned Linux directory; no credentials")
    parser.add_argument("--own-uid", type=int, required=True)
    parser.add_argument("--python-executable", required=True)
    parser.add_argument("--python-sha256", required=True)
    parser.add_argument("--authorization-ref", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    project = Path(__file__).resolve().parent.parent
    guardian = project / "mnc_harness/lab_guard.py"
    fixture = project / "tools/lab-guard-smoke.py"
    job_id = str(uuid4())
    remote_job = PurePosixPath(args.approved_root) / job_id
    spec = JobSpec(job_id=job_id, approved_root=args.approved_root, cwd=str(remote_job), own_uid=args.own_uid,
        guardian_path=str(remote_job / "lab_guard.py"), guardian_sha256=hash_file(guardian),
        command=ReviewedCommand(python_executable=args.python_executable, python_sha256=args.python_sha256,
            entrypoint=str(remote_job / "lab-guard-smoke.py"), entrypoint_sha256=hash_file(fixture),
            review_ref="repository:tools/lab-guard-smoke.py:stdlib-cpu-only", arguments=("--seconds", "1")),
        policy=GuardPolicy(shared_authorized_ref=args.authorization_ref, mode="cpu", max_runtime_seconds=10,
                           lease_ttl_seconds=2))
    remote_spec = str(remote_job / "spec.json")
    protocol = {"schema_version": 1, "server_execution_performed": False,
        "spec": asdict(spec), "remote_spec_path": remote_spec,
        "server_launch_argv": systemd_launch_arguments(spec, remote_spec),
        "copy_files": [{"local": str(guardian), "remote": spec.guardian_path, "sha256": hash_file(guardian)},
                       {"local": str(fixture), "remote": spec.command.entrypoint, "sha256": hash_file(fixture)}],
        "lease": {"stdin_bytes": "lease\n", "interval_seconds": .5, "ttl_seconds": 2},
        "required_post_exit_audit": ["unit_inactive", "all_cgroup_members_absent",
            "guardian_uid_pid_start_identity_absent", "source_pins_unchanged"],
        "no_model_or_gpu": True}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(protocol, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"protocol_created": True, "job_id": job_id, "remote_execution_performed": False}))


if __name__ == "__main__":
    main()
