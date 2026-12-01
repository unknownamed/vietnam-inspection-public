"""Server-owned confirmed Thread ROI -> one original7B query -> fixed CPU type head.

No model/query runs on import or registration. Existing products remain separate.
Reports verify retained original bindings without another model call.
"""
from pathlib import Path
from types import ModuleType
from threading import Lock
from uuid import UUID,uuid4
from copy import deepcopy
import json,os,sys,time
from . import thread_context25_type_v1 as core
from .thread_context25_type_query_verifier_v1 import ClosedThreadQueryVerifier,ROOT,SOURCE_PINS,read,doc,pin,require,sha

PARENT='tools/run-lab-thread-context25-type-query1-v1.py'
RUNTIME=ROOT/'runtime/thread-context25-type-query1-v1'
QA=ROOT/'qa-output/thread-context25-type-query1-v1'
_QUERY_LOCK=Lock()

def save(path,value=None,raw=None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    data=raw if raw is not None else (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    return pin(path)

def two(ref):return {k:ref[k] for k in ('path','sha256')}

class ThreadContext25TypeEngine:
    def __init__(self,*,data_dir,source_freeze):
        self.data_dir=Path(data_dir).resolve()
        require(self.data_dir.is_relative_to(ROOT/'runtime') or self.data_dir.is_relative_to(ROOT/'qa-output'),'private_server_data_root')
        self.verifier=ClosedThreadQueryVerifier(source_freeze)
        self.static=self.verifier.static;self.source_pin=self.verifier.static_pin
        self.last=None;self._torch=None;self._state=None;self._dll=None
        names={str((ROOT/r['path']).resolve()) for r in self.static['source_pins']}
        required=[Path(__file__),ROOT/'mnc_harness/thread_context25_type_query_verifier_v1.py',ROOT/core.PROFILE,ROOT/'mnc_harness/thread_context25_type_v1.py']
        require(all(str(p.resolve()) in names for p in required),'engine_and_core_registered')
        self.verify_sources()

    def verify_sources(self):
        self.verifier.verify_sources()
        require(os.environ.get('CUDA_VISIBLE_DEVICES')=='','server_CPU_only')
        require(not (RUNTIME/'STOP').exists() and not (QA/'STOP').exists(),'our_session_STOP')

    def _confirmed_input(self,snapshot,crop_png,crop_binding):
        snapshot=deepcopy(snapshot)
        identity=snapshot['inspection_id'];require(str(UUID(identity))==identity,'canonical_inspection_UUID')
        path=self.data_dir/identity/'original.png'
        require(path.parent.parent==self.data_dir and not path.is_symlink() and not path.parent.is_symlink(),'server_owned_original_path')
        original=read(path,snapshot['image_sha256'])
        actual_png,actual_binding=core.prepare_confirmed_crop(original,snapshot)
        require(actual_png==crop_png and actual_binding==crop_binding,'confirmed_original_to_actual_crop')
        require(snapshot['image_size']==[2448,2048],'measured_Thread_original_size')
        return snapshot

    def _parent(self):
        raw=read(PARENT,SOURCE_PINS[PARENT]);m=ModuleType('_Thread_QUERY1_'+uuid4().hex);m.__file__=str(ROOT/PARENT)
        exec(compile(raw,m.__file__,'exec'),m.__dict__);return m

    def _head(self):
        if self._state is None:
            site=ROOT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'
            sys.path.insert(0,str(site));self._dll=os.add_dll_directory(str(site/'torch/lib'))
            import torch
            require(Path(torch.__file__).resolve()==site/'torch/__init__.py','registered_CPU_Torch_origin')
            torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
            profile_ref=next(r for r in self.static['source_pins'] if Path(r['path']).name=='thread-context25-type-v1.json')
            profile=core.load_profile(ROOT,profile_ref['sha256'])
            self._state=core.load_checkpoint(ROOT,profile,torch=torch);self._torch=torch
        return self._torch,self._state

    def inspect(self,snapshot,crop_png,crop_binding):
        require(_QUERY_LOCK.acquire(False),'one_private_query_at_a_time')
        active=None;session=None;clean=False;self.last=None
        try:
            self.verify_sources();snapshot=self._confirmed_input(snapshot,crop_png,crop_binding)
            session=str(uuid4());request_sha=core.sha(core.canonical(snapshot))
            save(self.data_dir/snapshot['inspection_id']/('query-once-'+request_sha+'.json'),{'session_id':session,'request_sha256':request_sha,'automatic_retry':False,'source_registration':self.source_pin})
            local=RUNTIME/session;qa=QA/session
            local.mkdir(parents=True,exist_ok=False);qa.mkdir(parents=True,exist_ok=False)
            # An uncertain claim is preserved, never removed merely because a PID vanished.
            active=save(RUNTIME/'active-query-claim.json',{'session_id':session,'server_PID':os.getpid(),'created_unix_ns':time.time_ns(),'source_registration':self.source_pin})
            save(local/'crop.png',raw=crop_png);request=save(local/'operator-request.json',snapshot);cropped=save(local/'crop-binding.json',crop_binding)
            request_sha=core.sha(core.canonical(snapshot))
            cohort={'schema_version':1,'role':'THREAD_CONTEXT25_CONFIRMED_ROI_QUERY_V1','request':two(request),'request_sha256':request_sha,
                    'crop_binding':two(cropped),'crop_binding_sha256':crop_binding['binding_sha256'],
                    'width':512,'height':512,'encoded_crop_sha256':crop_binding['PNG_sha256'],'raw_RGB_sha256':crop_binding['resized_RGB_sha256']}
            cohort_pin=save(local/'cohort.json',cohort)
            sample=core.sha(core.canonical({'request':request_sha,'crop_binding':crop_binding['binding_sha256']}))
            inputs={'schema_version':1,'cohort_sha256':cohort_pin['sha256'],'samples':[{'role':'QUERY','sample_id':sample,'image_path':str(local/'crop.png'),
                    'image_sha256':crop_binding['PNG_sha256'],'decoded_pixel_sha256':crop_binding['resized_RGB_sha256'],'width':512,'height':512}]}
            input_pin=save(local/'inputs.json',inputs)
            broker=save(local/'binding.json',{'schema_version':1,'purpose':'server_owned_Thread_context25_QUERY1_v1','session_id':session,'inputs':two(input_pin),'cohort':two(cohort_pin)})
            sources=deepcopy(self.static['source_pins'])
            for name in ('crop.png','operator-request.json','crop-binding.json','cohort.json','inputs.json','binding.json'):sources.append(pin(local/name))
            frozen=save(qa/'source-freeze.json',{'schema_version':1,'review_state':'Root_reviewed_frozen','static_registration':two(self.source_pin),
                  'dynamic_data':'server_owned_original_Thread_confirmed_snapshot_and_exact_context25_crop_only','source_pins':sources})
            self.last={'session_id':session,'state':'preparing','request_sha256':request_sha,'source_freeze':frozen,'broker':broker}
            parent=self._parent();parent.configure(broker['path']);prepared=parent.prepare(frozen['path']);self.last['prepared']=prepared
            if prepared['state']!='prepared_no_compute':
                prep=doc(prepared['receipt']['path'],prepared['receipt']['sha256'])
                clean=prep.get('compute_started') is False and prep.get('ssh_connection_closed') is True
                require(False,'current_resource_or_input_admission_failed_no_retry')
            self.last['state']='executing';execution=parent.execute(frozen['path']);self.last['execution']=execution
            closed=doc(execution['receipt']['path'],execution['receipt']['sha256'])
            clean=closed['cleanup_verified'] is closed['source_post_verified'] is closed['ssh_connection_closed'] is True
            require(execution['state']=='complete_unscored' and clean,'owned_query_not_closed_or_qualified')
            verified=self.verifier.verify(execution['receipt'],snapshot,crop_binding)
            torch,state=self._head();score=core.score_feature(verified['feature_bytes'],torch=torch,head_state=state)
            private=save(qa/'CPU-type-score.json',{'core_score':score,'snapshot':snapshot,'crop_binding':crop_binding,'source_registration':self.source_pin,
                    'owned_receipt':execution['receipt'],'session_id':session,'new_7B_forwards':1,'CPU_head_forwards':1,'optimizer_updates':0})
            result={'role':'THREAD_CONTEXT25_CONDITIONAL_TYPE_OWNED_RESULT_V1','request_sha256':request_sha,'crop_binding_sha256':crop_binding['binding_sha256'],
                    'feature_sha256':verified['feature_sha256'],'head_state_sha256':core.STATE_SHA,'checkpoint_sha256':core.HEAD_SHA,
                    'type_code':score['type_code'],'source_type_id':score['source_type_id'],'owned_query_verified':True,'owned_receipt':execution['receipt'],
                    'evidence':{'session_id':session,'private_CPU_score':private,'source_registration':self.source_pin,'worker_RGB_sha256':verified['worker_RGB_sha256'],
                       'patch_feature_sha256':verified['patch_feature_sha256'],'new_7B_forwards':1,'CPU_head_forwards':1,'optimizer_updates':0},
                    'probability':None,'confidence':None,'normal':None,'automatic_localization':None,'end_to_end_type_performance':None}
            retained=save(qa/'conditional-type-result.json',result);self.last.update(state='complete_owned_conditional_type_query',result=retained,cleanup_verified=True)
            self.verify_result(result,snapshot,crop_binding)
            return result
        except BaseException as error:
            if session is not None and not clean and not (RUNTIME/session/'execute-once-claim.json').exists():
                prepared_path=RUNTIME/session/'prepared.json'
                if prepared_path.exists():
                    before_compute=doc(prepared_path)
                    clean=(before_compute.get('compute_started') is False and before_compute.get('ssh_connection_closed') is True
                           and before_compute.get('state') in ('prepared_no_compute','preparation_failed'))
            if session is not None:
                if self.last is None:self.last={'session_id':session,'state':'broker_failed_before_prepare'}
                self.last.update(state='failed_preserved_not_performance_zero',error_type=type(error).__name__)
                save(QA/session/'conditional-type-failure.json',self.last)
            raise
        finally:
            if active is not None and clean:
                require(pin(RUNTIME/'active-query-claim.json')==active,'exact_active_claim_before_release')
                os.rename(RUNTIME/'active-query-claim.json',QA/session/'loader-claim-closed.json')
            _QUERY_LOCK.release()

    def verify_result(self,result,snapshot,crop_binding):
        """No head/backbone inference. Original confirmation remains valid as history."""
        self.verify_sources()
        require(result['role']=='THREAD_CONTEXT25_CONDITIONAL_TYPE_OWNED_RESULT_V1' and result['owned_query_verified'] is True,'owned_type_role')
        session=result['evidence']['session_id'];require(str(UUID(session))==session,'retained_session_UUID')
        folder=QA/session;retained=doc(folder/'conditional-type-result.json')
        require(retained==result and result['request_sha256']==core.sha(core.canonical(snapshot)) and result['crop_binding_sha256']==crop_binding['binding_sha256'],'retained_type_snapshot')
        self._confirmed_input(snapshot,read(RUNTIME/session/'crop.png',crop_binding['PNG_sha256']),crop_binding)
        score_ref=result['evidence']['private_CPU_score'];require(Path(score_ref['path']).resolve()==folder/'CPU-type-score.json' and pin(score_ref['path'])==score_ref,'retained_CPU_score_pin')
        private=doc(score_ref['path'],score_ref['sha256']);score=private['core_score']
        require(private['snapshot']==snapshot and private['crop_binding']==crop_binding and private['source_registration']==self.source_pin and private['owned_receipt']==result['owned_receipt']
                and private['new_7B_forwards']==private['CPU_head_forwards']==1 and private['optimizer_updates']==0,'same_private_closed_type_evidence')
        verified=self.verifier.verify(result['owned_receipt'],snapshot,crop_binding)
        require(result['feature_sha256']==score['feature_sha256']==verified['feature_sha256'] and result['checkpoint_sha256']==score['checkpoint_sha256']==core.HEAD_SHA
                and result['head_state_sha256']==score['head_state_sha256']==core.STATE_SHA and result['type_code']==score['type_code']==core.TYPES[result['source_type_id']]
                and result['source_type_id']==score['source_type_id'],'same_closed_head_and_feature')
        require(all(result[k] is None for k in ('probability','confidence','normal','automatic_localization','end_to_end_type_performance')),'null_unmeasured_capabilities')
        logits=score['raw_logits_internal_not_probabilities'];require(result['source_type_id']==(0 if logits[0]>=logits[1] else 1),'original_argmax_not_probability')
        return None
