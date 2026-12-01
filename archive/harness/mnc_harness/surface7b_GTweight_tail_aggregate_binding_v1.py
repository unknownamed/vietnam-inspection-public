"""One protected residual32 partial job + its exact missing tail, no synthetic success."""
import math
OLD_JOB='00000000-0000-4000-8000-e626368b526c'
OLD_REPORT_SHA='83ebdf39eb142c17a95f20f081316953400312d7e0ba381597e0948718d33f96'
INPUT_SHA='92de4009aa867ecc19d2c5728094a0dcd9709355b716e4589e5400a537ee1c23'
def require(v,c):
 if v is not True:raise ValueError('residual32_tail_aggregate_'+c)
def equalpin(a,b):return a['sha256']==b['sha256'] and a['bytes']==b['bytes']
def qualify_old_failure(report,checker):
 require(report['job_id']==OLD_JOB and report['state']=='failed' and report['execution_attempted'] is report['cleanup_verified'] is report['source_post_verified'] is report['ssh_connection_closed'] is True,'original_failed_preserved')
 require(report['cleanup_or_readback_error_type']=='FileNotFoundError' and report['new_backbone_forwards']==report['new_backbone_model_loads']==report['new_head_optimizer_updates']==0,'original_no_new_model_or_training')
 previous=None;unit='mnc-harness-'+OLD_JOB+'.service';spec=report['spec'];require(len(report['audits'])==2,'old_two_audits')
 for audit in report['audits']:
  r=audit['receipt'];require(audit['unit_inactive'] is audit['guardian_identity_absent'] is audit['proc_scan_complete'] is audit['source_pins_unchanged'] is True and audit['cgroup_members']==audit['owned_cwd_processes']==[],'old_empty_owned_unit')
  require(r['state']=='resource_pressure_stop_ours_first' and r['stop_reasons']==['cpu_psi_some_avg10_risk_limit_exceeded'] and r['worker_returncode_after_owned_cleanup']==-15 and r['job_id']==OLD_JOB and r['unit']==unit and r['guardian_sha256']==spec['guardian_sha256'] and r['worker_cleanup_verified'] is True and r['remaining_worker_processes']==r['remaining_owned_gpu_processes']==0,'old_protective_stop')
  keys={tuple(x) for x in r['owned_identity_keys']};g=checker.identity(r['guardian'],spec['cwd'],unit);w=checker.identity(r['worker'],spec['cwd'],unit,worker=True);require(g!=w and g in keys and w in keys,'old_owner_keys')
  require(audit['snapshot']['gpu_telemetry_complete'] is True and not any((p['pid'],p['uid'],p['start_ticks']) in keys for p in audit['snapshot']['gpu_processes']),'old_no_owned_GPU')
  t=audit['observed_monotonic'];require(math.isfinite(t) and (previous is None or t>previous),'old_ordered_audits');previous=t
 return True

def qualify_manifest(manifest,inventory,inputs):
 require(manifest['schema_version']==1 and manifest['purpose']=='surface7B_GTweight_missing_tail_manifest_v1' and manifest['original_job_id']==OLD_JOB and manifest['original_failed_report']['sha256']==OLD_REPORT_SHA and manifest['input_manifest_sha256']==INPUT_SHA and manifest['head_tag']=='GTW' and manifest['trial']=='residual_MLP32_GT_equalweight','finite_one_head_contract')
 require(inventory['state']=='readonly_GTweight_closed_partial_inventory_not_full_eval' and inventory['original_job_id']==OLD_JOB and inventory['feature_payload_bytes_read']==inventory['new_model_inference']==0 and manifest['reused_map_records']==inventory['completed'],'actual_original_inventory')
 ids=[r['index'] for r in manifest['reused_map_records']];require(ids==sorted(set(ids)) and 0<len(ids)<864 and set(ids)<=set(range(864)),'qualified_reused_unique_indices')
 require(ids==list(range(95)) and inventory['ssh_connection_closed'] is True and inventory['head_binding_sha256']==manifest['head_binding']['sha256'],'actual95_qualified_transferred_same_head')
 missing=sorted(set(range(864))-set(ids));expected=[{'original_index':i,'original_row':inputs['rows'][i]} for i in missing];roles={role:sum(inputs['rows'][i]['role']==role for i in missing) for role in ('CAL','DEV')}
 require(manifest['rows']==expected and len(inputs['rows'])==864 and manifest['missing_head_tiles']==manifest['unique_feature_loads']==len(missing) and manifest['application_feature_read_bytes']==len(missing)*67108864 and manifest['missing_role_counts']==roles,'exact_missing_complement')
 require(len(missing)==769 and roles=={'CAL':481,'DEV':288} and manifest['profile']['actual_head_calls']==770 and manifest['profile']['diagnostic_reference_head_calls']==1 and manifest['profile']['official_Torch_threads']==3 and manifest['profile']['assigned_CPU_affinity']==[8,9,10,11] and manifest['profile']['profile_difference_maxabs']==1e-5,'fixed_tail_operational_budget')
 return {'feature_loads':len(missing),'head_tiles':len(missing),'feature_bytes':len(missing)*67108864,'role_head_tiles':roles}
def qualify_tail(tail,raw,manifest,inventory,inputs):
 budget=qualify_manifest(manifest,inventory,inputs);require(tail['purpose']=='surface7B_residual32_GTweight_exact_missing_tail_v1' and raw['purpose']=='surface7B_residual32_GTweight_exact_missing_tail_CPU_v1' and tail['state']=='complete_missing_tail_unscored' and tail['exit_code']==0 and tail['cleanup_verified'] is tail['source_post_verified'] is tail['ssh_connection_closed'] is True,'actual_tail_success')
 require(tail['original_failed_report']['sha256']==OLD_REPORT_SHA and raw['state']=='complete' and raw['job_id']==tail['job_id'] and raw['original_partial_job']==OLD_JOB and raw['tail_manifest_sha256']==tail['tail_manifest']['sha256'],'tail_source_provenance')
 require(raw['feature_cache_loads']==budget['feature_loads'] and raw['feature_payload_read_bytes']==budget['feature_bytes'] and raw['head_evaluation_tiles']==budget['head_tiles'] and raw['role_head_evaluation_tiles']==budget['role_head_tiles'] and raw['source_pre_post_verified'] is raw['no_more_GPU_launches'] is raw['CPU_only_no_CUDA_context'] is True and raw['CUDA_context_initialized'] is False,'exact_tail_compute')
 require(raw['new_backbone_forwards']==raw['official7B_new_feature_forwards']==raw['official7B_model_loads']==raw['selection_head_chunks']==raw['selection_head_rows']==raw['new_head_optimizer_updates']==raw['feature_payload_transferred_bytes']==0 and raw['old_results_or_features_modified'] is False,'no_features_or_optimizer')
 require(raw['actual_head_calls']==770 and raw['profile_reference_head_calls']==1 and raw['official_Torch_threads']==3 and raw['reused95_Torch_threads']==4 and raw['assigned_CPU_affinity']==[8,9,10,11] and raw['mixed_thread_profile_explicit'] is True and 'closed_thread_profile_proof' in tail,'declared_mixed_profile_and_diagnostic_excluded')
 require(raw['head_definition_sha256']=='6e81de6ba3b0991cf81fc78d3508411c40824fbb6cf64c56b504fdc37d7a1603' and raw['head_binding_sha256']==tail['head_binding']['sha256']==manifest['head_binding']['sha256'] and raw['head_state_SHA_before']==raw['head_state_SHA']==tail['head_state_SHA'] and raw['head_checkpoint_sha256']==tail['head_checkpoint']['sha256'] and raw['prior_local_optimizer_updates']==200 and len(tail['closed_maps'])==len(tail['closed_metadata'])==budget['head_tiles'],'unchanged_residual32_head')
 return budget
def merged_map_refs(closure,manifest,tail,raw):
 expected={r['index']:r for r in manifest['reused_map_records']};received=closure['reused_closed_maps'];require(len(received)==len(expected),'old_maps_all_transferred');merged={}
 for record in received:
  i=record['index'];ref=record.get('map',record);want=expected[i]['map'];require(i not in merged and ref['remote_path']==want['remote_path'] and equalpin(ref,want),'original_map_transfer_pin');merged[i]={'index':i,'source_job_id':OLD_JOB,'map':ref}
 fetched={r['remote_path']:r for r in tail['closed_maps']};require(len(fetched)==len(tail['closed_maps'])==len(raw['images'])==len(manifest['rows']),'tail_unique_exact_count');missing={r['original_index'] for r in manifest['rows']}
 for row,want in zip(raw['images'],manifest['rows']):
  require(all(row[k]==v for k,v in want['original_row'].items()),'tail_exact_original_row_metadata')
  remote=row['patch_map'];name=remote['path'].rsplit('/',1)[1];require(name.startswith('logit-map-') and name.endswith('.json'),'tail_original_filename');i=int(name[len('logit-map-'):-5])-55
  require(i not in merged and i in missing and remote['path'] in fetched and equalpin(remote,fetched[remote['path']]),'exact_tail_map_complement');merged[i]={'index':i,'source_job_id':tail['job_id'],'map':fetched[remote['path']]}
 require(set(merged)==set(range(864)),'all864_single_head_maps');return [merged[i] for i in range(864)]
