"""Focused DEV128 mean-export metadata gates and exact owned-cleanup scope; no CUDA/model/SSH."""
from pathlib import Path
from types import ModuleType,SimpleNamespace
from unittest.mock import patch
import copy,hashlib,json,sys,unittest
ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
 raw=(ROOT/path).read_bytes();m=ModuleType(name);m.__file__=str(ROOT/path);sys.modules[name]=m
 exec(compile(raw,str(ROOT/path),'exec'),m.__dict__);return m
WORKER=load('_dev128_feature_v1_test_worker','tools/lab-dinov3-7b-casting-dev128-feature-v1.py')
WRAPPER=load('_dev128_feature_v1_test_wrapper','mnc_harness/dinov3_7b_casting_dev128_feature_guard_v1.py')
GUARD=WRAPPER.load_namespace(ROOT/WRAPPER.BASE[0],ROOT/'mnc_harness/dinov3_7b_casting_dev128_feature_guard_v1.py')
class ApprovalTests(unittest.TestCase):
 def setUp(self):
  self.cwd='/tmp/mnc-harness-1015/00000000-0000-4000-8000-bd7662a5eeb4';self.job=self.cwd.rsplit('/',1)[1]
  self.docs={};self.pins={}
  for name,pin in [('fixed-offline-loader.py',WORKER.LOADER_SHA),('asset-identity.py',WORKER.IDENTITY_SHA)]:self.pins[self.cwd+'/'+name]=pin
  rows=[]
  for i,role in enumerate(['DEV']*128):
   sid=f'{i:064x}';path=self.cwd+'/image-'+sid+'.png';self.pins[path]=hashlib.sha256(('png'+sid).encode()).hexdigest()
   rows.append(dict(role=role,sample_id=sid,image_path=path,image_sha256=self.pins[path],decoded_pixel_sha256=hashlib.sha256(('rgb'+sid).encode()).hexdigest(),width=512,height=512,image_width=512,image_height=512))
  self.document=dict(schema_version=1,cohort_sha256=WORKER.COHORT_SHA,samples=rows)
  self.store('label-free-inputs.json',self.document)
  self.profile=dict(schema_version=1,purpose=WORKER.SCOPE,gpu_uuid=WORKER.GPU,policy_sha256='b'*64,worker_sha256=WRAPPER.WORKER_SHA256,
   protocol_sha256=GUARD.QUIESCENCE_PROTOCOL_SHA256,maximum_model_forwards=128,total_wall_limit_seconds=None,feature_shape_per_photo=[1,4096],
   feature_recipe=WORKER.FEATURE_RECIPE,cohort_sha256=WORKER.COHORT_SHA,private_memory_max_bytes=40*1024**3,private_memory_high_bytes=40*1024**3,new_optimizer_updates=0,reference_bank_recomputed=False,original_inputs_sha256='c'*64)
  self.store('quiescence-profile.json',self.profile)
  request=dict(schema_version=1,purpose=WORKER.SCOPE,job_id=self.job,profile_sha256=self.pins[self.cwd+'/quiescence-profile.json'],cohort_sha256=WORKER.COHORT_SHA,
   input_source_sha256='c'*64,inputs_sha256=self.pins[self.cwd+'/label-free-inputs.json'],asset_identity_sha256='d'*64)
  self.pins[self.cwd+'/asset-identity.json']='d'*64;self.store('image-feature-request.json',request)
  self.approval=dict(schema_version=1,purpose=WORKER.SCOPE,training_run_id=self.job,chunk_index=0,request_sha256=self.pins[self.cwd+'/image-feature-request.json'])
  self.store('training-approval.json',self.approval)
  self.spec=SimpleNamespace(cwd=self.cwd,job_id=self.job,gpu_uuid=WORKER.GPU,policy=SimpleNamespace(fingerprint='b'*64))
  self.command=SimpleNamespace(entrypoint_sha256=WRAPPER.WORKER_SHA256,quiescence_profile_pin=(self.cwd+'/quiescence-profile.json',self.pins[self.cwd+'/quiescence-profile.json']),training_approval_pin=(self.cwd+'/training-approval.json',self.pins[self.cwd+'/training-approval.json']))
  self.spec.command=self.command;self.command.readonly_file_pins=tuple(self.pins.items())
 def store(self,name,document):
  path=self.cwd+'/'+name;raw=WORKER.canonical(document);self.docs[path]=raw;self.pins[path]=WORKER.digest(raw)
 def fake_read(self,path,pin=None,limit=None):
  raw=self.docs[str(path)]
  if pin is not None:self.assertEqual(WORKER.digest(raw),pin)
  return raw
 def approve(self):
  with patch.object(WORKER,'read',side_effect=self.fake_read):return WORKER.validate_approval(self.spec,guard=GUARD)
 def test_exact128_DEV_only_approved_without_loading_model(self):self.assertEqual(self.approve(),self.approval)
 def test_label_field_rejected(self):
  doc=copy.deepcopy(self.document);doc['samples'][0]['label']='normal'
  self.docs[self.cwd+'/label-free-inputs.json']=WORKER.canonical(doc)
  with patch.object(WORKER,'read',side_effect=lambda p,*a,**k:self.docs[str(p)]):
   with self.assertRaisesRegex(ValueError,'same_transferred_native_photo'):WORKER.validate_approval(self.spec,guard=GUARD)
 def test_role_reassignment_rejected(self):
  doc=copy.deepcopy(self.document);doc['samples'][0]['role']='CAL';self.docs[self.cwd+'/label-free-inputs.json']=WORKER.canonical(doc)
  with patch.object(WORKER,'read',side_effect=lambda p,*a,**k:self.docs[str(p)]):
   with self.assertRaisesRegex(ValueError,'exact_disjoint_role_coverage'):WORKER.validate_approval(self.spec,guard=GUARD)
 def test_duplicate_pixels_rejected(self):
  doc=copy.deepcopy(self.document);doc['samples'][64]['decoded_pixel_sha256']=doc['samples'][0]['decoded_pixel_sha256'];self.docs[self.cwd+'/label-free-inputs.json']=WORKER.canonical(doc)
  with patch.object(WORKER,'read',side_effect=lambda p,*a,**k:self.docs[str(p)]):
   with self.assertRaisesRegex(ValueError,'exact_disjoint_role_coverage'):WORKER.validate_approval(self.spec,guard=GUARD)
 def test_surface_GPU3_rejected(self):
  self.spec.gpu_uuid='GPU-00000000-0000-4000-8000-10eaa1d94080'
  with self.assertRaisesRegex(ValueError,'fixed_image_feature_profile'):self.approve()
class OwnershipTests(unittest.TestCase):
 def test_bound_GPU2_worker_and_unlimited_wall_transform(self):
  self.assertEqual(GUARD.QUIESCENCE_GPU_UUID,WORKER.GPU);self.assertEqual(GUARD.TRAINING_SCOPE,WORKER.SCOPE)
  self.assertEqual(GUARD.TRAINING_WORKER_SHA256,hashlib.sha256((ROOT/'tools/lab-dinov3-7b-casting-dev128-feature-v1.py').read_bytes()).hexdigest())
 def test_surface_same_UID_is_not_our_cleanup_target(self):
  surface=GUARD.GpuProcess(gpu_uuid='GPU-00000000-0000-4000-8000-10eaa1d94080',pid=200,uid=1015,start_ticks=20,used_mib=15000)
  receipt=dict(owned_identity_keys=[[100,1015,10]],worker_cleanup_verified=True,gpu_uuid=WORKER.GPU)
  result=GUARD.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=(surface,),guardian_identity_absent=True,gpu_telemetry_complete=True)
  self.assertTrue(result['cleanup_verified']);self.assertEqual(result['remaining_owned_gpu_processes'],0)
 def test_our_GPU2_residual_blocks_cleanup(self):
  ours=GUARD.GpuProcess(gpu_uuid=WORKER.GPU,pid=100,uid=1015,start_ticks=10,used_mib=15000)
  receipt=dict(owned_identity_keys=[[100,1015,10]],worker_cleanup_verified=True,gpu_uuid=WORKER.GPU)
  result=GUARD.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=(ours,),guardian_identity_absent=True,gpu_telemetry_complete=True)
  self.assertFalse(result['cleanup_verified'])
 def test_surface_identity_never_signalled(self):
  own=GUARD.ProcessIdentity(pid=100,uid=1015,start_ticks=10,pgid=100,cwd='/tmp/mnc-harness-1015/our-job',cgroup='/user-1015.slice/mnc-harness-our-job.service')
  surface=GUARD.ProcessIdentity(pid=100,uid=1015,start_ticks=20,pgid=100,cwd='/tmp/mnc-harness-1015/surface-job',cgroup='/user-1015.slice/mnc-harness-surface-job.service')
  sent=[];fake=SimpleNamespace(poll=lambda:None);spec=SimpleNamespace(own_uid=1015,cwd=own.cwd)
  with self.assertRaises(ValueError):GUARD._stop_owned(fake,own,spec,own.cgroup,identity_reader=lambda pid:surface,sender=lambda *args:sent.append(args))
  self.assertEqual(sent,[])
class ResourceProfileTests(unittest.TestCase):
 def test_40GiB_max_high_equal_and_PSI_unchanged(self):
  policy=GUARD.GuardPolicy(shared_authorized_ref='synthetic_owned_trial',mode='shared_training',reviewed_candidate_scope=WORKER.SCOPE,
   cpu_cores=4,memory_max_bytes=40*1024**3,host_memory_reserve_bytes=32*1024**3,gpu_budget_mib=20480,gpu_context_reserve_mib=1024,
   gpu_free_reserve_mib=8192,gpu_fraction=.42,lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
  spec=SimpleNamespace(policy=policy,unit='mnc-harness-synthetic.service',cwd='/tmp/mnc-harness-1015/synthetic',
   guardian_path='/tmp/mnc-harness-1015/synthetic/lab_guard.py',command=SimpleNamespace(python_executable='/usr/bin/python3.10'))
  argv=GUARD.systemd_launch_arguments(spec,'/tmp/mnc-harness-1015/synthetic/spec.json')
  self.assertIn('--property=MemoryMax=42949672960',argv);self.assertIn('--property=MemoryHigh=42949672960',argv)
  self.assertIn('--property=RuntimeMaxSec=infinity',argv);self.assertEqual(policy.max_memory_psi_full_avg10,.5)
  self.assertEqual(policy.host_memory_reserve_bytes,32*1024**3)
 def test_host_initial_admission_requires72GiB(self):
  parent=load('_dev128_feature_v1_parent_test','tools/run-lab-dinov3-7b-casting-dev128-feature-v1.py')
  data=dict(RAM_available=72*1024**3,memory_PSI_full_avg10=0,GPU_free_MiB=33201,GPU_utilization_percent=0,load1=1,logical_cpus=64,disk_available_bytes=1024**3,processes=[])
  fake=SimpleNamespace(remote_json=lambda *a,**k:data)
  self.assertIs(parent.protected_snapshot(fake,object()),data)
  data['RAM_available']-=1
  with self.assertRaisesRegex(ValueError,'current_shared_resources'):parent.protected_snapshot(fake,object())
if __name__=='__main__':unittest.main()

class DeltaOnlyTests(unittest.TestCase):
 def test_per_photo_small_write_stays_training_with_periodic_boundaries(self):
  import ast
  tree=ast.parse((ROOT/'tools/lab-dinov3-7b-casting-dev128-feature-v1.py').read_text(encoding='utf-8'))
  loop=next(n for n in ast.walk(tree) if isinstance(n,ast.For) and ast.unparse(n.target)=='(row_index, row)')
  calls=[n for n in ast.walk(loop) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='boundary']
  self.assertGreaterEqual(len(calls),3)
  self.assertTrue(all(not c.args or isinstance(c.args[0],ast.Constant) and c.args[0].value=='training' for c in calls))
  self.assertTrue(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='write_raw' for n in ast.walk(loop)))
 def test_mean_only_no_CLS_tensor_export_or_parent_readback(self):
  worker=(ROOT/'tools/lab-dinov3-7b-casting-dev128-feature-v1.py').read_text(encoding='utf-8')
  parent=(ROOT/'tools/run-lab-dinov3-7b-casting-dev128-feature-v1.py').read_text(encoding='utf-8')
  self.assertNotIn('output[0,0',worker);self.assertNotIn('cls_feature',worker+parent)
  self.assertIn("vectors={'mean':mean_vector}",worker);self.assertIn("buffers={'mean':bytearray()}",parent)
  self.assertIn('output[0,5:,:].float()',worker);self.assertIn('mean_raw=features.mean(dim=0)',worker)
  self.assertIn('normalize(mean_raw,p=2,dim=0,eps=1e-12)',worker)
 def test_pending_pins_cannot_reach_source_reads_or_SSH(self):
  parent=load('_DEV128_pending_pins_test_parent','tools/run-lab-dinov3-7b-casting-dev128-feature-v1.py')
  parent.INPUTS=(parent.INPUTS[0],'0'*64)
  with patch.object(parent,'read',side_effect=AssertionError('must_not_read')):
   with self.assertRaisesRegex(ValueError,'final_manifest_pins_pending'):parent.environment('not_read.json')
