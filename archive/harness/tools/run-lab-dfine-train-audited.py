"""Reviewed metadata-only repairs around frozen TRAIN V5; default inert.

The trusted profile SHA must be supplied by the operator/application. Existing
normal-reader-failed attempts remain blocked: this wrapper never rewrites or
reclassifies a historical report, adopts an active job or resets its ledger.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType
from uuid import UUID

PROJECT = Path(__file__).resolve().parent.parent
CORE = PROJECT/'tools/run-lab-dfine-train-v5.py'
CORE_SHA = '1462272b3f213ef49d8da08b855b55b7f66cdc05d66167c274e95395a99f75c5'
AUDITOR = PROJECT/'mnc_harness/dfine_audit_reader.py'
AUDITOR_SHA = 'dd1ad0fc701be932ba60a8ea27c2c5e059602928d48cbd8f757b8cd9469a524a'
DEFAULT_PROFILE = PROJECT/'configs/dfine-training-audited-v1.json'


def module(path, pin, name):
    raw = Path(path).read_bytes()
    if type(pin) is not str or len(pin) != 64 or hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('dfine_audit_reader_reviewed_source_changed')
    value = ModuleType(name);value.__file__ = str(path);sys.modules[name] = value
    exec(compile(raw, str(path), 'exec'), value.__dict__)
    return value


def prepare(profile_path, profile_sha256):
    """Read-only preparation; no reserve, credentials, SSH, model or adoption."""
    auditor = module(AUDITOR, AUDITOR_SHA, '_reviewed_dfine_audit_reader')
    profile = auditor.validate_profile(PROJECT, profile_path, profile_sha256)
    if profile['auditor']['sha256'] != AUDITOR_SHA or profile['core']['sha256'] != CORE_SHA:
        raise ValueError('dfine_audit_reader_executed_source_profile_changed')
    core = module(CORE, CORE_SHA, '_reviewed_dfine_train_v5_audited_core')
    core.load_fit_parent()
    core.POST_AUDIT = auditor.patch_post_audit(core.POST_AUDIT)
    exec(compile(auditor.patched_successor_function(auditor.read_pin(CORE, CORE_SHA)), str(CORE), 'exec'), core.__dict__)
    expected = auditor.report_profile(profile, profile_path, profile_sha256)
    check = lambda: auditor.validate_profile(PROJECT, profile_path, profile_sha256)
    original_save = core.cuda.save_report
    owned = set()

    def save_report(path, value):
        path = Path(path)
        if (path.parent == core.QA and type(value) is dict and value.get('job_id') is not None
                and path.name == value['job_id']+'.json'):
            job = value['job_id']
            if str(UUID(job)) != job or path.name != job+'.json':
                raise ValueError('dfine_audit_reader_owned_report_path_required')
            if job not in owned:
                if path.exists() or value.get('state') != 'created_not_connected':
                    raise ValueError('dfine_audit_reader_historical_report_write_forbidden')
                check();owned.add(job)
            value['audit_reader_profile'] = expected
        return original_save(path, value)

    core.cuda.save_report = save_report
    original_snapshot = core.retain_source_snapshot
    def snapshot(files, folder):
        check()
        return original_snapshot([*files, Path(__file__), AUDITOR, Path(profile_path)], folder)
    core.retain_source_snapshot = snapshot
    original_classify = core.classify_chunk
    def classify(report, spec, evidence):
        check();auditor.validate_report_profile(report, expected)
        return original_classify(report, spec, evidence)
    core.classify_chunk = classify
    original_run = core.run_chunk
    def run_chunk(*args, **kwargs):
        check()
        if kwargs.get('audit_job') is not None:
            raise ValueError('dfine_audit_reader_historical_audit_forbidden')
        return original_run(*args, **kwargs)
    core.run_chunk = run_chunk
    original_ledger = core.RunLedger
    class ProfileLedger(original_ledger):
        def __enter__(self):
            check();super().__enter__()
            try:
                if self.value.get('active_job_id') is not None or self.value.get('active_protected_job_id') is not None:
                    raise ValueError('dfine_audit_reader_existing_resource_requires_owner_handoff')
                return self
            except BaseException:
                self.__exit__();raise
        def reserve(self, *args, **kwargs):
            check();return super().reserve(*args, **kwargs)
    core.RunLedger = ProfileLedger
    # Core pre-dispatch source rechecks cover these additional immutable sources.
    # Cleanup helpers retain their original authority even if a local source
    # check later fails; classification/publishing then remains fail-closed.
    return core, auditor, profile


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--continue-until-complete', action='store_true')
    parser.add_argument('--chunk-seconds', type=int, choices=(1800,3600), default=1800)
    parser.add_argument('--audit-reader-profile', type=Path, default=DEFAULT_PROFILE)
    parser.add_argument('--audit-reader-profile-sha256')
    args = parser.parse_args(argv)
    if not args.execute:
        print(json.dumps({'state':'not_executed','execution_attempted':False,'model_loaded':False,'gpu_used':False}))
        return 0
    try:
        core, auditor, profile = prepare(args.audit_reader_profile, args.audit_reader_profile_sha256)
    except Exception as error:
        print(json.dumps({'state':'audit_reader_profile_not_ready','error_type':type(error).__name__,
            'error_code':str(error) if isinstance(error,ValueError) and str(error).startswith('dfine_audit_reader_') else None,
            'execution_attempted':False}));return 2
    flags = ['--execute','--chunk-seconds',str(args.chunk_seconds)]
    if args.continue_until_complete:flags.append('--continue-until-complete')
    return core.main(flags)


if __name__ == '__main__':
    raise SystemExit(main())
