"""Owned CPU-only stopped-checkpoint bytes/RNG schema audit; never restore/train."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import ModuleType

PHASE='not_started'


def write(path,value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    temp=path.with_suffix('.tmp')
    with temp.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temp.replace(path)


def load_pinned_assets_geometry(metadata,assets_root,expected_sha):
    """Bind the exact asset module after project-only metadata preparation.

    Metadata preparation has already imported the project package. Preserve
    those metadata modules; the canonical geometry submodule is explicitly
    compiled from verified asset bytes, with its real asset origin recorded.
    """
    name='mnc_harness.dfine_training';path=Path(assets_root)/'code/mnc_harness/dfine_training.py'
    raw=metadata.bounded_raw(path,expected_sha,512*1024)
    value=ModuleType(name);value.__file__=str(path);sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__)
    package=sys.modules.get('mnc_harness')
    if package is not None:setattr(package,'dfine_training',value)
    return value


def run(manifest_path,contract_sha):
    global PHASE
    project=Path(__file__).resolve().parents[1];cwd=Path.cwd().absolute()
    if os.name!='nt' or not sys.flags.isolated or not sys.flags.no_site or not sys.flags.dont_write_bytecode or manifest_path!=cwd/'manifest.json':
        raise ValueError('dfine_windows_train_recovery_owned_nosite_required')
    PHASE='registered_sources'
    path=project/'mnc_harness/dfine_windows_checkpoint_recovery_v1.py';raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=contract_sha:raise ValueError('dfine_windows_train_recovery_contract_changed')
    c=ModuleType('_fixed_stopped_checkpoint_recovery');c.__file__=str(path);sys.modules[c.__name__]=c;exec(compile(raw,str(path),'exec'),c.__dict__)
    old=c.load(c.TRAIN_CONTRACT,'_recovery_frozen_training_contract');mc=old.load(project/old.MIGRATION['contract'][0],old.MIGRATION['contract'][1],'_recovery_fixed_metadata')
    manifest=mc.parse(mc.bounded_raw(manifest_path));reg=c.registration(manifest['source_registration'])
    c.require(manifest['role']=='post_exit_cpu_audit' and manifest['source_registration_sha256']==c.fingerprint(reg)
        and reg['sources']['contract']['sha256']==contract_sha and manifest.get('gpu_stage_externally_cleaned') is True
        and manifest.get('gpu_stage_job_id')==c.STOPPED_JOB,'fixed_recovery_role_required')
    for pin in reg['sources'].values():mc.bounded_raw(project/pin['path'],pin['sha256'],512*1024)
    c.require(Path(__file__).resolve()==project/reg['sources']['worker']['path'],'registered_cpu_entrypoint_required')
    context=c.prepare();plan=context['plan'];c.require(plan==manifest['recovery_plan'] and manifest['resume']==plan['initial600']
        and manifest['binding']==plan['initial600']['binding'] and Path(manifest['selected_output'])==c.SELECTED,'independently_rederived_plan_required')
    runtime=context['runtime'];guard=context['parent_guard'];owner=mc.parse(mc.bounded_raw(cwd/'owner-context.json'))
    PHASE='owned_cpu_native_context';first=runtime.native_environment(owner,cpu_only=True)
    header=manifest['parent_guard'];guard.validate_header(header)
    c.require(header['child']=={k:owner[k] for k in ('pid','owner_sid','process_created_filetime')}
        and header['job_id']==owner['job_id'] and header['cwd']==str(cwd)
        and header['parent_source_sha256']==reg['sources']['parent']['sha256']
        and header['registration_sha256']==c.fingerprint(reg),'honest_new_parent_header_required')
    helper=old.load(project/old.MIGRATION['worker'][0],old.MIGRATION['worker'][1],'_recovery_owned_fd_helper')
    monitor=helper.Monitor(runtime,owner,cwd,contract=mc,parent_guard=guard,header=header)
    class OwnedFiles(helper.Files):
        @contextmanager
        def reader(self,path):
            with super().reader(path) as stream:
                owned=any(Path(path).absolute()==root or Path(path).absolute().is_relative_to(root) for root in self.roots)
                if owned:c.require(guard._stream_owner_sid(stream.stream)==self.owner,'opened_fd_owner_required')
                try:yield stream
                finally:
                    if owned:c.require(guard._stream_owner_sid(stream.stream)==self.owner,'opened_fd_owner_changed')
        def raw(self,path,expected=None,limit=16384):
            before=self.checked(path);c.require(0<before.st_size<=limit,'bounded_metadata_required')
            with self.reader(path) as stream:raw=stream.read(limit+1)
            c.require(len(raw)==before.st_size and (expected is None or c.digest(raw)==expected),'metadata_raw_changed')
            return raw
    files=OwnedFiles(mc,monitor,owner['owner_sid'],[cwd,c.SELECTED.parent,Path(plan['initial600']['path']).parent.parent])
    env=project/'runtime/environments/dfine-cuda-cp312-v1';files.bind_runtime(env/'installed-runtime-manifest.json',env);runtime.file_hash=files.runtime_hash
    io=context['io'];publication=io.Publication(files,output=c.SELECTED,readable_folders=[Path(plan['initial600']['path']).parent.parent],
        binding=manifest['binding'],publisher_sha256=context['training_registration']['sources']['io']['sha256'],
        registered_publishers={context['training_registration']['sources']['io']['sha256'],old.MIGRATION['worker'][1]},monitor=monitor)
    publication._recovery_io=io
    assets=project/'runtime/dfine-windows-assets-v1'
    original_worker=c.load(c.TRAIN_WORKER,'_recovery_original_metadata_worker')
    original_worker.verified_assets_code(mc,assets,manifest['assets_code_pins']);sys.path.insert(0,str(assets/'code'))
    geometry=load_pinned_assets_geometry(mc,assets,old.GEOMETRY_SHA)
    raw=mc.bounded_raw(assets/'code/mnc_harness/adapters/dfine_worker.py',old.A5_SHA,512*1024)
    a5=ModuleType('_recovery_original_a5_metadata');a5.__file__=str(assets/'code/mnc_harness/adapters/dfine_worker.py')
    sys.modules[a5.__name__]=a5;exec(compile(raw,a5.__file__,'exec'),a5.__dict__);a5.file_hash=files.hash
    def inputs():
        source=a5._verify_assets(assets/'assets.json');data=geometry.validate_original_training_manifest(a5._read_json(cwd/'train-manifest.json'))
        settings=geometry.TrainSettings(**a5._read_json(cwd/'settings.json'))
        c.require(a5._binding(source,data,settings)==manifest['binding'],'same_windows_binding_required')
        for sample in data['samples']:c.require(files.hash(sample['image_path'])==sample['image_sha256'],'whole_train_image_changed')
        return {'source_tree_fingerprint':source['source_tree_fingerprint'],'weights_sha256':source['weights_sha256'],
            'train_member_fingerprint':data['member_fingerprint'],'settings_sha256':settings.fingerprint,'image_count':len(data['samples'])}
    PHASE='whole_runtime_before';before=runtime.verify_runtime(env/'installed-runtime-manifest.json',old.RUNTIME_SHA,env)
    PHASE='whole_train_before';inputs_before=inputs()
    PHASE='publication_progress_failure_before';scan_before=c.scan(files,publication,plan['initial600'],context['train_raw'],context['settings_raw'],context['fit_receipt_raw'])
    c.require(scan_before==plan['snapshot'],'initial_closure_changed')
    PHASE='payload_sha_before';payload=Path(plan['expected_durable']['path']);c.require(files.hash(payload)==c.PAYLOAD_SHA,'selected_payload_sha_changed')
    identity=helper.key(files.checked(payload))
    PHASE='weights_only_cpu_rng_schema'
    c.require(not any(n=='torch' or n.startswith('torch.') for n in sys.modules),'torch_must_not_be_preloaded')
    sys.path.insert(0,str(env/'Lib/site-packages'))
    import torch
    torch.serialization.clear_safe_globals()
    c.require(torch.__version__=='2.9.1+cu128' and Path(torch.__file__).resolve().is_relative_to(env/'Lib/site-packages')
        and not torch.cuda.is_initialized() and torch.serialization.get_safe_globals()==[],'registered_cpu_torch_required')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    with files.reader(payload) as stream:state=torch.load(stream,map_location='cpu',weights_only=True)
    schema=c.rng_schema(state,torch,plan['initial600'],io);del state
    import gc;gc.collect()
    c.require(not torch.cuda.is_initialized() and torch.serialization.get_safe_globals()==[],'cuda_or_safe_globals_changed')
    PHASE='payload_sha_after';c.require(files.hash(payload)==c.PAYLOAD_SHA and helper.key(files.checked(payload))==identity,'payload_identity_changed_after')
    PHASE='publication_progress_failure_after';scan_after=c.scan(files,publication,plan['initial600'],context['train_raw'],context['settings_raw'],context['fit_receipt_raw'])
    PHASE='whole_train_after';inputs_after=inputs()
    PHASE='whole_runtime_after';after=runtime.verify_runtime(env/'installed-runtime-manifest.json',old.RUNTIME_SHA,env);monitor.sample()
    c.require(before==after and inputs_before==inputs_after and scan_before==scan_after
        and not torch.cuda.is_initialized() and torch.serialization.get_safe_globals()==[],'prepost_evidence_changed')
    c.unchanged({**context,'registration':reg})
    write(cwd/'result.json',{'state':'windows_stopped_checkpoint_cpu_verified','plan_sha256':c.fingerprint(plan),
        'durable_checkpoint':plan['expected_durable'],'snapshot_before':scan_before,'snapshot_after':scan_after,
        'payload_sha256_before':c.PAYLOAD_SHA,'payload_sha256_after':c.PAYLOAD_SHA,'payload_identity_stable':True,
        'payload_deserialized_weights_only_cpu':True,'rng_schema':schema,'runtime_before':before,'runtime_after':after,
        'inputs_before':inputs_before,'inputs_after':inputs_after,'native_before':first,'native_after':runtime.native_environment(owner,cpu_only=True),
        'parent_guard':monitor.evidence(),**{k:False for k in ('gpu_used','gpu_queried','cuda_context_created','training_started','training_attempt_qualified','rng_restored')}})
    return 0


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--manifest',type=Path);parser.add_argument('--contract-sha256');args=parser.parse_args(argv)
    if not args.execute:return 0
    try:return run(args.manifest,args.contract_sha256)
    except BaseException as error:
        code=str(error) if type(error) is ValueError else ''
        write(Path.cwd()/'failure.json',{'error_type':type(error).__name__,'phase':PHASE,
            'error_code':code if len(code)<=160 and code.startswith('dfine_') and all(c.isalnum() or c=='_' for c in code) else None,
            'training_qualified':False,'rng_restored':False})
        if isinstance(error,(KeyboardInterrupt,SystemExit)):raise
        return 1


if __name__=='__main__':raise SystemExit(main())
