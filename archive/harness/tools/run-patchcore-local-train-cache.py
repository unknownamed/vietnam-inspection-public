"""Fixed local TRAIN43 research export; default inert, same frozen512 bank.
No operator target gate bypass, arbitrary code CLI or new training.
"""
from __future__ import annotations
import argparse
from contextlib import nullcontext
from pathlib import Path
import json
import math
import os
import shutil
import sys
import time
from types import SimpleNamespace,FunctionType
from uuid import uuid4
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from mnc_harness.local_patchcore_operator import full_parent,plain,file_sha,read_pin,pin,reference
from mnc_harness.local_operator_wire import canonical,digest
from mnc_harness.patchcore_cache_export import (validate_export_request,validate_export_result,fixed_train43,verify_research_model,ROLE,DATASET_SHA)
from mnc_harness.evaluation import FilePin
ROOT=PROJECT/'runtime/patchcore-train-cache-v1'
WORKER=PROJECT/'tools/patchcore-local-train-cache-worker.py'
WORKER_SHA='fb3cb46e91a17c6db02fd9fa63d7d979decf3efa50db60954ef9ead5109bf869'
TIMEOUT_SECONDS=900

def select_request(report_pin,proof,job):
    manifest,rows=fixed_train43();cwd=ROOT/job
    request={'schema_version':1,'role':ROLE,'samples':[
        {'sample_id':identity,'image_path':str(cwd/'input'/(identity+'.image')),'image_sha256':row.image_sha256,
            'decoded_pixel_sha256':row.decoded_pixel_sha256,'width':row.width,'height':row.height} for row,identity in rows],
        'model_binding':{'development_report_sha256':report_pin.sha256,
            'model_sha256':proof['metrics']['binding']['model_sha256'],
            'inference_policy_sha256':proof['metrics']['binding']['inference_policy_sha256'],
            'bank_sha256':proof['bank_payload']['sha256'],'recipe_sha256':proof['metrics']['model_bundle']['recipe_sha256'],
            'dataset_manifest_sha256':DATASET_SHA}}
    validate_export_request(request);return manifest,rows,request

def source_profile():
    if type(WORKER_SHA) is not str or file_sha(WORKER)!=WORKER_SHA:
        raise ValueError('patchcore_cache_export_source_unregistered')
    from mnc_harness import patchcore_cache_export as contract
    if contract.SOURCE_PINS is None:raise ValueError('patchcore_cache_contract_unregistered')
    for relative,expected in contract.SOURCE_PINS.items():
        if file_sha(PROJECT/relative)!=expected:raise ValueError('patchcore_cache_reviewed_source_changed')
    paths=[Path(__file__).resolve(),WORKER,Path(contract.__file__).resolve(),PROJECT/'mnc_harness/local_patchcore_operator.py']
    return tuple(FilePin(**pin(path)) for path in paths)

def verify_export_report(report_pin,model):
    from mnc_harness import patchcore_cache_export as contract
    from mnc_harness import local_patchcore_operator as op
    sources=source_profile();report=read_pin(report_pin,8*1024**2);job=report.get('job_id');cwd=ROOT/str(job)
    if (Path(report_pin['path'] if type(report_pin) is dict else report_pin.path)!=cwd/'receipt.json'
            or report.get('cwd')!=str(cwd) or report.get('purpose')!='fixed512_TRAIN43_export_execution_v1'
            or report.get('role')!=ROLE or report.get('backend')!='reviewed_local_patchcore_TRAIN43_export_v1'
            or report.get('overall_verified') is not True or report.get('cleanup_verified') is not True
            or report.get('gpu_cleanup_verified') is not True or type(report.get('remaining_processes')) is not int or report['remaining_processes']!=0
            or type(report.get('exit_code')) is not int or report['exit_code']!=0
            or report.get('inputs_unchanged') is not True or report.get('source_pins_unchanged') is not True
            or report.get('source_registration')!=[p.model_dump(mode='json') for p in sources]
            or (report.get('post_gpu') or {}).get('all_observed_owned_pids_absent') is not True):
        raise ValueError('patchcore_cache_actual_export_cleanup_required')
    resource=FunctionType(op.verify_resource_receipt.__code__,{**op.verify_resource_receipt.__globals__,'TIMEOUT_SECONDS':TIMEOUT_SECONDS})
    resource(report)
    request=read_pin({'path':str(cwd/'request.json'),'sha256':report['request_sha256']},1024**2)
    # Only the original raw report SHA is needed to reproduce the label-free request.
    if report['development_report_sha256']!=model['_research_report_pin']['sha256']:
        raise ValueError('patchcore_cache_original_model_report_changed')
    original=SimpleNamespace(sha256=model['_research_report_pin']['sha256'])
    _,_,expected=select_request(original,model,job)
    if canonical(request)!=canonical(expected):raise ValueError('patchcore_cache_exact_original_TRAIN43_required')
    result=read_pin(reference(report['result']),1024**2)
    if canonical(result)!=canonical(report['result']['value']):raise ValueError('patchcore_cache_result_copy_changed')
    validate_export_result(result,request,cwd)
    for index,entry in enumerate(result['batches']):
        raw=read_pin(reference(entry),32*1024**2)
        contract.validate_export_batch(raw,request['samples'][index*7:(index+1)*7],request['model_binding'])
    return {'report':report,'request':request,'result':result}

def execute(report_pin):
    sources=source_profile();proof=verify_research_model(report_pin);parent=full_parent();m=parent.smoke()
    if os.name!='nt':raise ValueError('patchcore_cache_Windows_required')
    with m.execution_lock():
        ROOT.mkdir(parents=True,exist_ok=True);index_path=ROOT/'attempt-index.json'
        attempts=json.loads(index_path.read_bytes()) if index_path.exists() else {'schema_version':1,'attempts':[]}
        signature=digest({'development_report_sha256':report_pin.sha256,'sources':[p.model_dump(mode='json') for p in sources],
            'role':ROLE,'purpose':'fixed512_TRAIN43_export_v1'})
        if any(row['profile_sha256']==signature for row in attempts['attempts']):
            raise ValueError('patchcore_cache_unchanged_attempt_already_recorded')
        job=str(uuid4());manifest,rows,request=select_request(report_pin,proof,job)
        attempts['attempts'].append({'job_id':job,'profile_sha256':signature,'state':'reserved',
            'development_report_sha256':report_pin.sha256,'report':str(ROOT/job/'receipt.json')})
        m.write(index_path,attempts)
        state=SimpleNamespace(registration_pin=report_pin,last_receipt=None)
        try:
            result=_execute_owned(state,request,rows,SimpleNamespace(source_pins=sources,image_root=manifest.image_root),proof)
            attempts['attempts'][-1].update(state='completed_and_cleanup_verified',report_sha256=state.last_receipt['sha256'])
            return {'path':state.last_receipt['path'],'sha256':state.last_receipt['sha256'],'overall_verified':True,
                'role':ROLE,'count':43,'confidence':None,'factory_qualified':False}
        finally:
            if state.last_receipt is not None:
                receipt=read_pin(state.last_receipt,8*1024**2)
                attempts['attempts'][-1].update(state=receipt['state'],report_sha256=state.last_receipt['sha256'],
                    elapsed_wall_seconds=receipt['elapsed_wall_seconds'],cleanup_verified=receipt['cleanup_verified'])
            else:attempts['attempts'][-1]['state']='no_complete_receipt_unknown'
            m.write(index_path,attempts)

def _execute_owned(self,request,source_image,registration,proof):
        from mnc_harness.process_runner import _WindowsJob
        from mnc_harness.local_gpu_job import observe_job_members,remember_members,absence_for_all_observed
        parent=full_parent();m=parent.smoke();job=Path(request['samples'][0]['image_path']).parent.parent.name;cwd=ROOT/job
        ROOT.mkdir(parents=True,exist_ok=True);cwd.mkdir();validate_export_request(request)
        receipt={'schema_version':1,'purpose':'fixed512_TRAIN43_export_execution_v1','backend':'reviewed_local_patchcore_TRAIN43_export_v1','role':request['role'],
            'job_id':job,'cwd':str(cwd),'request_sha256':digest(request),'development_report_sha256':self.registration_pin.sha256,
            'state':'preparing','execution_attempted':False,'cleanup_verified':None,'gpu_cleanup_verified':None,
            'source_pins_unchanged':False,'inputs_unchanged':False,'confidence':None,'factory_qualified':False,
            'memory_limit_mb':4096,'max_cpu_threads':4,'timeout_seconds':TIMEOUT_SECONDS,'allocator_fraction':.30,
            'source_registration':[p.model_dump(mode='json') for p in registration.source_pins]}
        child=None;resumed=False;history={};failure=None;started=time.monotonic();manifest=None
        def retain():
            members=observe_job_members(child);remember_members(history,members)
            receipt['observed_owned_members']=[v.value() for _,v in sorted(history.items())];m.write(cwd/'receipt.json',receipt)
            return members
        try:
            parent.check_host(parent.host_resources(cwd),admission=True)
            for row,identity in source_image:
                target=cwd/'input'/(identity+'.image');target.parent.mkdir(exist_ok=True)
                shutil.copyfile(plain(registration.image_root/row.image_path),target)
                if file_sha(target)!=row.image_sha256:raise ValueError('patchcore_cache_photo_bytes_changed')
            m.write(cwd/'request.json',request);copied={}
            for relative,expected in parent.profile()['source_pins'].items():
                path=cwd/'code'/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(m.raw(PROJECT/relative,expected=expected));copied['code/'+relative]=expected
            wire=PROJECT/'mnc_harness/patchcore_cache_export.py';wire_sha=file_sha(wire)
            (cwd/'code/mnc_harness/patchcore_cache_export.py').write_bytes(wire.read_bytes());copied['code/mnc_harness/patchcore_cache_export.py']=wire_sha
            for source in (WORKER,m.PROBE):
                expected=file_sha(source);(cwd/source.name).write_bytes(m.raw(source,expected=expected));copied[source.name]=expected
            readonly=[proof['bank_manifest'],proof['bank_payload'],proof['threshold'],self.registration_pin.model_dump(mode='json')]
            weights=PROJECT.parent/'하네스 베트남/runtime-models/public-anomaly/wide_resnet50_2-9ba9bcbe.pth'
            from mnc_harness.patchcore import WEIGHT_SHA256
            readonly+=[{'path':str(weights),'sha256':WEIGHT_SHA256}]+[{'path':r['image_path'],'sha256':r['image_sha256']} for r in request['samples']]
            manifest={'schema_version':1,'source_pins':copied,'readonly_inputs':readonly,'request_sha256':digest(request),
                'python_sha256':m.PYTHON_SHA,'site':str(m.ENV/'Lib/site-packages'),'gpu_uuid':m.GPU,'weights':str(weights),
                'bank_manifest':proof['bank_manifest'],'bank_payload':proof['bank_payload'],'runtime_manifest':str(m.RUNTIME),
                'runtime_manifest_sha256':m.RUNTIME_SHA}
            m.write(cwd/'manifest.json',manifest);receipt['manifest_sha256']=digest(manifest)
            receipt['host_admission']=parent.check_host(parent.host_resources(cwd),admission=True)
            baseline=m.checked_snapshot(m.snapshot())
            if baseline['free_mib']<6144:raise ValueError('patchcore_cache_GPU_not_admissible')
            child=_WindowsJob();child.start([str(m.PYTHON),'-I','-S','-B',str(cwd/WORKER.name),'--request',str(cwd/'request.json'),
                '--manifest',str(cwd/'manifest.json'),'--output',str(cwd/'result.json')],m.environment(cwd),cwd,4096)
            receipt.update(child.evidence);receipt['controls']=m.own_controls(child)
            if receipt['pid'] not in {v.pid for v in retain()}:raise ValueError('patchcore_cache_suspended_leader_missing')
            receipt['baseline']=m.admit_baseline(baseline,m.snapshot());receipt['execution_attempted']=True
            receipt['state']='running';m.write(cwd/'receipt.json',receipt);child.resume();resumed=True;deadline=time.monotonic()+TIMEOUT_SECONDS
            while True:
                code=child.poll()
                if code is not None:receipt['exit_code']=code;break
                if time.monotonic()>=deadline:raise ValueError('patchcore_cache_timeout')
                retain();snapshot=m.snapshot();members=retain()
                code=child.poll()
                if code is not None:receipt['exit_code']=code;break
                m.monitor_resources(snapshot,receipt['baseline'],members);parent.check_host(parent.host_resources(cwd))
                for name,cap in (('result.json',4*1024**2),('failure.json',65536)):
                    if (cwd/name).exists() and (cwd/name).stat().st_size>cap:raise ValueError('patchcore_cache_output_limit')
                time.sleep(.1)
            if type(receipt['exit_code']) is not int or receipt['exit_code']!=0:raise ValueError('patchcore_cache_worker_failed')
            result=read_pin(pin(cwd/'result.json'),4*1024**2);validate_export_result(result,request,cwd)
            receipt['result']={**pin(cwd/'result.json'),'value':result}
        except BaseException as error:
            failure=type(error).__name__;receipt['error_type']=failure
            text=str(error);receipt['error_code']=text if len(text)<150 and text.replace('_','').isalnum() else None
            if isinstance(error,(KeyboardInterrupt,SystemExit)):receipt['interrupted']=True
        finally:
            try:
                if child is not None and child.job:retain()
            except BaseException as error:receipt['final_member_observation_error_type']=type(error).__name__
            receipt['observed_owned_members']=[v.value() for _,v in sorted(history.items())]
            try:receipt.update(child.cleanup() if child is not None else {'cleanup_verified':True,'remaining_processes':0})
            except BaseException as error:receipt.update(cleanup_verified=False,cleanup_error_type=type(error).__name__)
            try:
                end=m.checked_snapshot(m.snapshot());absent=absence_for_all_observed(end['process_ids'],history) if history else not resumed
                receipt['gpu_cleanup_verified']=absent is True;receipt['post_gpu']={'gpu_uuid':m.GPU,'free_mib':end['free_mib'],
                    'process_inventory_complete':True,'device_memory_complete':True,'all_observed_owned_pids_absent':absent,
                    'other_gpu_idle_claimed':False,'per_process_memory_bytes':None}
            except BaseException as error:receipt.update(gpu_cleanup_verified=None,post_GPU_error_type=type(error).__name__)
            try:
                for p in registration.source_pins:
                    if file_sha(p.path)!=p.sha256:raise ValueError('patchcore_cache_source_changed')
                for rel,expected in parent.profile()['source_pins'].items():m.raw(PROJECT/rel,expected=expected)
                receipt['source_pins_unchanged']=True
            except BaseException:receipt['source_pins_unchanged']=False
            try:
                if manifest is None or file_sha(m.PYTHON)!=m.PYTHON_SHA:raise ValueError('patchcore_cache_inputs_unknown')
                for p in manifest['readonly_inputs']:
                    if file_sha(p['path'])!=p['sha256']:raise ValueError('patchcore_cache_input_changed')
                receipt['inputs_unchanged']=True
            except BaseException:receipt['inputs_unchanged']=False
            if (cwd/'failure.json').exists():
                try:receipt['failure_details']=read_pin(pin(cwd/'failure.json'),65536)
                except BaseException:receipt['failure_details_unreadable']=True
            receipt['elapsed_wall_seconds']=time.monotonic()-started
            receipt['overall_verified']=(failure is None and 'final_member_observation_error_type' not in receipt
                and receipt['cleanup_verified'] is True and receipt['gpu_cleanup_verified'] is True
                and receipt['source_pins_unchanged'] is True and receipt['inputs_unchanged'] is True)
            receipt['state']='succeeded_and_cleanup_verified' if receipt['overall_verified'] else 'failed_or_cleanup_unknown'
            m.write(cwd/'receipt.json',receipt);self.last_receipt=pin(cwd/'receipt.json')
        if receipt['overall_verified'] is not True:raise ValueError('patchcore_cache_execution_not_verified')
        return verify_export_report(self.last_receipt,proof)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--execute',action='store_true')
    parser.add_argument('--development-report',type=Path);parser.add_argument('--development-report-sha256')
    args=parser.parse_args()
    if not args.execute:parser.print_help();return
    if args.development_report is None or args.development_report_sha256 is None:
        parser.error('the exact completed development report path and SHA are required')
    try:
        result=execute(FilePin(path=args.development_report.resolve(),sha256=args.development_report_sha256))
    except BaseException as error:
        text=str(error)
        print(json.dumps({'state':'research_export_failed_or_interrupted','error_type':type(error).__name__,
            'error_code':text if text.startswith('patchcore_cache_') and len(text)<150 and text.replace('_','').isalnum() else None,
            'confidence':None,'factory_qualified':False}))
        raise SystemExit(130 if isinstance(error,KeyboardInterrupt) else 1)
    print(json.dumps(result))
    if result.get('overall_verified') is not True:raise SystemExit(1)

if __name__=='__main__':main()
