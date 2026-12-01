"""Real SQLite/revision/image transactions with an explicit non-production verifier."""
from copy import deepcopy
import io
import json
from pathlib import Path

from PIL import Image
import pytest

from mnc_harness.contracts import Box,Finding,ReviewUpdate
from mnc_harness.dfine_operator_contract import OPERATOR_FAMILY,canonical,digest
from mnc_harness.model_port import AnalysisOutput,ModelRegistration
from mnc_harness.operator_store import OperatorStoreJournal,image_identity
from mnc_harness.storage import Store,RevisionConflict
from test_dfine_operator_contract import receipt


def png(color=(1,2,3)):
    image=Image.new('RGB',(20,10),color);out=io.BytesIO();image.save(out,format='PNG');return out.getvalue()


@pytest.fixture
def configured(tmp_path):
    store=Store(tmp_path/'store');inspection=store.create_inspection({'product_family':OPERATOR_FAMILY},png(),'inert.png',20,10)
    class ExplicitVerifier:
        cleanup=True
        runtime_root=tmp_path/'evidence'
        def validate_admission(self,**kwargs):self.admission=kwargs
        def verify_execution(self,artifacts,*,request,registration_sha256):
            value=receipt(request);value['registration_sha256']=registration_sha256
            path=self.runtime_root/request['operator_context']['job_id']/'receipt.json';path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(canonical(value))
            return {'receipt':value,'receipt_pin':{'path':str(path),'sha256':digest(value)},'output':AnalysisOutput(
                model_id='dfine-x',model_version='f'*64,findings=[Finding(id='r1',box=Box(x=.1,y=.2,width=.3,height=.4),defect_type='other',origin='model')])}
        def verify_cleanup(self,*a,**k):
            if isinstance(self.cleanup,Exception):raise self.cleanup
            return {'cleanup_verified':self.cleanup,'explicit_fixture':True}
    verifier=ExplicitVerifier();journal=OperatorStoreJournal(store,verifier=verifier,explicit_fixture=True)
    kwargs={'model':ModelRegistration(model_id='dfine-x',model_version='f'*64,display_name='explicit fixture'),
        'registration_sha256':'2'*64,'catalog_sha256':'e'*64,'inference_policy_sha256':'1'*64}
    return store,inspection,journal,verifier,kwargs


def state(store):
    with store._connection() as c:
        current=dict(c.execute('SELECT * FROM operator_execution_state').fetchone())
        attempts=[dict(x) for x in c.execute('SELECT * FROM operator_execution_attempts')]
    return current,attempts


def test_default_is_closed_and_explicit_fixture_never_qualifies(configured,tmp_path):
    store,i,j,v,k=configured
    assert j.readiness()['ready'] is False and j.readiness()['factory_qualified'] is False
    closed=OperatorStoreJournal(Store(tmp_path/'closed'))
    assert closed.readiness()['ready'] is False
    with pytest.raises((ImportError,ValueError)):closed.begin(i.id,1,**k)


def test_store_uuid_is_persistent_but_other_store_cannot_share_binding(configured,tmp_path):
    store,i,j,v,k=configured
    same=OperatorStoreJournal(Store(store.root),verifier=v,explicit_fixture=True)
    other=OperatorStoreJournal(Store(tmp_path/'other'),verifier=v,explicit_fixture=True)
    assert same.binding_sha256==j.binding_sha256 and other.binding_sha256!=j.binding_sha256


def test_commit_atomically_updates_result_history_receipt_and_owned_state(configured):
    store,i,j,v,k=configured;token=j.begin(i.id,1,**k)
    assert state(store)[0]['state']=='reserved' and token.request['role']=='OPERATOR_INPUTS_ONLY'
    assert token.request['operator_context']['store_binding_sha256']==j.binding_sha256
    assert v.admission['catalog_sha256']==k['catalog_sha256'] and v.admission['registration_sha256']==token.registration_sha256
    j.mark_dispatched(token);updated=j.commit(token,object())
    assert updated.revision==2 and updated.status=='analyzed' and updated.review_decision=='pending'
    assert updated.findings[0].confidence is None and updated.findings[0].origin=='model'
    records=j.history_receipts(i.id);assert len(records)==1 and records[0]['revision']==2
    assert records[0]['confidence'] is None and records[0]['factory_qualified'] is False
    assert records[0]['role']=='OPERATOR_INPUTS_ONLY' and state(store)[0]['state']=='idle'
    assert [r['event'] for r in store.history(i.id)]==['registered','operator_analysis_replaced']
    assert state(store)[1][0]['state']=='succeeded'


def test_same_revision_concurrent_attempt_and_pending_crash_are_not_replayed(configured):
    store,i,j,v,k=configured;token=j.begin(i.id,1,**k)
    second=OperatorStoreJournal(Store(store.root),verifier=v,explicit_fixture=True)
    with pytest.raises(ValueError,match='prior_execution_unverified'):second.begin(i.id,1,**k)
    with pytest.raises(ValueError,match='analysis_not_ready'):j.begin(i.id,1,**k)
    j.abort(token);assert state(store)[0]['state']=='idle'
    assert len(state(store)[1])==1 and state(store)[1][0]['state']=='failed_cleanup_verified'


@pytest.mark.parametrize('mutation',['revision','image','model','request','proof','history_failure'])
def test_commit_failures_do_not_partially_commit(configured,monkeypatch,mutation):
    store,i,j,v,k=configured;token=j.begin(i.id,1,**k);j.mark_dispatched(token)
    if mutation=='revision':
        store.review(i.id,ReviewUpdate(expected_revision=1,reviewer='fixture',decision='pending',findings=[]))
    if mutation=='image':store.image_path(i.id).write_bytes(png((3,2,1)))
    if mutation=='model':
        original=v.verify_execution
        def wrong(*a,**kw):
            proof=original(*a,**kw);proof['output']=AnalysisOutput(model_id='wrong',model_version='f'*64);return proof
        v.verify_execution=wrong
    if mutation=='request':token.request['operator_context']['expected_revision']=2
    if mutation=='proof':
        original=v.verify_execution
        def wrong(*a,**kw):
            proof=original(*a,**kw);proof['receipt']['role']='DEV_INPUTS_ONLY';return proof
        v.verify_execution=wrong
    if mutation=='history_failure':monkeypatch.setattr(store,'_history_entry',lambda *a:(_ for _ in ()).throw(RuntimeError('explicit transaction failure')))
    before=store.get_inspection(i.id).model_dump(mode='json');history=store.history(i.id)
    with pytest.raises((ValueError,RuntimeError,RevisionConflict)):j.commit(token,object())
    assert store.get_inspection(i.id).model_dump(mode='json')==before and store.history(i.id)==history
    with store._connection() as connection:assert connection.execute('SELECT COUNT(*) FROM operator_analysis_receipts').fetchone()[0]==0
    assert state(store)[0]['state']=='dispatched'
    j.abort(token,object());assert state(store)[0]['state']=='idle'


@pytest.mark.parametrize('cleanup',[False,None,ValueError('explicit fixture unknown')])
def test_unknown_cleanup_is_durable_hold_and_no_fresh_analysis(configured,cleanup):
    store,i,j,v,k=configured;token=j.begin(i.id,1,**k);j.mark_dispatched(token);v.cleanup=cleanup;j.abort(token,object())
    assert state(store)[0]['state']=='blocked' and state(store)[1][0]['state']=='cleanup_unverified'
    next_journal=OperatorStoreJournal(Store(store.root),verifier=v,explicit_fixture=True)
    with pytest.raises(ValueError,match='prior_execution_unverified'):next_journal.begin(i.id,1,**k)


def test_retained_receipt_mutation_invalidates_history(configured):
    store,i,j,v,k=configured;t=j.begin(i.id,1,**k);j.mark_dispatched(t);j.commit(t,object())
    record=j.history_receipts(i.id)[0];Path(record['execution_receipt']['path']).write_bytes(b'{}')
    with pytest.raises(ValueError,match='artifact_changed'):j.history_receipts(i.id)
