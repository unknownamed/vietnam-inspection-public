"""Read-only observation fixtures; never connect SSH or import ML."""
import ast
from copy import deepcopy
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import stat
from types import SimpleNamespace

import pytest

SOURCE=Path(__file__).parents[1]/'tools/check-lab-dfine-training-status.py'
loader=importlib.util.spec_from_file_location('fixed_readonly_status_fixture',SOURCE)
status=importlib.util.module_from_spec(loader);loader.loader.exec_module(status)
JOB='00000000-0000-4000-8000-bd7662a5eeb4'
RUN='00000000-0000-4000-8000-b454f82c5857'
GPU='GPU-00000000-0000-4000-8000-8535bdc3f885'


def spec():
    return SimpleNamespace(job_id=JOB,cwd='/tmp/mnc-harness-1015/'+JOB,
        gpu_uuid=GPU,unit='mnc-harness-'+JOB+'.service')


def projection():
    return {'schema_version':1,'job_id':JOB,'advisory_status_only':True,'checkpoint_bytes_reverified':False,
        'model_loaded_by_observer':False,'cuda_context_created_by_observer':False,'qualification_granted':False,
        'signals_sent':False,'lease_modified':False,'source_pins_verified':True,'observed_at_epoch':1000.,'observed_monotonic':100.,
        'unit':{'active_state':'active','sub_state':'running','guardian':None,'worker':None,'members':None,
            'ownership_verified':None,'kernel_limits_verified':None,'control_reason_codes':[]},
        'gpu':None,'host':None,'progress_tail':{'state':'not_present','bytes_read':None,
            'recorded_crop_events_in_tail':None,'last_optimizer_committed':None},'checkpoint_metadata':{'state':'not_present'},
        'error_codes':['real_nvml_observation_unknown']}


def commit(updates=1):
    return {'updates':updates,'cursor':{'epoch':0,'index':16*updates},'committed_exposures':16*updates,
        'group_size':16,'mean_loss':.5,'peak_allocated_bytes':4000000000,'peak_reserved_bytes':4500000000}


def test_default_is_inert_without_parent_import_or_credentials(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(status,'QA',tmp_path/'missing')
    monkeypatch.setattr(status,'load_training',lambda:pytest.fail('default must not import parent or credentials'))
    assert status.main([])==0
    assert json.loads(capsys.readouterr().out)['state']=='not_executed'
    assert not (tmp_path/'missing').exists()


@pytest.mark.parametrize('job',[None,'../job','11111111111141118111111111111111','uppercase',''])
def test_noncanonical_job_fails_before_connection(job,monkeypatch,capsys):
    monkeypatch.setattr(status,'load_training',lambda:pytest.fail('preflight before trusted parent import'))
    args=['--observe']+([] if job is None else ['--job',job])
    assert status.main(args)==2
    assert json.loads(capsys.readouterr().out)['state']=='observation_not_verified'


def active_fixture(tmp_path,monkeypatch):
    from test_lab_training_guard_v3 import guard,runtime
    monkeypatch.setattr(status,'TRAIN_SOURCE',tmp_path/'train.py')
    status.TRAIN_SOURCE.write_text('explicit fixture only')
    qa=tmp_path/'training';qa.mkdir()
    registration=runtime();binding={key:'a'*64 for key in guard._TRAIN_BINDING_KEYS}
    value=SimpleNamespace(**vars(spec()),command=SimpleNamespace(runtime_registration=registration))
    train=SimpleNamespace(QA=qa,GUARD_SOURCE=tmp_path/'guard.py',
        reconstruct_spec=lambda data,g:value,training_identity=lambda evidence:'c'*64)
    report={'job_id':JOB,'execution_attempted':True,'spec':{'fixture':True},'chunk_index':0,
        'source_pins':{str(status.TRAIN_SOURCE):status.TRAIN_SHA,str(train.GUARD_SOURCE):status.GUARD_SHA},
        'expected_binding':binding,'runtime_registration':asdict(registration),'training_run_id':RUN}
    ledger={'identity_sha256':'c'*64,'active_job_id':JOB,'state':'active','training_run_id':RUN,'reserved_chunk_index':0}
    reportpath=qa/(JOB+'.json');ledgerpath=qa/'runs'/('c'*64)/'run.json';ledgerpath.parent.mkdir(parents=True)
    def save():
        reportpath.write_text(json.dumps(report));ledgerpath.write_text(json.dumps(ledger))
    save();return train,guard,report,ledger,save


def test_only_exact_active_ledger_job_is_adopted_without_lock_or_write(tmp_path,monkeypatch):
    train,guard,report,ledger,save=active_fixture(tmp_path,monkeypatch)
    value=status.active_job(JOB,train,guard)
    assert value['training_run_id']==RUN and value['spec'].job_id==JOB
    assert json.loads(value['report_raw'])==report and json.loads(value['ledger_raw'])==ledger
    assert not list(tmp_path.rglob('*.lock'))


@pytest.mark.parametrize('where,key,value',[
    ('ledger','active_job_id','00000000-0000-4000-8000-f6222a1106ee'),('ledger','state','complete'),
    ('ledger','training_run_id','00000000-0000-4000-8000-f6222a1106ee'),('ledger','reserved_chunk_index',1),
    ('report','execution_attempted',False),('report','runtime_registration',{}),('report','source_pins',{})])
def test_changed_inactive_or_other_job_is_rejected_before_ssh(tmp_path,monkeypatch,where,key,value):
    train,guard,report,ledger,save=active_fixture(tmp_path,monkeypatch)
    (report if where=='report' else ledger)[key]=value;save()
    with pytest.raises(ValueError):status.active_job(JOB,train,guard)


def test_partial_observation_keeps_missing_data_unknown():
    result=status.validate_observation(projection(),spec())
    assert result['gpu'] is None
    assert result['progress_tail']['recorded_crop_events_in_tail'] is None
    assert result['checkpoint_metadata']=={'state':'not_present'}
    assert result['qualification_granted'] is False


@pytest.mark.parametrize('where,key,value',[
    ('root','checkpoint_bytes_reverified',True),('root','qualification_granted',True),('root','lease_modified',True),
    ('root','signals_sent',True),('root','raw_sample_id','secret'),('unit','foreign_processes',[{'cmd':'secret'}]),
    ('progress_tail','sample_id','secret'),('checkpoint_metadata','model',{'weights':'forbidden'}),
    ('progress_tail','recorded_crop_events_in_tail',0)])
def test_projection_rejects_raw_or_false_qualification_fields(where,key,value):
    result=projection();target=result if where=='root' else result[where];target[key]=value
    with pytest.raises(ValueError):status.validate_observation(result,spec())


def test_real_complete_gpu_zero_is_distinct_from_missing_telemetry():
    result=projection();result['gpu']={'gpu_uuid':GPU,'telemetry_complete':True,'total_mib':49140,'free_mib':30000,
        'utilization_percent':0,'owned_process_count':0,'owned_used_mib':0,'foreign_process_count':2}
    assert status.validate_observation(result,spec())['gpu']['owned_used_mib']==0
    result['gpu']['telemetry_complete']=False
    with pytest.raises(ValueError):status.validate_observation(result,spec())


class OwnedFixturePath:
    """Use real local bytes, explicit fake Linux owner/mode only; no server."""
    def __init__(self,path):self.path=Path(path)
    def __truediv__(self,name):return OwnedFixturePath(self.path/name)
    def __fspath__(self):return str(self.path)
    def exists(self):return self.path.exists()
    def lstat(self):
        s=self.path.stat()
        return SimpleNamespace(st_uid=1015,st_mode=stat.S_IFREG|0o600,st_nlink=s.st_nlink,
            st_size=s.st_size,st_ino=s.st_ino,st_dev=s.st_dev)


def execute_tail(tmp_path,raw):
    folder=tmp_path/'training';folder.mkdir();(folder/'progress.jsonl').write_bytes(raw)
    tree=ast.parse(status.REMOTE_OBSERVE,feature_version=(3,10))
    function=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='tail_read')
    real_os=__import__('os')
    fixture_os=SimpleNamespace(**vars(real_os));fixture_os.O_NOFOLLOW=0;fixture_os.O_NONBLOCK=0
    fixture_os.open=lambda path,flags:real_os.open(path,flags|getattr(real_os,'O_BINARY',0))
    namespace={'folder':OwnedFixturePath(tmp_path),'private':lambda p:None,'os':fixture_os,'stat':stat,'json':json}
    exec(compile(ast.Module(body=[function],type_ignores=[]),'explicit-inert-tail-fixture','exec'),namespace)
    return namespace['tail_read']()


def test_actual_bounded_tail_discards_both_partial_lines_and_never_emits_ids(tmp_path):
    event={'event':'crop_exposed','epoch':0,'index':1,'sample_id':'NEVER_EMIT_SAMPLE','attempt_id':'a'*32}
    raw=(json.dumps(event)+'\n').encode()*900
    last={**commit(5),'event':'optimizer_committed','attempt_id':'a'*32}
    raw+=json.dumps(last).encode()+b'\n'+b'{"event":"crop_exposed","sample_id":"TRUNCATED'
    result=execute_tail(tmp_path,raw)
    assert result['bytes_read']==65536 and result['leading_fragment_discarded'] and result['trailing_fragment_discarded']
    assert result['last_optimizer_committed']==commit(5)
    assert 0<result['recorded_crop_events_in_tail']<900
    assert 'sample_id' not in json.dumps(result) and 'NEVER_EMIT_SAMPLE' not in json.dumps(result)


def test_exact_whole_empty_tail_reports_observed_empty_window_not_global_zero(tmp_path):
    result=execute_tail(tmp_path,b'')
    assert result['state']=='observed_tail_only' and result['recorded_crop_events_in_tail']==0
    assert result['last_optimizer_committed'] is None


def test_progress_commit_accepts_only_numeric_summary_and_native_cursor():
    result=projection();result['progress_tail']={'state':'observed_tail_only','bytes_read':1000,
        'recorded_crop_events_in_tail':16,'complete_rows_in_tail':17,'last_optimizer_committed':commit()}
    assert status.validate_observation(result,spec())['progress_tail']['last_optimizer_committed']['updates']==1
    result['progress_tail']['last_optimizer_committed']['sample_id']='forbidden'
    with pytest.raises(ValueError):status.validate_observation(result,spec())


@pytest.mark.parametrize('failure',[False,True])
def test_explicit_observation_closes_ssh_and_preserves_immutable_reports_sources(tmp_path,monkeypatch,failure):
    monkeypatch.setattr(status,'QA',tmp_path/'observations')
    parent=tmp_path/'parent.py';guardian=tmp_path/'guardian.py';parent.write_bytes(b'fixture-parent');guardian.write_bytes(b'fixture-guardian')
    monkeypatch.setattr(status,'TRAIN_SOURCE',parent)
    context={'spec':spec(),'binding':{},'report':{},'report_raw':b'{}','ledger_raw':b'{}','training_run_id':RUN}
    monkeypatch.setattr(status,'active_job',lambda *a:context);monkeypatch.setattr(status,'constants',lambda *a:{'fixture':True})
    calls=[];client=SimpleNamespace(close=lambda:calls.append('close'))
    def remote(client,script,c,**limits):
        assert limits=={'timeout':15,'limit':128*1024}
        if failure:raise RuntimeError('do not print potential remote secrets')
        return projection()
    train=SimpleNamespace(GUARD_SOURCE=guardian,cuda=SimpleNamespace(connect=lambda:calls.append('connect') or client,remote_json=remote))
    first=status.observe(JOB,train,object());second=status.observe(JOB,train,object())
    assert first['ssh_closed'] is True and calls==['connect','close','connect','close']
    assert first['observation_id']!=second['observation_id']
    reports=list(status.QA.rglob('observation.json'));assert len(reports)==2
    assert all('potential remote secrets' not in p.read_text(encoding='utf-8') for p in reports)
    assert len(list(status.QA.rglob('source-context.json')))==2
    assert not list(status.QA.rglob('training-report-original.json'))
    assert first['state']==('observation_not_verified' if failure else 'advisory_observation_recorded')


def test_frozen_source_load_is_local_only_and_remote_helper_has_no_execution_controls(monkeypatch):
    train,guard=status.load_training()
    assert train.GUARD_SHA==status.GUARD_SHA and guard.TRAINING_WORKER_SHA256==train.fit.WORKER_SHA
    tree=ast.parse(status.REMOTE_OBSERVE,feature_version=(3,10))
    imports={a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}
    assert not imports&{'torch','torchvision','numpy','paramiko'}
    calls={n.func.attr for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)}
    assert not calls&{'kill','killpg','Popen','write_text','write_bytes','save_report','send','sendall','open_sftp'}
    assert 'progress.jsonl' in status.REMOTE_OBSERVE and 'latest.receipt.json' in status.REMOTE_OBSERVE
    assert 'latest.pth' not in status.REMOTE_OBSERVE and '--property=' in status.REMOTE_OBSERVE
