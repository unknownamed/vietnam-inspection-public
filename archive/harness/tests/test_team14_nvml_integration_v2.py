"""Finite fake qualification; run only in Root's reviewed isolated WindowsJob.

Loads selected pinned-review candidate AST definitions, never imports production
modules, native DLL, GPU frameworks, worker or HTTP transport. No actual preload.
"""
import ast
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from urllib.error import HTTPError, URLError

ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'mnc_harness/team_amf_anmf_runner_v14.py'
OWNER=ROOT/'profiles/reviewed-team-AMF-ANMF-session-v14/run-owned-team-session-v14.py'
SOURCE_PINS={
    RUNNER:('42c4867076ba1354c7dae38995f35ea99acb0c917332fe9cfee207f1cd026638',35633),
    OWNER:('847099ff3e6f71e1bc3a5d97bcf7eec68b17c73a6e2f72cefd5aabccd0b0fc02',17430),
}


def require(ok,code):
    if ok is not True:raise ValueError(code)


def definitions(path,names,namespace,methods=None):
    raw=path.read_bytes();expected_sha,expected_bytes=SOURCE_PINS[path]
    require(len(raw)==expected_bytes and hashlib.sha256(raw).hexdigest()==expected_sha,'HIGH_reviewed_candidate_raw_pin')
    tree=ast.parse(raw,filename=str(path))
    selected=[]
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.ClassDef))and node.name in names:
            if methods is not None and isinstance(node,ast.ClassDef):
                node.body=[child for child in node.body if isinstance(child,ast.FunctionDef)and child.name in methods]
            selected.append(node)
    require({node.name for node in selected}==set(names),'exact_fixture_definitions')
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec'),namespace)
    return namespace


class Team14ClosureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.events=[];self.receipts=[]
        def save(path,value):
            self.receipts.append((Path(path).name,copy.deepcopy(value)))
            return {'fixture_receipt':Path(path).name}
        ns={'ROOT':Path(self.temp.name),'RLock':threading.RLock,'current_thread':threading.current_thread,
            'save':save,'validate_typed_runtime':lambda *_:None,'require':require,
            'time':SimpleNamespace(monotonic=lambda:124.0,sleep=lambda _:None),
            'available':lambda:3*1024**3}
        definitions(RUNNER,{'WarmWorker'},ns,{'retire','_close_own_gpu_sampler','_gpu_snapshot','_sample_protection'})
        self.ns=ns;self.worker=object.__new__(ns['WarmWorker']);w=self.worker
        w.lock=threading.RLock();w.stop_monitor=threading.Event();w.retirement_done=threading.Event()
        w.retirement_ref=None;w.phase='preloading';w.owner='fixture-owner';w.worker_id='fixture-worker'
        w.directory=Path(self.temp.name)/'owned';w.monitor_failure=None;w.source_qualification_ref=None;w.last_source_proof=None
        w.registration=SimpleNamespace(ref={'fixture':'registration'},data={},verify=lambda **_:self.events.append('source_post'))
        w.job=None;w.monitor=SimpleNamespace(ident=1,join=lambda:self.events.append('monitor_join'))
        w.held_sources=SimpleNamespace(release_after_worker_closed=lambda flag:self.events.append('source_release')or {'closed':flag})
        w._release_preload_claim=lambda _:self.events.append('claim_release')
        w.gpu_sampler_initialization_attempted=True
        w.gpu_sampler=SimpleNamespace(close=lambda:self.events.append('NVML_close'))

    def receipt(self):
        return next(value for name,value in reversed(self.receipts)if name=='retirement.json')

    def test_success_join_native_source_claim_order(self):
        self.worker.retire('fixture')
        r=self.receipt();self.assertTrue(r['resource_closure_verified']);self.assertEqual(self.worker.phase,'retired')
        order=[self.events.index(x)for x in('monitor_join','NVML_close','source_release','claim_release')]
        self.assertEqual(order,sorted(order));self.assertTrue(self.worker.retirement_done.is_set())

    def test_close_failure_retains_claim_and_held_sources(self):
        def fail():self.events.append('NVML_close');raise OSError('fake_shutdown_failure')
        self.worker.gpu_sampler.close=fail;self.worker.retire('fixture')
        r=self.receipt();self.assertTrue(r['worker_resource_closure_verified']);self.assertFalse(r['resource_closure_verified'])
        self.assertEqual(self.worker.phase,'blocked_retirement_unverified')
        self.assertNotIn('claim_release',self.events);self.assertNotIn('source_release',self.events)

    def test_constructor_attempt_without_reference_is_unknown(self):
        self.worker.gpu_sampler=None;self.worker.retire('fixture')
        r=self.receipt();self.assertFalse(r['own_NVML_closure']['reference_not_created'])
        self.assertTrue(r['own_NVML_closure']['constructor_cleanup_unknown']);self.assertFalse(r['resource_closure_verified'])
        self.assertNotIn('claim_release',self.events);self.assertNotIn('source_release',self.events)

    def test_no_initialization_attempt_can_close_without_reference(self):
        self.worker.gpu_sampler=None;self.worker.gpu_sampler_initialization_attempted=False
        self.worker.retire('fixture');self.assertTrue(self.receipt()['resource_closure_verified'])

    def test_half_second_unknown_does_not_publish_or_refresh_frame(self):
        w=self.worker;calls=[]
        def unknown(uuid,timeout):calls.append((uuid,timeout));raise TimeoutError('fake_NVML_unknown')
        w.gpu_sampler=SimpleNamespace(gpu_snapshot=unknown,last_observation={'known':False})
        w.registration.data={'local_gpu_uuid':'GPU-fixture'}
        w.last_resource_verified_monotonic=123.0;w.last_source_verified_monotonic=123.0
        w._frame_stamp=lambda:123.0;w._stage=lambda _:None;w._checkpoint=lambda **_:124.0
        with self.assertRaises(TimeoutError):w._sample_protection()
        self.assertEqual(calls,[('GPU-fixture',.5)])
        self.assertIsNone(w._candidate_observation);self.assertEqual(w.last_GPU_observation,{'known':False})
        self.assertEqual((w.last_resource_verified_monotonic,w.last_source_verified_monotonic),(123.0,123.0))
        self.assertNotIn('source_release',self.events)


class Team14PreloadWaitTests(unittest.TestCase):
    def setUp(self):
        self.posts=[];self.responses=[];self.gets=[];self.sid='fixture-owned-session'
        def post(route):self.posts.append(route);raise TimeoutError('fake_admitted_response_wait')
        def urlopen(url,timeout):
            self.gets.append((url,timeout));value=self.responses.pop(0)
            if isinstance(value,Exception):raise value
            raw=json.dumps(value).encode()
            return SimpleNamespaceContext(url,raw)
        self.ns={'HTTPError':HTTPError,'URLError':URLError,'json':json,'require':require,'post':post,'urlopen':urlopen}
        definitions(OWNER,{'PreloadObservationPending','transport_wait','read_preload_config','observe_preload'},self.ns)
        self.submission={'submitted':False}

    def status(self,phase):return {'owner_session_id':self.sid,'phase':phase,'model_ready':phase=='ready'}

    def test_post_timeout_reconnects_preloading_then_ready_without_stop(self):
        self.responses=[self.status('preloading'),self.status('ready')]
        observe=self.ns['observe_preload']
        self.assertEqual(observe(self.submission,self.sid)['phase'],'preloading')
        self.assertTrue(observe(self.submission,self.sid)['model_ready'])
        self.assertEqual(self.posts,['/_TeamWarmSession/'+self.sid+'/preload'])
        self.assertEqual(self.submission['state'],'attempted_response_pending')
        self.assertEqual([timeout for _,timeout in self.gets],[3,3])
        self.assertNotIn('STOP',str(self.posts));self.assertNotIn('retire',str(self.posts))

    def test_status_wait_then_ready_never_reposts(self):
        self.responses=[TimeoutError('fake_status_wait'),self.status('ready')]
        with self.assertRaises(self.ns['PreloadObservationPending']):self.ns['observe_preload'](self.submission,self.sid)
        self.assertTrue(self.ns['observe_preload'](self.submission,self.sid)['model_ready'])
        self.assertEqual(len(self.posts),1)

    def test_config_wait_after_submission_is_pending_then_status_reconnect(self):
        self.submission['submitted']=True
        self.responses=[TimeoutError('fake_config_wait'),{'team_product_profile':{'products':['AMF','ANMF']}},self.status('ready')]
        with self.assertRaises(self.ns['PreloadObservationPending']):self.ns['read_preload_config'](self.submission)
        self.ns['read_preload_config'](self.submission)
        self.assertTrue(self.ns['observe_preload'](self.submission,self.sid)['model_ready']);self.assertEqual(self.posts,[])

    def test_nontransport_or_wrong_owner_stays_failure(self):
        self.assertFalse(self.ns['transport_wait'](ValueError('source_changed')))
        self.assertFalse(self.ns['transport_wait'](HTTPError('http://127.0.0.1:8903',423,'blocked',{},None)))
        self.responses=[{'owner_session_id':'different-owner','phase':'ready'}]
        with self.assertRaises(ValueError):self.ns['observe_preload'](self.submission,self.sid)
        self.assertEqual(len(self.posts),1)


class SimpleNamespaceContext:
    def __init__(self,url,raw):self.url=url;self.raw=raw;self.status=200
    def __enter__(self):return self
    def __exit__(self,*_):return False
    def geturl(self):return self.url
    def read(self,cap):return self.raw[:cap]


if __name__=='__main__':unittest.main()
