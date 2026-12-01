"""Atomic operator-image/revision journal, separate from release qualification.

The production verifier is a fixed concrete provider, never an HTTP callback.
An explicit fixture branch supports transaction tests and cannot enable a pilot.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
from threading import Lock
import time
from uuid import uuid4

from PIL import Image

from .contracts import Inspection
from .dfine_operator_contract import BACKEND,OPERATOR_FAMILY,SOURCE_FAMILY,ROOT,ROLE,canonical,digest,sha,validate_operator_request,validate_operator_receipt
from .model_port import AnalysisOutput,ModelRegistration
from .storage import Store,RevisionConflict,_now


def plain(path):
    path=Path(path).absolute()
    for item in (path,*path.parents):
        if item.is_symlink() or item.exists() and getattr(item.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('operator_store_path_alias')
    return path


def read_pin(path,expected,limit=128*1024):
    path=plain(path);before=path.lstat()
    if not path.is_file() or before.st_nlink!=1 or not 0<before.st_size<=limit or not sha(expected):
        raise ValueError('operator_store_artifact_invalid')
    raw=path.read_bytes();after=path.lstat();key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if key(before)!=key(after) or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('operator_store_artifact_changed')
    return raw


def image_identity(store,inspection):
    path=plain(store.image_path(inspection.id))
    if path!=plain(store.images)/(inspection.id+'.png') or not 0<path.stat().st_size<=64*1024**2:
        raise ValueError('operator_store_image_path_invalid')
    raw=path.read_bytes();encoded=hashlib.sha256(raw).hexdigest()
    with Image.open(io.BytesIO(raw)) as image:
        if (image.format!='PNG' or image.mode!='RGB' or getattr(image,'n_frames',1)!=1
                or image.size!=(inspection.image_width,inspection.image_height)
                or image.width>8192 or image.height>8192 or image.width*image.height>20_000_000
                or image.getexif().get(274) not in (None,1)):
            raise ValueError('operator_store_canonical_image_required')
        image.load();pixel=hashlib.sha256(('RGB:%dx%d:'%image.size).encode('ascii')+image.tobytes()).hexdigest()
    if hashlib.sha256(path.read_bytes()).hexdigest()!=encoded:
        raise ValueError('operator_store_image_changed')
    return path,{'image_sha256':encoded,'decoded_pixel_sha256':pixel,'width':inspection.image_width,'height':inspection.image_height}


@dataclass(frozen=True)
class OperatorAnalysisToken:
    token_id:str
    job_id:str
    inspection_id:str
    expected_revision:int
    inspection_snapshot_sha256:str
    registration_sha256:str
    request_sha256:str
    request:dict


class OperatorStoreJournal:
    """Store transactions only. This type does not qualify a model or executor."""
    def __init__(self,store:Store,*,verifier=None,explicit_fixture=False):
        if type(store) is not Store or type(explicit_fixture) is not bool:
            raise ValueError('operator_store_typed_store_required')
        self.store=store;self.verifier=verifier;self.explicit_fixture=explicit_fixture
        self._mutex=Lock();self._active=None
        root=plain(store.root);database=plain(store.db_path)
        if database!=root/'inspections.sqlite3':raise ValueError('operator_store_database_binding_invalid')
        with store._connection() as connection:
            connection.execute('BEGIN IMMEDIATE')
            connection.executescript('''
                CREATE TABLE IF NOT EXISTS operator_store_identity(id INTEGER PRIMARY KEY CHECK(id=1),store_uuid TEXT NOT NULL UNIQUE,binding TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS operator_execution_state(id INTEGER PRIMARY KEY CHECK(id=1),state TEXT NOT NULL,token_id TEXT,job_id TEXT);
                CREATE TABLE IF NOT EXISTS operator_execution_attempts(token_id TEXT PRIMARY KEY,job_id TEXT NOT NULL UNIQUE,inspection_id TEXT NOT NULL,expected_revision INTEGER NOT NULL,registration_sha256 TEXT NOT NULL,request TEXT NOT NULL,state TEXT NOT NULL,started_at REAL NOT NULL,ended_at REAL,evidence TEXT);
                CREATE TABLE IF NOT EXISTS operator_analysis_receipts(inspection_id TEXT NOT NULL,revision INTEGER NOT NULL,token_id TEXT NOT NULL UNIQUE,receipt TEXT NOT NULL,PRIMARY KEY(inspection_id,revision));
            ''')
            connection.execute('BEGIN IMMEDIATE')
            row=connection.execute('SELECT store_uuid,binding FROM operator_store_identity WHERE id=1').fetchone()
            if row is None:
                store_id=str(uuid4());binding={'schema_version':1,'store_uuid':store_id,'root':str(root),'database':str(database)}
                connection.execute('INSERT INTO operator_store_identity VALUES(1,?,?)',(store_id,canonical(binding).decode()))
            else:
                binding=json.loads(row['binding'])
                if binding!={'schema_version':1,'store_uuid':row['store_uuid'],'root':str(root),'database':str(database)}:
                    raise ValueError('operator_store_identity_changed')
            connection.execute("INSERT OR IGNORE INTO operator_execution_state VALUES(1,'idle',NULL,NULL)")
            connection.commit()
        self.binding=binding;self.binding_sha256=digest(binding)

    def _provider(self):
        if self.explicit_fixture:
            if self.verifier is None:raise ValueError('operator_store_explicit_fixture_verifier_required')
            return self.verifier
        from .dfine_operator_parent import ConcreteOperatorExecutionVerifier
        if type(self.verifier) is not ConcreteOperatorExecutionVerifier:
            raise ValueError('operator_store_concrete_verifier_required')
        self.verifier.verify_source_registration()
        return self.verifier

    def readiness(self):
        try:
            provider=self._provider();ready=not self.explicit_fixture and provider.readiness()['ready'] is True
        except (ImportError,ValueError,OSError,KeyError,TypeError,AttributeError):ready=False
        return {'ready':ready,'pilot_qualified':False,'factory_qualified':False,'reason':'ready' if ready else 'operator_scope_verifier_not_registered'}

    def begin(self,inspection_id,expected_revision,*,model:ModelRegistration,registration_sha256,catalog_sha256,inference_policy_sha256):
        provider=self._provider()
        if not self.explicit_fixture and provider.readiness().get('ready') is not True:
            raise ValueError('operator_store_production_verifier_not_ready')
        provider.validate_admission(model=model,registration_sha256=registration_sha256,catalog_sha256=catalog_sha256,
            inference_policy_sha256=inference_policy_sha256,store_binding_sha256=self.binding_sha256)
        if (type(expected_revision) is not int or expected_revision<1 or type(model) is not ModelRegistration
                or any(not sha(x) for x in (registration_sha256,catalog_sha256,inference_policy_sha256))
                or not sha(model.model_version) or not self._mutex.acquire(blocking=False)):
            raise ValueError('operator_store_analysis_not_ready')
        try:
            current=self.store.get_inspection(inspection_id)
            if current.revision!=expected_revision:raise RevisionConflict(expected_revision,current.revision)
            if current.product_family!=OPERATOR_FAMILY:raise ValueError('operator_store_uncovered_product_family')
            path,image=image_identity(self.store,current);job=str(uuid4());nonce=str(uuid4())
            sample_id=digest({'job_id':job,'nonce':nonce,'image':image})
            context={'job_id':job,'inspection_id':current.id,'expected_revision':current.revision,
                'store_binding_sha256':self.binding_sha256,'catalog_sha256':catalog_sha256,
                'source_product_family':SOURCE_FAMILY,'operator_product_family':OPERATOR_FAMILY,
                'model_id':model.model_id,'model_version':model.model_version,'checkpoint_sha256':model.model_version,
                'inference_policy_sha256':inference_policy_sha256,'request_nonce':nonce}
            request={'schema_version':1,'role':ROLE,'samples':[{'sample_id':sample_id,
                'image_path':ROOT+'/'+job+'/input/'+sample_id+'.image',**image}],'operator_context':context}
            validate_operator_request(request)
            token=OperatorAnalysisToken(str(uuid4()),job,current.id,current.revision,digest(current.model_dump(mode='json')),registration_sha256,digest(request),request)
            with self.store._connection() as connection:
                connection.execute('BEGIN IMMEDIATE')
                actual=Inspection.model_validate_json(self.store._row(connection,current.id)['document'])
                if digest(actual.model_dump(mode='json'))!=token.inspection_snapshot_sha256:
                    raise RevisionConflict(expected_revision,actual.revision)
                state=connection.execute('SELECT state FROM operator_execution_state WHERE id=1').fetchone()
                if state['state']!='idle':raise ValueError('operator_store_prior_execution_unverified')
                connection.execute("UPDATE operator_execution_state SET state='reserved',token_id=?,job_id=? WHERE id=1",(token.token_id,job))
                connection.execute('INSERT INTO operator_execution_attempts VALUES(?,?,?,?,?,?,?, ?,NULL,NULL)',
                    (token.token_id,job,current.id,current.revision,registration_sha256,canonical(request).decode(),'reserved',time.time()))
                connection.commit()
            self._active=token;return token
        except BaseException:
            self._mutex.release();raise

    def _token_integrity(self,token):
        if token is not self._active or digest(token.request)!=token.request_sha256:
            raise ValueError('operator_store_owned_request_changed')
        validate_operator_request(token.request)
        context=token.request['operator_context']
        if (context['job_id']!=token.job_id or context['inspection_id']!=token.inspection_id
                or context['expected_revision']!=token.expected_revision or context['store_binding_sha256']!=self.binding_sha256):
            raise ValueError('operator_store_owned_request_changed')

    def mark_dispatched(self,token):
        self._token_integrity(token)
        with self.store._connection() as connection:
            connection.execute('BEGIN IMMEDIATE');row=connection.execute('SELECT * FROM operator_execution_state WHERE id=1').fetchone()
            if (row['state'],row['token_id'],row['job_id'])!=('reserved',token.token_id,token.job_id):
                raise ValueError('operator_store_execution_identity_changed')
            connection.execute("UPDATE operator_execution_state SET state='dispatched' WHERE id=1")
            connection.execute("UPDATE operator_execution_attempts SET state='dispatched' WHERE token_id=?",(token.token_id,));connection.commit()

    def commit(self,token,artifacts):
        self._token_integrity(token)
        provider=self._provider()
        proof=provider.verify_execution(artifacts,request=token.request,registration_sha256=token.registration_sha256)
        receipt,output=proof['receipt'],proof['output'];validate_operator_receipt(receipt,token.request)
        pin=proof['receipt_pin']
        if type(pin) is not dict or set(pin)!={'path','sha256'}:
            raise ValueError('operator_store_actual_receipt_pin_required')
        receipt_path=plain(pin['path'])
        if (receipt_path.name!='receipt.json' or receipt_path.parent.name!=token.job_id
                or receipt_path.parent.parent!=plain(provider.runtime_root)
                or canonical(json.loads(read_pin(receipt_path,pin['sha256'])))!=canonical(receipt)):
            raise ValueError('operator_store_actual_receipt_binding_invalid')
        if (type(output) is not AnalysisOutput or receipt['state']!='succeeded_and_cleanup_verified'
                or receipt['registration_sha256']!=token.registration_sha256 or output.model_id!=token.request['operator_context']['model_id']
                or output.model_version!=token.request['operator_context']['model_version']
                or any(f.origin!='model' or f.confidence is not None for f in output.findings)):
            raise ValueError('operator_store_actual_result_binding_invalid')
        store=self.store
        with store._connection() as connection:
            connection.execute('BEGIN IMMEDIATE');state=connection.execute('SELECT * FROM operator_execution_state WHERE id=1').fetchone()
            if (state['state'],state['token_id'],state['job_id'])!=('dispatched',token.token_id,token.job_id):
                raise ValueError('operator_store_execution_identity_changed')
            current=Inspection.model_validate_json(store._row(connection,token.inspection_id)['document'])
            if current.revision!=token.expected_revision:raise RevisionConflict(token.expected_revision,current.revision)
            if digest(current.model_dump(mode='json'))!=token.inspection_snapshot_sha256:
                raise ValueError('operator_store_inspection_snapshot_changed')
            _,image=image_identity(store,current)
            if image!=receipt['image']:raise ValueError('operator_store_image_changed')
            document=current.model_dump(mode='json');document.update(findings=[f.model_dump(mode='json') for f in output.findings],
                model_id=output.model_id,model_version=output.model_version,status='analyzed',review_decision='pending',
                reviewer=None,review_note=None,revision=current.revision+1,updated_at=_now())
            updated=Inspection.model_validate(document)
            retained={'schema_version':1,'purpose':'operator_store_analysis_commit_v1','store_binding':self.binding,
                'store_binding_sha256':self.binding_sha256,'inspection_id':current.id,'expected_revision':current.revision,
                'revision':updated.revision,'token_id':token.token_id,'job_id':token.job_id,'role':ROLE,
                'registration_sha256':token.registration_sha256,'request_sha256':digest(token.request),'execution_receipt':proof['receipt_pin'],
                'analysis_sha256':digest(output.model_dump(mode='json')),'snapshot_sha256':digest(updated.model_dump(mode='json')),
                'image':image,'confidence':None,'calibration':None,'factory_qualified':False}
            cursor=connection.execute('UPDATE inspections SET revision=?,document=? WHERE id=? AND revision=?',
                (updated.revision,updated.model_dump_json(),current.id,current.revision))
            if cursor.rowcount!=1:raise RevisionConflict(current.revision,store._row(connection,current.id)['revision'])
            store._history_entry(connection,updated,'operator_analysis_replaced')
            connection.execute('INSERT INTO operator_analysis_receipts VALUES(?,?,?,?)',
                (current.id,updated.revision,token.token_id,canonical(retained).decode()))
            connection.execute("UPDATE operator_execution_attempts SET state='succeeded',ended_at=?,evidence=? WHERE token_id=?",
                (time.time(),canonical(retained).decode(),token.token_id))
            connection.execute("UPDATE operator_execution_state SET state='idle',token_id=NULL,job_id=NULL WHERE id=1")
            connection.commit()
        self._active=None;self._mutex.release();return updated

    def abort(self,token,artifacts=None):
        if token is not self._active:return
        safe=False;proof=None
        try:
            with self.store._connection() as connection:
                row=connection.execute('SELECT state,token_id,job_id FROM operator_execution_state WHERE id=1').fetchone()
            if tuple(row)[1:]!=(token.token_id,token.job_id):raise ValueError('operator_store_execution_identity_changed')
            if tuple(row)!=('reserved',token.token_id,token.job_id):
                if artifacts is not None:
                    try:
                        proof=self._provider().verify_cleanup(artifacts,request=token.request,registration_sha256=token.registration_sha256)
                        safe=proof.get('cleanup_verified') is True
                    except Exception as error:proof={'cleanup_verified':None,'error_type':type(error).__name__}
            else:safe=True
            with self.store._connection() as connection:
                connection.execute('BEGIN IMMEDIATE')
                row=connection.execute('SELECT token_id,job_id FROM operator_execution_state WHERE id=1').fetchone()
                if tuple(row)!=(token.token_id,token.job_id):raise ValueError('operator_store_execution_identity_changed')
                connection.execute('UPDATE operator_execution_state SET state=?,token_id=?,job_id=? WHERE id=1',
                    ('idle' if safe else 'blocked',None if safe else token.token_id,None if safe else token.job_id))
                connection.execute('UPDATE operator_execution_attempts SET state=?,ended_at=?,evidence=? WHERE token_id=?',
                    ('failed_cleanup_verified' if safe else 'cleanup_unverified',time.time(),None if proof is None else canonical(proof).decode(),token.token_id))
                connection.commit()
        finally:self._active=None;self._mutex.release()

    def history_receipts(self,inspection_id):
        with self.store._connection() as connection:
            rows=connection.execute('SELECT revision,receipt FROM operator_analysis_receipts WHERE inspection_id=? ORDER BY revision',(inspection_id,)).fetchall()
        result=[]
        for row in rows:
            value=json.loads(row['receipt']);pin=value['execution_receipt'];read_pin(pin['path'],pin['sha256'])
            if value['store_binding_sha256']!=self.binding_sha256 or value['inspection_id']!=inspection_id or value['revision']!=row['revision']:
                raise ValueError('operator_store_history_binding_changed')
            result.append(value)
        return result
