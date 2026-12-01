"""Changed finite45 TRAIN contract and inherited cleanup protections; no ML/SSH."""
import copy,hashlib,json,sys,unittest
from pathlib import Path
from types import ModuleType,SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    m=ModuleType(name);m.__file__=str(ROOT/path);sys.modules[name]=m
    exec(compile((ROOT/path).read_bytes(),m.__file__,'exec'),m.__dict__);return m
W=load('_native45_worker_test','tools/lab-surface7b-native-grid-positive45-v1.py')
G=load('_native45_guard_test','mnc_harness/surface7b_native_grid_positive45_guard_v1.py')
GUARD=G.load_namespace(ROOT/G.BASE[0],ROOT/'mnc_harness/surface7b_native_grid_positive45_guard_v1.py')
P=load('_native45_parent_test','tools/run-lab-surface7b-native-grid-positive45-v1.py')
class NativeGridContract(unittest.TestCase):
    def setUp(self):
        self.cwd='/tmp/mnc-harness-1015/00000000-0000-4000-8000-bd7662a5eeb4';self.job=self.cwd.rsplit('/',1)[1]
        self.document=json.loads((ROOT/P.INPUTS[0]).read_bytes());self.cohort=json.loads((ROOT/P.COHORT[0]).read_bytes())
        self.docs={self.cwd+'/cohort.json':W.canonical(self.cohort)}
        self.pins={self.cwd+'/fixed-offline-loader.py':W.LOADER_SHA,self.cwd+'/asset-identity.py':W.IDENTITY_SHA,self.cwd+'/cohort.json':W.COHORT_SHA}
        for row in self.document['samples']:
            row['image_path']=self.cwd+'/image-'+row['image_sha256']+'.png';self.pins[row['image_path']]=row['image_sha256']
        self.profile=dict(schema_version=1,purpose=W.SCOPE,gpu_uuid=W.GPU,policy_sha256='b'*64,worker_sha256=G.WORKER_SHA256,
            protocol_sha256=GUARD.QUIESCENCE_PROTOCOL_SHA256,maximum_model_forwards=45,total_wall_limit_seconds=None,
            patch_feature_shape=[4096,4096],feature_recipe=W.FEATURE_RECIPE,cohort_sha256=W.COHORT_SHA,
            head_optimizer_updates=0,backbone_optimizer_updates=0,reference_bank_recomputed=False,
            private_memory_max_bytes=40*1024**3,private_memory_high_bytes=40*1024**3,original_inputs_sha256='c'*64)
        self.docs[self.cwd+'/quiescence-profile.json']=W.canonical(self.profile)
        self.docs[self.cwd+'/label-free-inputs.json']=W.canonical(self.document)
        self.request=dict(schema_version=1,purpose=W.SCOPE,job_id=self.job,profile_sha256='d'*64,cohort_sha256=W.COHORT_SHA,
            input_source_sha256='c'*64,inputs_sha256='e'*64,asset_identity_sha256='f'*64)
        self.docs[self.cwd+'/image-feature-request.json']=W.canonical(self.request)
        self.approval=dict(schema_version=1,purpose=W.SCOPE,training_run_id=self.job,chunk_index=0,request_sha256='a'*64)
        self.docs[self.cwd+'/training-approval.json']=W.canonical(self.approval)
        self.pins.update({self.cwd+'/image-feature-request.json':'a'*64,self.cwd+'/label-free-inputs.json':'e'*64,self.cwd+'/asset-identity.json':'f'*64})
        self.spec=SimpleNamespace(cwd=self.cwd,job_id=self.job,gpu_uuid=W.GPU,policy=SimpleNamespace(fingerprint='b'*64),command=SimpleNamespace(
            quiescence_profile_pin=(self.cwd+'/quiescence-profile.json','d'*64),entrypoint_sha256=G.WORKER_SHA256,
            training_approval_pin=(self.cwd+'/training-approval.json','9'*64),readonly_file_pins=tuple(self.pins.items())))
    def approve(self):
        self.docs[self.cwd+'/label-free-inputs.json']=W.canonical(self.document)
        with patch.object(W,'read',side_effect=lambda p,*a,**k:self.docs[str(p)]):return W.validate_approval(self.spec,guard=GUARD)
    def test_positive_only45passes(self):
        self.assertEqual(self.approve(),self.approval)
        rows=self.document['samples'];self.assertEqual(sum(len(r['export_patch_indices']) for r in rows),1758)
        self.assertEqual(len({r['source_sample_id'] for r in rows}),41)
    def test_CAL_cannot_enter(self):
        self.document['samples'][0]['role']='CAL'
        with self.assertRaisesRegex(ValueError,'cohort_exact_positive_only'):self.approve()
    def test_centered_crop_cannot_enter(self):
        self.document['samples'][0]['crop_xyxy']=[1,0,1025,1024]
        with self.assertRaisesRegex(ValueError,'cohort_exact_positive_only'):self.approve()
    def test_new_negative_patch_cannot_enter(self):
        self.document['samples'][0]['export_patch_indices'][0]=0
        with self.assertRaisesRegex(ValueError,'cohort_exact_positive_only'):self.approve()
    def test_GT_source_provenance_cannot_change(self):
        self.document['samples'][0]['positive_patch_GT_indices'][0]=100
        with self.assertRaisesRegex(ValueError,'cohort_exact_positive_only'):self.approve()
    def test_reused_crop_cannot_cost_extra_forward(self):
        self.document['samples'].append(copy.deepcopy(self.document['samples'][0]))
        with self.assertRaisesRegex(ValueError,'finite_TRAIN45_1758'):self.approve()
    def test_TRAIN_order_cannot_change(self):
        self.document['samples'][0],self.document['samples'][1]=self.document['samples'][1],self.document['samples'][0]
        with self.assertRaisesRegex(ValueError,'cohort_exact_positive_only'):self.approve()
    def test_other_GPU_rejected(self):
        self.spec.gpu_uuid='GPU-other'
        with self.assertRaisesRegex(ValueError,'profile_binding'):self.approve()
    def test_no_training_or_wall_cap(self):
        self.profile['head_optimizer_updates']=200;self.docs[self.cwd+'/quiescence-profile.json']=W.canonical(self.profile)
        with self.assertRaisesRegex(ValueError,'profile_binding'):self.approve()
    def test_all_pins_current(self):
        self.assertEqual(G.WORKER_SHA256,hashlib.sha256((ROOT/'tools/lab-surface7b-native-grid-positive45-v1.py').read_bytes()).hexdigest())
        for name,pin in (P.COHORT,P.INPUTS,(P.PLAN,P.PLAN_SHA),P.LOADER,P.IDENTITY,P.BASE,P.PROTOCOL,P.CONNECTOR,P.OLD_REPORT,P.OLD_QUAL,P.OLD_REG):
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),pin,name)
    def test_no_total_wall_and_same_PSI(self):
        pol=GUARD.GuardPolicy(shared_authorized_ref='synthetic',mode='shared_training',reviewed_candidate_scope=W.SCOPE,
            cpu_cores=4,memory_max_bytes=40*1024**3,host_memory_reserve_bytes=32*1024**3,gpu_budget_mib=20480,
            gpu_context_reserve_mib=1024,gpu_free_reserve_mib=8192,gpu_fraction=.42,lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
        spec=SimpleNamespace(policy=pol,unit='mnc-harness-synthetic.service',cwd=self.cwd,guardian_path=self.cwd+'/lab_guard.py',command=SimpleNamespace(python_executable='/usr/bin/python3.10'))
        self.assertIn('--property=RuntimeMaxSec=infinity',GUARD.systemd_launch_arguments(spec,self.cwd+'/spec.json'))
        self.assertEqual(pol.max_memory_psi_full_avg10,.5)
    def test_cleanup_never_touches_foreign_and_blocks_own_residual(self):
        own=GUARD.GpuProcess(gpu_uuid=W.GPU,pid=100,uid=1015,start_ticks=10,used_mib=15000)
        foreign=GUARD.GpuProcess(gpu_uuid=W.GPU,pid=200,uid=1008,start_ticks=20,used_mib=100)
        receipt=dict(owned_identity_keys=[[100,1015,10]],worker_cleanup_verified=True,gpu_uuid=W.GPU)
        kwargs=dict(unit_inactive=True,cgroup_members=[],guardian_identity_absent=True,gpu_telemetry_complete=True)
        self.assertTrue(GUARD.finalize_cleanup(receipt,gpu_processes=(foreign,),**kwargs)['cleanup_verified'])
        self.assertFalse(GUARD.finalize_cleanup(receipt,gpu_processes=(own,foreign),**kwargs)['cleanup_verified'])
if __name__=='__main__':unittest.main()
