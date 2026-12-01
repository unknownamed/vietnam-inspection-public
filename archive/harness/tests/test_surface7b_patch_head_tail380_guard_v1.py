"""Only new active-loop scheduling/capture delta; no SSH, tensor or model."""
from pathlib import Path
from types import ModuleType
import hashlib,math,sys,unittest

ROOT=Path(__file__).resolve().parents[1]
PATH=ROOT/'mnc_harness/dinov3_7b_surface_patch_head_tail380_guard_v1.py'
G=ModuleType('_surface_tail380_guard_delta_test');G.__file__=str(PATH);sys.modules[G.__name__]=G
exec(compile(PATH.read_bytes(),str(PATH),'exec'),G.__dict__)
N=G.load_namespace(ROOT/G.BASE[0],PATH)

class ActiveTimingDelta(unittest.TestCase):
 def test_final_actual_worker_SHA_binding(self):
  expected=hashlib.sha256((ROOT/'tools/lab-dinov3-7b-surface-patch-head-tail380-v1.py').read_bytes()).hexdigest()
  self.assertNotEqual(expected,'0'*64)
  self.assertEqual(G.WORKER_SHA256,expected)
  self.assertEqual(N.TRAINING_WORKER_SHA256,expected)
 def test_scheduling_jitter_above_old_half_second_is_bounded(self):
  r={}
  for gap in (.1,.49,.75,1.99,2.0):G._active_loop_gap(r,gap,phase='synthetic_active')
  self.assertEqual(r['scoped_active_loop_timing']['observed_max_active_gap_seconds'],2.0)
  self.assertEqual(r['scoped_active_loop_timing']['original_failed_gap_seconds'],None)
 def test_above_two_seconds_records_actual_then_stops(self):
  r={}
  with self.assertRaisesRegex(ValueError,'active_monitor_gap'):G._active_loop_gap(r,2.001,phase='synthetic_active')
  self.assertEqual(r['scoped_active_loop_timing']['failed_actual_gap_seconds'],2.001)
 def test_negative_nonfinite_and_bool_gap_fail_closed(self):
  for gap in (-.01,math.nan,math.inf,True):
   with self.subTest(gap=gap),self.assertRaises(ValueError):G._active_loop_gap({},gap,phase='synthetic')
 def test_fresh_capture_half_second_boundary_passes(self):
  r={};G._fresh_resource_capture(r,10.0,10.5,10.25)
  self.assertEqual(r['scoped_active_loop_timing']['observed_max_resource_capture_seconds'],.5)
 def test_resource_capture_over_half_second_stops_with_actual(self):
  r={}
  with self.assertRaisesRegex(ValueError,'active_monitor_read_gap'):G._fresh_resource_capture(r,0.0,.50001,.49)
  self.assertAlmostEqual(r['scoped_active_loop_timing']['failed_actual_resource_capture_seconds'],.50001)
 def test_snapshot_age_is_not_relaxed_to_two_seconds(self):
  with self.assertRaisesRegex(ValueError,'active_monitor_read_gap'):G._fresh_resource_capture({},10,10.4,9.89)
 def test_clock_reverse_fails_closed(self):
  with self.assertRaisesRegex(ValueError,'active_monitor_read_gap'):G._fresh_resource_capture({},11,10.5,10.4)
 def test_actual_guard_calls_both_scoped_checks(self):
  self.assertIn('_scoped_active_loop_gap',N.run_guardian.__code__.co_names)
  self.assertIn('_scoped_fresh_resource_capture',N.run_guardian.__code__.co_names)
  self.assertIs(N._scoped_active_loop_gap,G._active_loop_gap)
  self.assertIs(N._scoped_fresh_resource_capture,G._fresh_resource_capture)
 def test_original_freshness_constant_and_exact_GPU3_remain(self):
  self.assertEqual(N.TRAINING_MAX_AUDIT_GAP_SECONDS,.5)
  self.assertEqual(G.ACTIVE_RESOURCE_CAPTURE_MAX_SECONDS,.5)
  self.assertEqual(G.FINITE_FORWARD_COUNT,380)
  self.assertEqual(N.TRAINING_SCOPE,'dinov3_7B_Surface_native1024_bbox_patch_head_tail380_v1')
  self.assertEqual(N.QUIESCENCE_GPU_UUID,'GPU-00000000-0000-4000-8000-10eaa1d94080')
 def test_active_Casting_GPU2_is_not_an_owned_exit_target(self):
  other=N.GpuProcess(gpu_uuid='GPU-00000000-0000-4000-8000-0e268598bb1e',pid=200,uid=1015,start_ticks=20,used_mib=15000)
  receipt=dict(owned_identity_keys=[[100,1015,10]],worker_cleanup_verified=True,gpu_uuid=G.GPU_UUID)
  got=N.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=(other,),guardian_identity_absent=True,gpu_telemetry_complete=True)
  self.assertTrue(got['cleanup_verified']);self.assertEqual(got['remaining_owned_gpu_processes'],0)
 def test_own_GPU3_residue_still_blocks_exit(self):
  own=N.GpuProcess(gpu_uuid=G.GPU_UUID,pid=100,uid=1015,start_ticks=10,used_mib=15000)
  receipt=dict(owned_identity_keys=[[100,1015,10]],worker_cleanup_verified=True,gpu_uuid=G.GPU_UUID)
  got=N.finalize_cleanup(receipt,unit_inactive=True,cgroup_members=[],gpu_processes=(own,),guardian_identity_absent=True,gpu_telemetry_complete=True)
  self.assertFalse(got['cleanup_verified'])
 def test_RAM_PSI_poll_and_no_total_wall_policy_unchanged(self):
  p=N.GuardPolicy(shared_authorized_ref='synthetic_only',mode='shared_training',reviewed_candidate_scope=G.SCOPE,cpu_cores=4,
   memory_max_bytes=40*1024**3,host_memory_reserve_bytes=32*1024**3,gpu_budget_mib=20480,gpu_context_reserve_mib=1024,
   gpu_free_reserve_mib=8192,gpu_fraction=.42,lease_ttl_seconds=5,max_runtime_seconds=3600,poll_seconds=.1)
  self.assertEqual(p.max_memory_psi_full_avg10,.5);self.assertEqual(p.poll_seconds,.1)
  self.assertEqual(p.host_memory_reserve_bytes,32*1024**3);self.assertEqual(p.memory_max_bytes,40*1024**3)

if __name__=='__main__':unittest.main()
