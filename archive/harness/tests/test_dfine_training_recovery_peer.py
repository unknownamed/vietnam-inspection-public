"""Independent actual finally-path fixtures; no SSH, models or lab calls."""
import ast
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import time
import signal

import pytest

SOURCE=Path(__file__).parents[1]/'tools/run-lab-dfine-training-recovery.py'


def actual_finally():
    main=next(n for n in ast.parse(SOURCE.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='main')
    body=next(n.finalbody for n in main.body if isinstance(n,ast.Try) and n.finalbody)
    function=ast.FunctionDef(name='exercise',args=ast.arguments(posonlyargs=[],args=[],kwonlyargs=[],kw_defaults=[],defaults=[]),
        body=[ast.Global(names=['client']),*body],decorator_list=[])
    return compile(ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[])),'actual-recovery-finally-fixture','exec')


@pytest.mark.parametrize('failure',['clearance','close','audit','disconnected'])
def test_actual_parent_finally_keeps_cleanup_distinct_from_artifact_resource_or_ssh_status(failure):
    events=[];basic={'unit_inactive':True,'snapshot':{'gpu_telemetry_complete':True}}
    def make_client(name,active=True):
        def close():
            events.append(name+'-closed')
            if failure=='close':raise RuntimeError('explicit close fixture')
        return SimpleNamespace(get_transport=lambda:SimpleNamespace(is_active=lambda:active),close=close)
    old=make_client('old',active=failure!='disconnected');new=make_client('new')
    def connect():events.append('reconnected');return new
    def audit(*args):
        events.append('fresh-audit')
        if failure=='audit':raise ValueError('explicit incomplete metadata fixture')
        return deepcopy(basic)
    def clearance(*args):
        if failure=='clearance':raise ValueError('fresh host pressure remains')
        return {'fresh':True}
    report={'cleanup_verified':None,'preflight':{}}
    namespace={'channel':None,'sftp':None,'client':old,'report':report,'spec':object(),'context':{'plan':{}},
        'post_audit':audit,'validate_resources':clearance,'time':time,'signal':signal,'handlers':{},
        'cuda':SimpleNamespace(connect=connect,evaluate_cleanup=lambda *a:{'cleanup_verified':True})}
    exec(actual_finally(),namespace);namespace['exercise']()
    if failure=='audit':
        assert report['cleanup_verified'] is None and report['audit_error_type']=='ValueError'
    else:
        assert report['cleanup_verified'] is True and report['post_exit_audit']==basic
    if failure=='clearance':assert report['resource_clearance_error_type']=='ValueError'
    if failure=='close':assert report['ssh_connection_closed'] is False and report['ssh_close_error_type']=='RuntimeError'
    else:assert report['ssh_connection_closed'] is True
    if failure=='disconnected':assert events==['old-closed','reconnected','fresh-audit','new-closed']
