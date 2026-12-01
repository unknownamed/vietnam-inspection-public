"""One protected partial FULLPOOL job + its exact missing tail, no synthetic success."""
import math
OLD_JOB='00000000-0000-4000-8000-3054ba1e709b'
OLD_REPORT_SHA='096e86397d0afc3e5283658ce86d5ab69c570493add69d8253d1e8be2168effd'
INPUT_SHA='92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23'
def require(v,c):
 if v is not True:raise ValueError('fullpool_tail_aggregate_'+c)
def equalpin(a,b):return a['sha256']==b['sha256'] and a['bytes']==b['bytes']
def qualify_old_failure(report,checker):
 require(report['job_id']==OLD_JOB and report['state']=='failed' and report['execution_attempted'] is report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True,'original_failed_preserved')
 require(report['cleanup_or_readback_error_type']=='FileNotFoundError' and report['new_backbone_forwards']==report['new_backbone_model_loads']==report['new_head_optimizer_updates']==0,'original_no_new_model_or_training')
 previous=None;unit='mnc-harness-'+OLD_JOB+'.service';spec=report['spec'];require(len(report['audits'])==2,'old_two_audits')
 for audit in report['audits']:
  r=audit['receipt'];require(audit['unit_inactive'] is audit['guardian_identity_absent'] is audit['proc_scan_complete'] is audit['source_pins_unchanged'] is True and audit['cgroup_members']==audit['owned_cwd_processes']==[],'old_empty_owned_unit')
  require(r['state']=='resource_pressure_stop_ours_first' and r['stop_reasons']==['host_memory_pressure'] and r['worker_returncode_after_owned_cleanup']==-15 and r['job_id']==OLD_JOB and r['unit']==unit and r['guardian_sha256']==spec['guardian_sha256'] and r['worker_cleanup_verified'] is True and r['remaining_worker_processes']==r['remaining_owned_gpu_processes']==0,'old_protective_stop')
  keys={tuple(x) for x in r['owned_identity_keys']};g=checker.identity(r['guardian'],spec['cwd'],unit);w=checker.identity(r['worker'],spec['cwd'],unit,worker=True);require(g!=w and g in keys and w in keys,'old_owner_keys')
  require(audit['snapshot']['gpu_telemetry_complete'] is True and not any((p['pid'],p['uid'],p['start_ticks']) in keys for p in audit['snapshot']['gpu_processes']),'old_no_owned_GPU')
  t=audit['observed_monotonic'];require(math.isfinite(t) and (previous is None or t>previous),'old_ordered_audits');previous=t
 return True
def qualify_manifest(manifest,inventory,inputs):
 require(manifest['schema_version']==1 and manifest['purpose']=='surface7B_fullpool_pair_missing_tail_manifest_v1' and manifest['original_job_id']==OLD_JOB and manifest['original_failed_report']['sha256']==OLD_REPORT_SHA and manifest['input_manifest_sha256']==INPUT_SHA,'finite_original_contract')
 require(inventory['state']=='readonly_closed_partial_maps_inventory_not_full_evaluation' and inventory['job_id']==OLD_JOB and inventory['feature_payload_bytes_read']==inventory['new_model_inference']==0 and manifest['reused_map_records']==inventory['completed'],'actual_closed_inventory')
 allids=set(range(864));missing={};expected=[]
 for tag in ('B','G'):
  ids=[r['index'] for r in manifest['reused_map_records'][tag]];require(ids==sorted(set(ids)) and set(ids)<=allids and set(range(576))<=set(ids),'valid_reused_CAL_complete_'+tag);missing[tag]=allids-set(ids)
 for i in sorted(missing['B']|missing['G']):expected.append({'original_index':i,'missing_tags':[t for t in ('B','G') if i in missing[t]],'original_row':inputs['rows'][i]})
 require(manifest['rows']==expected and len(inputs['rows'])==864 and manifest['missing_head_tiles']==sum(map(len,missing.values())) and manifest['unique_feature_loads']==len(expected) and manifest['application_feature_read_bytes']==len(expected)*67108864,'exact_missing_complement')
 require(0<len(expected)<864 and all(row['original_row']['role']=='DEV' for row in expected),'DEV_tail_only_no_full_restart')
 return {'feature_loads':len(expected),'head_tiles':sum(map(len,missing.values())),'feature_bytes':len(expected)*67108864,'per_head':{t:len(missing[t]) for t in ('B','G')},'role_head_tiles':{'CAL':0,'DEV':sum(map(len,missing.values()))}}
def qualify_tail(tail,raw,manifest,inventory,inputs):
 budget=qualify_manifest(manifest,inventory,inputs);require(tail['state']=='complete_missing_tail_unscored' and tail['purpose']=='surface7B_FULLPOOL_exact_missing_head_tail_v1' and raw['purpose']=='surface7B_FULLPOOL_exact_missing_head_tail_CPU_v1' and tail['exit_code']==0 and tail['cleanup_verified'] is tail['source_post_verified'] is tail['ssh_connection_closed'] is True,'actual_tail_success')
 require(tail['original_failed_report']['sha256']==OLD_REPORT_SHA and raw['state']=='complete' and raw['job_id']==tail['job_id'] and raw['original_partial_job']==OLD_JOB and raw['tail_manifest_sha256']==tail['tail_manifest']['sha256'],'separate_tail_provenance')
 require(raw['feature_cache_loads']==budget['feature_loads'] and raw['feature_payload_read_bytes']==budget['feature_bytes'] and raw['head_evaluation_tiles']==budget['head_tiles'] and raw['role_head_evaluation_tiles']==budget['role_head_tiles'] and raw['source_pre_post_verified'] is raw['no_more_GPU_launches'] is raw['CPU_only_no_CUDA_context'] is True and raw['CUDA_context_initialized'] is False,'actual_exact_tail_compute')
 require(raw['new_backbone_forwards']==raw['official7B_new_feature_forwards']==raw['official7B_model_loads']==raw['selection_head_chunks']==raw['selection_head_rows']==raw['new_head_optimizer_updates']==raw['feature_payload_transferred_bytes']==0 and raw['old_results_or_features_modified'] is False,'no_new_features_or_optimizer')
 for tag in ('B','G'):
  h=raw['heads'][tag];binding=tail['head_bindings'][tag];require(h['head_state_SHA_before']==h['head_state_SHA']==binding['head_state_SHA'] and h['head_checkpoint_sha256']==binding['head_checkpoint']['sha256'] and h['prior_local_optimizer_updates']==200 and h['head_evaluation_tiles']==budget['per_head'][tag] and len(tail['closed_maps'][tag])==len(tail['closed_metadata'][tag])==budget['per_head'][tag],'exact_tail_head_'+tag)
 return budget
def merged_map_refs(closure,manifest,tail,raw):
 """Return864 source-labelled refs/head; local bytes validated by scorer separately."""
 result={}
 for tag in ('B','G'):
  merged={};received=closure['reused_closed_maps'][tag];require(len(received)==len(manifest['reused_map_records'][tag]),'all_old_maps_transferred')
  expected={x['index']:x for x in manifest['reused_map_records'][tag]}
  for record in received:
   i=record['index'];ref=record.get('map',record);want=expected[i]['map'];require(i not in merged and ref['remote_path']==want['path'] and equalpin(ref,want),'old_map_exact_transfer_pin');merged[i]={'index':i,'source_job_id':OLD_JOB,'map':ref}
  fetched={r['remote_path']:r for r in tail['closed_maps'][tag]}
  for row in raw['heads'][tag]['images']:
   remote=row['patch_map'];name=remote['path'].rsplit('/',1)[1];require(name.startswith(tag+'-logit-map-') and name.endswith('.json'),'tail_name');i=int(name[len(tag+'-logit-map-'):-5])-55
   require(i not in merged and i in {r['original_index'] for r in manifest['rows'] if tag in r['missing_tags']} and remote['path'] in fetched and equalpin(remote,fetched[remote['path']]),'missing_tail_pin_complement');merged[i]={'index':i,'source_job_id':tail['job_id'],'map':fetched[remote['path']]}
  require(set(merged)==set(range(864)),'exact864_source_maps_'+tag);result[tag]=[merged[i] for i in range(864)]
 return result
