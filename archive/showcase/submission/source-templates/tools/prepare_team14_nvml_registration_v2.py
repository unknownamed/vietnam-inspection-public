# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Prepare an unapproved Team14 source proposal from the frozen Team12 metadata.

Offline metadata only; no candidate imports, DLL load, model/HTTP/process launch,
store migration or change to the old source graph. Root review and explicit new
owner/store/source/resource/preload authority remain necessary before execution.
"""
from copy import deepcopy
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from uuid import UUID

ROOT=Path(__file__).resolve().parents[1]
BASE_SHA='68ee573e739f7aa1604498eb3c4c448e832781a38a3a97ad78ef9a24e46a2d2b'
NEW=(
 'mnc_harness/team_amf_anmf_runner_v14.py',
 'mnc_harness/team_amf_anmf_engine_v14.py',
 'mnc_harness/team_amf_anmf_api_v14.py',
 'tools/run-team-amf-anmf-product-v14.py',
 'profiles/reviewed-team-AMF-ANMF-session-v14/run-owned-team-session-v14.py',
 'mnc_harness/windows_nvml_snapshot_v1.py',
 'tools/prepare_team14_nvml_registration_v2.py',
)
DLL={'path':'C:/Windows/System32/nvml.dll',
 'sha256':'df44b5c207f289db4ac9ae4b9a1754c5a9901b2f7d01b160830cd29c10a28308','bytes':1408744}


def require(ok,code):
 if ok is not True:raise ValueError(code)


def checked(path,expected=None):
 path=Path(path);path=path if path.is_absolute()else ROOT/path;path=path.absolute()
 require('..'not in path.parts and path.resolve()==path and path.is_relative_to(ROOT),'exact_project_metadata_path')
 for part in(path,*path.parents):
  info=part.lstat();require(not stat.S_ISLNK(info.st_mode)and not getattr(info,'st_file_attributes',0)&0x400,'metadata_no_alias')
 before=path.stat();require(stat.S_ISREG(before.st_mode)and 0<before.st_size<=8*1024**2,'bounded_regular_metadata')
 with path.open('rb')as stream:
  first=os.fstat(stream.fileno());raw=stream.read(8*1024**2+1);last=os.fstat(stream.fileno())
 after=path.stat()
 key=lambda i:(i.st_dev,i.st_ino,i.st_size,i.st_mtime_ns,i.st_ctime_ns,i.st_nlink,getattr(i,'st_file_attributes',0))
 a,b=key(before),key(first)
 require(key(before)==key(after)and key(first)==key(last)and a[:4]+a[5:]==b[:4]+b[5:],'same_FD_path_metadata')
 row={'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
 if expected is not None:require(row['sha256']==expected['sha256']and row['bytes']==expected['bytes'],'preserved_source_pin')
 return row,raw


def write(path,value):
 with path.open('x',encoding='utf-8')as stream:
  json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False);stream.write('\n')
 return checked(path)[0]


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--baseline',required=True)
 parser.add_argument('--baseline-sha256',required=True)
 parser.add_argument('--component-qualification',required=True)
 parser.add_argument('--output-dir',required=True)
 args=parser.parse_args()
 base_ref,raw=checked(args.baseline)
 require(base_ref['sha256']==args.baseline_sha256==BASE_SHA and base_ref['bytes']==53658,'exact_frozen_Team12_baseline')
 old=json.loads(raw);require(old['review_state']=='Root_reviewed_team_AMF_ANMF_warm_service_v3','reviewed_original_baseline')
 qualification,qraw=checked(args.component_qualification)
 require(qualification['sha256']=='7f8f32d47767c76a7d325589a9ef4474cce923ad725e39356c229e650e1ef4e9'
  and qualification['bytes']==3251,'exact_completed_readonly_NVML_component3')
 q=json.loads(qraw)
 require(q['state']=='complete_three_read_only_NVML_samples'and len(q['rows'])==3
  and q['source_post_verified']is True and q['own_NVML_reference_closed_and_DLL_post_SHA_verified']is True,
  'component_observation_not_resident_or_model_qualification')
 rows={}
 for pin in old['source_pins']:
  actual,_=checked(pin['path'],pin);key=os.path.normcase(actual['path'])
  require(key not in rows,'no_duplicate_original_source_pin');rows[key]=deepcopy(pin)
 new=[checked(ROOT/name)[0]for name in NEW]
 sampler=next(row for row in new if Path(row['path'])==ROOT/'mnc_harness/windows_nvml_snapshot_v1.py')
 require(sampler['sha256']=='1427df383ef2a424a91dff4e00ab2a78708b6b2d07fed18c181011b4a7ba47e4'
  and sampler['bytes']==12681,'same_actual_qualified_sampler1')
 for row in new:
  key=os.path.normcase(row['path']);require(key not in rows,'new_version_does_not_overwrite_old_source');rows[key]=row
 result=deepcopy(old)
 result.update(review_state='PREPARED_NOT_ROOT_APPROVED',required_review_state='Root_reviewed_team_AMF_ANMF_warm_service_v3')
 result['source_pins']=[rows[key]for key in sorted(rows)]
 result['resident_GPU_sampler']={'kind':'fixed_Windows_NVML_read_only_v1','source':sampler,'DLL':DLL,
  'component_qualification':qualification,'timeout_seconds':.5,
  'memory_MiB_rounding':'integer_floor_bytes_div_1048576','changes_resource_thresholds_or_lease':False,
  'native_calls_are_not_hard_preemptible':True,'initialization_is_not_resource_frame':True}
 result['Root_new_owner_entry_candidate']={'source':next(row for row in new if '/profiles/'in row['path'].replace('\\','/')),
  'CLI':next(row for row in new if Path(row['path']).name=='run-team-amf-anmf-product-v14.py'),
  'host':'127.0.0.1','port':8903,'owner_session_id':None,'store_id':None,
  'same_old_store_or_history_import_allowed':False,'Root_must_bind_actual_owner_store_port_resource_source_and_budget':True}
 result['Team14_NVML_source_only']={'baseline':base_ref,'original_sources_preserved':True,
  'new_runtime_started':False,'model_load_query_or_training':0,'automatic_preload_query_restart':False,
  'actual_resident_frame_and_long_tail_qualification':False,'Root_source_and_resource_review_required':True,
  'typed_UI_registration_and_store_rebind_required_after_actual_ready':True}
 result['Team14_NVML_source_only']['Root_approved_registration_target']='<HOST_PRIVATE_METADATA>'
 for key in('backbone','parts','python_executable','policy','capture_profiles','capture_profile_metadata',
            'manual_service_policy','warm_service_policy','local_gpu_uuid','typed_runtime',
            'allowed_historical_source_registrations','private_functional_inputs_or_results_imported',
            'denied_private_raw_RGB_SHA256','denied_private_encoded_SHA256'):
  require(result[key]==old[key],'model_policy_precision_and_scope_unchanged')
 output=Path(args.output_dir).absolute()
 require(output.parent==ROOT/'qa-output/team-AMF-ANMF-nvml-source-v14'
  and str(UUID(output.name))==output.name and not output.exists(),'new_source_proposal_UUID_directory')
 for part in(output.parent,*output.parent.parents):
  if part.exists():require(not part.is_symlink()and not part.is_junction(),'output_no_alias')
 output.mkdir(parents=True,exist_ok=False)
 proposal=write(output/'Team14-registration-PROPOSAL-v1.json',result)
 write(output/'source-ready-inventory-v1.json',{'state':'SOURCE_ONLY_NOT_ROOT_APPROVED_OR_EXECUTED',
  'proposal':proposal,'new_sources':new,'baseline':base_ref,'DLL_metadata':DLL,
  'component_qualification':qualification,'source_count':len(rows),'old_source_count':len(old['source_pins']),
  'new_imports_or_DLL_loads_or_process_launches_or_models':0,
  'next':'Root HIGH exact delta/source union review; bounded integration fixtures; explicit current owner/store/resource/preload authorization; new actual ready then typed source/registration joins'})


if __name__=='__main__':main()
