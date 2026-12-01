"""Model-neutral product seam with one concrete reviewed local backend.

The inspection UI receives suspected regions and a missing confidence. Raw
model scores and resource/provenance evidence stay in the retained journal.
"""
from __future__ import annotations
import json
from pathlib import Path
from threading import Lock
import time
from uuid import uuid4

from .catalog import PRODUCT_FAMILIES
from .contracts import Inspection
from .local_operator_wire import (BACKEND,OPERATOR_FAMILY,ROLE,canonical,digest,validate_request)
from .model_port import AnalysisOutput
from .operator_store import image_identity
from .storage import Store,RevisionConflict,_now

LABELS={'ko':'알루미늄 다이캐스팅 표면 · 공개 검증 범위',
        'vi':'Bề mặt nhôm đúc áp lực · Phạm vi kiểm chứng công khai'}
SCOPE_NOTES={'ko':'공개 표면 검증 범위 · 공장 검증 대기 · 작업자 검토 필요',
             'vi':'Phạm vi kiểm chứng bề mặt công khai · Chờ kiểm chứng tại nhà máy · Cần người vận hành xem xét'}

class LocalModelProvider:
    def __init__(self,registration_pin=None):
        from .local_patchcore_operator import LocalPatchcorePhotoExecutor
        self.executor=LocalPatchcorePhotoExecutor(registration_pin)
    def _executor(self):
        from .local_patchcore_operator import LocalPatchcorePhotoExecutor
        if type(self.executor) is not LocalPatchcorePhotoExecutor:
            raise ValueError('local_operator_concrete_executor_required')
        return self.executor
    def readiness(self):return self._executor().readiness()
    def catalog_entries(self):return [{'id':OPERATOR_FAMILY,'labels':dict(LABELS)}]
    def catalog_sha256(self):return digest(PRODUCT_FAMILIES+self.catalog_entries())
    def admission(self):
        executor=self._executor();registration,proof=executor.registration()
        return {'model':proof['model'],'registration_sha256':executor.registration_pin.sha256,
            'policy_sha256':registration.inference_policy_sha256,'catalog_sha256':self.catalog_sha256()}
    @property
    def runtime_root(self):return self._executor().runtime_root
    @property
    def last_receipt(self):return self._executor().last_receipt
    def execute(self,request,image_path):return self._executor().execute(request,image_path)
    def verify(self,receipt_pin,request):return self._executor().verify_execution(receipt_pin,request)

class LocalOperatorJournal:
    """Actual image/revision/receipt commit, independent of model raw scores."""
    def __init__(self,store,provider,*,explicit_fixture=False):
        if type(store) is not Store or type(explicit_fixture) is not bool:
            raise ValueError('local_operator_typed_store_required')
        if not explicit_fixture and type(provider) is not LocalModelProvider:
            raise ValueError('local_operator_registered_provider_required')
        self.store=store;self.provider=provider;self.explicit_fixture=explicit_fixture;self._lock=Lock()
        with store._connection() as c:
            c.executescript('''
                CREATE TABLE IF NOT EXISTS local_operator_identity(id INTEGER PRIMARY KEY CHECK(id=1),store_uuid TEXT NOT NULL,binding TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS local_operator_state(id INTEGER PRIMARY KEY CHECK(id=1),state TEXT NOT NULL,job_id TEXT);
                CREATE TABLE IF NOT EXISTS local_operator_attempts(job_id TEXT PRIMARY KEY,inspection_id TEXT NOT NULL,expected_revision INTEGER NOT NULL,request TEXT NOT NULL,state TEXT NOT NULL,started_at REAL NOT NULL,ended_at REAL,evidence TEXT);
                CREATE TABLE IF NOT EXISTS local_operator_receipts(inspection_id TEXT NOT NULL,revision INTEGER NOT NULL,receipt TEXT NOT NULL,PRIMARY KEY(inspection_id,revision));
            ''')
            c.execute('BEGIN IMMEDIATE');row=c.execute('SELECT * FROM local_operator_identity WHERE id=1').fetchone()
            if row is None:
                identity=str(uuid4());binding={'schema_version':1,'store_uuid':identity,'root':str(store.root.resolve()),'database':str(store.db_path.resolve())}
                c.execute('INSERT INTO local_operator_identity VALUES(1,?,?)',(identity,canonical(binding).decode()))
            else:
                binding=json.loads(row['binding'])
                if binding!={'schema_version':1,'store_uuid':row['store_uuid'],'root':str(store.root.resolve()),'database':str(store.db_path.resolve())}:
                    raise ValueError('local_operator_store_identity_changed')
            c.execute("INSERT OR IGNORE INTO local_operator_state VALUES(1,'idle',NULL)");c.commit()
        self.binding=binding
    def readiness(self):
        with self.store._connection() as c:state=c.execute('SELECT state FROM local_operator_state WHERE id=1').fetchone()['state']
        return {'ready':not self.explicit_fixture and state=='idle' and self.provider.readiness().get('ready') is True,
            'state':state,'factory_qualified':False,'confidence':None}
    def analyze(self,inspection_id,expected_revision):
        if type(expected_revision) is not int or expected_revision<1 or not self._lock.acquire(blocking=False):
            raise ValueError('local_operator_analysis_already_active')
        request=None;job=None;proof=None
        try:
            with self.store._connection() as c:
                if c.execute('SELECT state FROM local_operator_state WHERE id=1').fetchone()['state']!='idle':
                    raise ValueError('local_operator_prior_cleanup_not_verified')
            admission=self.provider.admission()  # Must qualify BEFORE reserve/dispatch.
            model=admission['model']
            current=self.store.get_inspection(inspection_id)
            if current.revision!=expected_revision:raise RevisionConflict(expected_revision,current.revision)
            if current.product_family!=OPERATOR_FAMILY or (current.image_width,current.image_height)!=(2448,2048):
                raise ValueError('local_operator_photo_product_scope_not_covered')
            image_path,image=image_identity(self.store,current);job=str(uuid4())
            context={'job_id':job,'inspection_id':current.id,'expected_revision':current.revision,
                'inspection_snapshot_sha256':digest(current.model_dump(mode='json')),'store_binding_sha256':digest(self.binding),
                'catalog_sha256':admission['catalog_sha256'],'registration_sha256':admission['registration_sha256'],
                'model_id':model.model_id,'model_version':model.model_version,'inference_policy_sha256':admission['policy_sha256'],
                'nonce':str(uuid4())}
            sample_id=digest({'context':context,'image':image})
            request={'schema_version':1,'role':ROLE,'operator_context':context,'samples':[
                {'sample_id':sample_id,'image_path':str(self.provider.runtime_root/job/'input'/(sample_id+'.image')),**image}]}
            validate_request(request)
            with self.store._connection() as c:
                c.execute('BEGIN IMMEDIATE');state=c.execute('SELECT * FROM local_operator_state WHERE id=1').fetchone()
                if state['state']!='idle':raise ValueError('local_operator_prior_cleanup_not_verified')
                actual=Inspection.model_validate_json(self.store._row(c,current.id)['document'])
                if actual.revision!=expected_revision:raise RevisionConflict(expected_revision,actual.revision)
                if digest(actual.model_dump(mode='json'))!=context['inspection_snapshot_sha256']:
                    raise ValueError('local_operator_inspection_changed')
                c.execute("UPDATE local_operator_state SET state='dispatched',job_id=? WHERE id=1",(job,))
                c.execute('INSERT INTO local_operator_attempts VALUES(?,?,?,?,?,?,NULL,NULL)',
                    (job,current.id,current.revision,canonical(request).decode(),'dispatched',time.time()));c.commit()
            proof=self.provider.execute(request,image_path)
            # Revalidate retained actual bytes; a return-shaped dictionary alone
            # cannot commit an analysis. Production verifier is exact concrete.
            proof=self.provider.verify(proof['receipt_pin'],request);output=proof['output']
            if (type(output) is not AnalysisOutput or (output.model_id,output.model_version)!=(model.model_id,model.model_version)
                    or any(f.origin!='model' or f.defect_type!='other' or f.confidence is not None for f in output.findings)):
                raise ValueError('local_operator_projection_changed')
            with self.store._connection() as c:
                c.execute('BEGIN IMMEDIATE');state=c.execute('SELECT * FROM local_operator_state WHERE id=1').fetchone()
                if (state['state'],state['job_id'])!=('dispatched',job):raise ValueError('local_operator_job_identity_changed')
                actual=Inspection.model_validate_json(self.store._row(c,current.id)['document'])
                if actual.revision!=expected_revision:raise RevisionConflict(expected_revision,actual.revision)
                if digest(actual.model_dump(mode='json'))!=context['inspection_snapshot_sha256']:
                    raise ValueError('local_operator_inspection_changed')
                _,after=image_identity(self.store,actual)
                if after!=image:raise ValueError('local_operator_photo_changed')
                document=actual.model_dump(mode='json');document.update(findings=[f.model_dump(mode='json') for f in output.findings],
                    model_id=model.model_id,model_version=model.model_version,status='analyzed',review_decision='pending',
                    reviewer=None,review_note=None,revision=actual.revision+1,updated_at=_now())
                updated=Inspection.model_validate(document)
                retained={'schema_version':1,'purpose':'local_operator_analysis_commit_v1','backend':BACKEND,'role':ROLE,
                    'store_binding':self.binding,'inspection_id':actual.id,'expected_revision':expected_revision,'revision':updated.revision,
                    'job_id':job,'request_sha256':digest(request),'registration_sha256':admission['registration_sha256'],
                    'catalog_sha256':admission['catalog_sha256'],'inference_policy_sha256':admission['policy_sha256'],
                    'execution_receipt':proof['receipt_pin'],'image':image,'analysis_sha256':digest(output.model_dump(mode='json')),
                    'snapshot_sha256':digest(updated.model_dump(mode='json')),'confidence':None,'calibration':None,'factory_qualified':False}
                cursor=c.execute('UPDATE inspections SET revision=?,document=? WHERE id=? AND revision=?',
                    (updated.revision,updated.model_dump_json(),actual.id,expected_revision))
                if cursor.rowcount!=1:raise RevisionConflict(expected_revision,self.store._row(c,actual.id)['revision'])
                self.store._history_entry(c,updated,'local_operator_analysis_replaced')
                c.execute('INSERT INTO local_operator_receipts VALUES(?,?,?)',(actual.id,updated.revision,canonical(retained).decode()))
                c.execute("UPDATE local_operator_attempts SET state='succeeded',ended_at=?,evidence=? WHERE job_id=?",
                    (time.time(),canonical(retained).decode(),job))
                c.execute("UPDATE local_operator_state SET state='idle',job_id=NULL WHERE id=1");c.commit()
            return updated
        except BaseException:
            if request is not None and job is not None:
                safe=False;evidence=None
                try:
                    from .local_patchcore_operator import read_pin
                    last=self.provider.last_receipt
                    if last is not None:
                        value=read_pin(last,8*1024**2)
                        if value.get('job_id')==job and value.get('request_sha256')==digest(request):
                            safe=(value.get('cleanup_verified') is True and value.get('gpu_cleanup_verified') is True
                                and type(value.get('remaining_processes')) is int and value['remaining_processes']==0)
                            evidence={'receipt':last,'cleanup_verified':safe}
                except Exception:pass
                with self.store._connection() as c:
                    c.execute('BEGIN IMMEDIATE');row=c.execute('SELECT * FROM local_operator_state WHERE id=1').fetchone()
                    if row['job_id']==job:
                        c.execute('UPDATE local_operator_state SET state=?,job_id=? WHERE id=1',('idle' if safe else 'blocked',None if safe else job))
                        c.execute('UPDATE local_operator_attempts SET state=?,ended_at=?,evidence=? WHERE job_id=?',
                            ('failed_cleanup_verified' if safe else 'cleanup_unknown',time.time(),canonical(evidence).decode(),job));c.commit()
            raise
        finally:self._lock.release()
    def history_receipts(self,inspection_id):
        with self.store._connection() as c:rows=c.execute('SELECT receipt FROM local_operator_receipts WHERE inspection_id=? ORDER BY revision',(inspection_id,)).fetchall()
        from .local_patchcore_operator import read_pin
        values=[]
        for row in rows:
            value=json.loads(row['receipt']);read_pin(value['execution_receipt'],8*1024**2)
            if value['store_binding']!=self.binding or value['inspection_id']!=inspection_id:
                raise ValueError('local_operator_history_identity_changed')
            values.append(value)
        return values
