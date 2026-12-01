"""Real publisher lock/stdlib wheel functions; fake native/transport only."""
import base64
from contextlib import contextmanager
from copy import deepcopy
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest

from mnc_harness import dfine_windows_runtime as runtime

ROOT=Path(__file__).parents[1]


def load(relative,name):
    spec=importlib.util.spec_from_file_location(name,ROOT/relative);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def test_actual_fsspec_offline_format_recheck_then_strict_frozen_planner():
    m=load('tools/install-dfine-windows-runtime-v3.py','_fsspec_exact_offline_v2')
    row=next(r for r in json.loads(m.LOCK.read_bytes())['packages'] if r['name']=='fsspec');before=deepcopy(row)
    path=m.WHEELS/row['filename'];assert m.file_hash(path)==row['sha256']
    adjusted,proof=m.wheel_metadata_readback(path,row)
    assert row==before and adjusted['requires_dist']!=row['requires_dist']
    assert proof['requirement_count']==103 and proof['metadata_sha256']=='68f5a262767510638e9b1933b1493f2baadc9616fe1e696f62aedd59c8c0a37c'
    assert proof['dependency_name_specifier_literal_and_logic_changed'] is False
    assert m.planner().wheel_plan(path,adjusted)['wheel_sha256']==row['sha256']


@pytest.mark.parametrize('actual',[
    "demo>=1; extra == 'abfs'", "demo>=1; (extra == 'abfs')", "demo>=1;  extra  ==  'abfs'  "])
def test_only_marker_presentation_is_normalized(actual):
    m=load('tools/install-dfine-windows-runtime-v3.py','_format_only_'+str(len(actual)))
    assert m.requirement_key(actual)==m.requirement_key('demo>=1; extra == "abfs"')


@pytest.mark.parametrize('pair',[
    ('ruff>=0.16.0; extra == "all"','ruff >= 0.16.0 ; extra == "all"'),
    ('networkx[extra]>=3.2,<4',' networkx [ extra ] ( >= 3.2 , < 4 ) '),
    ('demo; extra == "dev" and python_version >= "3.7" and python_version < "3.11"',
     "demo ; extra=='dev' and (python_version>='3.7' and python_version<'3.11')"),
    ('demo; extra == "a" or extra == "b" or extra == "c"',
     'demo; (extra == "a" or extra == "b") or extra == "c"'),
])
def test_guarded_head_whitespace_and_same_operator_nesting(pair):
    m=load('tools/install-dfine-windows-runtime-v3.py','_head_format')
    assert m.requirement_key(pair[0])==m.requirement_key(pair[1])


@pytest.mark.parametrize('pair',[
    ('demo[a,b]>=1,<2','demo[b,a]>=1,<2'),
    ('demo>=1,<2','demo<2,>=1'),
    ('demo>=1','demo>=1.0'),
    ('demo>=1','demo>1'),
    ('demo>=1','demo >= 1 0'),
    ('demo; extra == "a b"','demo; extra == "ab"'),
    ('demo; extra == "a" and os_name == "nt"','demo; os_name == "nt" and extra == "a"'),
    ('demo; extra == "a" and (os_name == "nt" or os_name == "posix")',
     'demo; (extra == "a" and os_name == "nt") or os_name == "posix"'),
    ('demo; extra == "ab"','demo; extra == "a" "b"'),
    ('demo; extra == "a"','demo; extra == "a" # comment'),
    ('demo @ https://example.invalid/a;b','demo @ https://example.invalid/a; b'),
])
def test_names_versions_literals_logic_and_unsupported_urls_remain_distinct(pair):
    m=load('tools/install-dfine-windows-runtime-v3.py','_head_reject')
    assert m.requirement_key(pair[0])!=m.requirement_key(pair[1])


def test_requires_python_only_conjunction_order_is_permitted():
    m=load('tools/install-dfine-windows-runtime-v3.py','_python_conjunction')
    assert m.python_specifier_key('<4.0,>=3.5')==m.python_specifier_key(' >= 3.5 , < 4.0 ')
    for bad in ('<=4.0,>=3.5','<4.0,>=3.6','<4.0,>=3.5,>=3.5','<4.0 or >=3.5',None):
        assert m.python_specifier_key(bad)!=m.python_specifier_key('<4.0,>=3.5')


@pytest.mark.parametrize('malformed',['[foo]>=3.5','[]>=3.5','[ ] >=3.5','(>=3.5)[foo]','',' ','3.5','foo'])
def test_requires_python_never_accepts_extras_empty_or_literal_only(malformed):
    m=load('tools/install-dfine-windows-runtime-v3.py','_python_no_extras')
    assert m.python_specifier_key(malformed)==('exact',malformed)
    assert m.python_specifier_key(malformed)!=m.python_specifier_key('>=3.5')


def test_all_1046_locked_requirements_accept_only_lossless_format_reconstruction():
    import tokenize
    m=load('tools/install-dfine-windows-runtime-v3.py','_all_lock_tokens')
    count=0
    for row in json.loads(m.LOCK.read_bytes())['packages']:
        for text in row['requires_dist']:
            key=m.requirement_key(text);assert key[0]=='safe_PEP508_format'
            _,name,extras,specifiers=key[1]
            head=' '+name+(' [ '+ ' , '.join(extras)+' ] ' if extras else '')
            if specifiers:head+=' ( '+' , '.join(operator+' '+value for operator,value in specifiers)+' ) '
            marker=text.partition(';')[2]
            if marker:
                tokens=tokenize.generate_tokens(io.StringIO(marker.strip()).readline)
                head+=' ; '+' '.join(token.string for token in tokens if token.type not in (tokenize.ENDMARKER,tokenize.NEWLINE,tokenize.NL))
            assert m.requirement_key(head)==key
            count+=1
    assert count==1046


def test_every_available_actual_wheel_metadata_passes_without_import_or_download():
    m=load('tools/install-dfine-windows-runtime-v3.py','_all_available_metadata')
    rows=json.loads(m.LOCK.read_bytes())['packages'];seen=set()
    for row in rows:
        hits=[directory/row['filename'] for directory in (m.WHEELS,*m.CACHES) if (directory/row['filename']).is_file()]
        if not hits:continue
        assert hits[0].stat().st_size==row['bytes']
        adjusted,proof=m.wheel_metadata_readback(hits[0],row)
        assert adjusted['sha256']==row['sha256'] and proof['old_lock_modified'] is False
        assert proof['dependency_name_specifier_literal_and_logic_changed'] is False
        seen.add(row['name'])
    assert {'idna','fsspec','loguru','networkx'}<=seen and len(seen)>=34


@pytest.mark.parametrize('name',['idna','fsspec','loguru','networkx'])
def test_actual_format_variants_pass_unchanged_strict_record_planner(name):
    m=load('tools/install-dfine-windows-runtime-v3.py','_actual_strict_'+name)
    row=next(r for r in json.loads(m.LOCK.read_bytes())['packages'] if r['name']==name)
    path=next(d/row['filename'] for d in (m.WHEELS,*m.CACHES) if (d/row['filename']).is_file())
    original=deepcopy(row);adjusted,proof=m.wheel_metadata_readback(path,row)
    plan=m.planner().wheel_plan(path,adjusted)
    assert row==original and plan['wheel_sha256']==row['sha256']
    assert proof['requirement_count']==len(row['requires_dist'])


def test_v3_changes_only_guarded_equivalence_and_prior_attempt_provenance():
    import ast
    def functions(path):
        return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse((ROOT/path).read_bytes()).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    old=functions('tools/install-dfine-windows-runtime-v2.py');new=functions('tools/install-dfine-windows-runtime-v3.py')
    assert {key for key in old if old[key]!=new[key]}=={'requirement_key','wheel_metadata_readback'}
    assert set(new)-set(old)=={'_head_key','_marker_key','python_specifier_key'}
    old=functions('tools/run-dfine-windows-runtime-preparation-v2.py');new=functions('tools/run-dfine-windows-runtime-preparation-v3.py')
    assert {key for key in old if old[key]!=new[key]}=={'prior_failure'}


@pytest.mark.parametrize('actual',[
    "other>=1; extra == 'abfs'", "demo>=2; extra == 'abfs'", "demo>=1; extra == 'adl'",
    "demo>=1; extra != 'abfs'", "demo>=1; os_name == 'abfs'", "demo>=1; extra == 'abfs' or extra == 'adl'",
    "demo>=1; extra == r'abfs'", "demo>=1; helper(extra) == 'abfs'", "demo>=1; extra == f'abfs'"])
def test_dependency_specifier_marker_value_and_logic_cannot_change(actual):
    m=load('tools/install-dfine-windows-runtime-v3.py','_reject_semantic_'+str(len(actual)))
    assert m.requirement_key(actual)!=m.requirement_key('demo>=1; extra == "abfs"')


def test_prepareerror_subclass_gets_controlled_enum_code_without_raw_text():
    m=load('tools/install-dfine-windows-runtime-v3.py','_controlled_planner_errors');source=m.planner()
    assert m.controlled_error_code(source.PrepareError('wheel_requirements_differ_from_parent_audit'))=='wheel_requirements_differ_from_parent_audit'
    assert m.controlled_error_code(source.PrepareError('raw secret/path arbitrary message')) is None
    assert m.controlled_error_code(OSError('raw message')) is None


def test_actual_old_failure_cost_and_rawbytes_are_retained():
    m=load('tools/run-dfine-windows-runtime-preparation-v3.py','_prior_cpu_cost')
    raw=m.PRIOR_REPORT.read_bytes();value=m.prior_failure()
    assert m.PRIOR_REPORT.read_bytes()==raw and value['attempts'][0]['sha256']=='d66c272956beffa3ae0e47f451858a0173e17e71a9b36dc3de3177199f3b1d99'
    assert value['attempts'][0]['elapsed_wall_seconds']==1.0159999999887077
    assert value['attempts'][1]['sha256']=='9aa7aa5006b8ea76101a2c172d42b0cdb28fe3008ed3c13b30d9ce0638982ec8'
    assert all(x['preserved'] is True and x['elapsed_wall_seconds']>0 for x in value['attempts'])


def test_official_lock_is_exact_windows_eager_closure_without_import_or_install():
    from packaging.requirements import Requirement
    from packaging.version import Version
    resolver=load('tools/prepare-dfine-windows-runtime.py','_windows_metadata_fixture')
    raw=(ROOT/'requirements/dfine-windows-cp312.lock.json').read_bytes();lock=json.loads(raw)
    assert runtime.digest(raw)==runtime.LOCK_SHA
    assert lock['package_count']==41 and lock['packages_installed'] is False
    assert lock['target_directory']=='runtime/environments/dfine-cuda-cp312-v1'
    packages={r['name']:r for r in lock['packages']}
    assert packages['torch']['version']=='2.9.1+cu128' and packages['torchvision']['version']=='0.24.1+cu128'
    assert packages['numpy']['version']=='2.2.6' and packages['scipy']['version']=='1.15.3'
    assert {'transformers','calflops','tensorboard','faster-coco-eval','pyyaml','colorama','win32-setctime'}<=packages.keys()
    installer=load('tools/install-dfine-windows-runtime-v3.py','_windows_installer_lock_fixture')
    for row in packages.values():
        installer.windows_tag(row)
        for requirement in resolver.effective_requirements(row['requires_dist']):
            key=requirement.name.lower().replace('_','-')
            assert key in packages and Version(packages[key]['version']) in requirement.specifier
    for row in lock['dependency_edges']:
        assert Version(packages[row['to']]['version']) in Requirement(row['requirement']).specifier
    assert 'transformers' in lock['additional_source_import_roots']


def test_metadata_installer_and_owner_default_are_inert(monkeypatch,capsys):
    for relative in ('tools/prepare-dfine-windows-runtime.py','tools/install-dfine-windows-runtime-v3.py','tools/run-dfine-windows-runtime-preparation-v3.py'):
        m=load(relative,'_inert_'+Path(relative).stem.replace('-','_'))
        for name in ('resolve','install','execute'):
            if hasattr(m,name):monkeypatch.setattr(m,name,lambda *a:pytest.fail('must stay inert'))
        assert m.main([])==0
        assert json.loads(capsys.readouterr().out)['state']=='not_executed'


def wheel(tmp_path,*,member='demo/value.txt',bad_record=False):
    installer=load('tools/install-dfine-windows-runtime-v3.py','_tiny_windows_wheel')
    meta=b'Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nRequires-Python: >=3.10\n\n'
    files={member:b'payload','demo-1.0.dist-info/METADATA':meta,
        'demo-1.0.dist-info/WHEEL':b'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n'}
    record='demo-1.0.dist-info/RECORD';stream=io.StringIO();writer=csv.writer(stream,lineterminator='\n')
    for name,raw in files.items():
        pin=hashlib.sha256(b'wrong' if bad_record and name==member else raw).digest()
        writer.writerow([name,'sha256='+base64.urlsafe_b64encode(pin).decode().rstrip('='),str(len(raw))])
    writer.writerow([record,'','']);files[record]=stream.getvalue().encode();path=tmp_path/'demo-1.0-py3-none-any.whl'
    with zipfile.ZipFile(path,'w') as z:
        for name,raw in files.items():z.writestr(name,raw)
    row={'name':'demo','version':'1.0','filename':path.name,'bytes':path.stat().st_size,
        'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'requires_python':'>=3.10','requires_dist':[]}
    return installer,path,row


def test_real_frozen_record_planner_and_bounded_extraction_execute_no_pth(tmp_path,monkeypatch):
    m,path,row=wheel(tmp_path,member='demo.pth');plan=m.planner().wheel_plan(path,row)
    monkeypatch.setattr(m,'ENV',tmp_path/'new');events=[]
    limiter=SimpleNamespace(before_write=lambda n:events.append(n));m.extract(path,plan,limiter,{})
    target=m.ENV/'Lib/site-packages/demo.pth'
    assert target.read_bytes()==b'payload' and target.stat().st_nlink==1 and events
    assert not (m.ENV/'Scripts/demo').exists()


def test_record_tamper_cannot_publish_runtime(tmp_path,monkeypatch):
    m,path,row=wheel(tmp_path,bad_record=True);plan=m.planner().wheel_plan(path,row)
    monkeypatch.setattr(m,'ENV',tmp_path/'new')
    with pytest.raises(ValueError,match='extracted_record_changed'):m.extract(path,plan,SimpleNamespace(before_write=lambda n:None),{})
    assert not (m.ENV/'installed-runtime-manifest.json').exists()


@pytest.mark.parametrize('member',['../escape.py','demo/../escape.py','/absolute.py','demo\\escape.py'])
def test_real_planner_rejects_escape_before_any_install(tmp_path,member):
    m,path,row=wheel(tmp_path,member=member)
    with pytest.raises(ValueError):m.planner().wheel_plan(path,row)


@pytest.mark.parametrize('filename',['demo-1.0-cp310-cp310-win_amd64.whl','demo-1.0-cp313-abi3-win_amd64.whl','demo-1.0-cp312-cp312-manylinux_2_28_x86_64.whl'])
def test_wrong_platform_or_abi_rejected(filename):
    m=load('tools/install-dfine-windows-runtime-v3.py','_tags_fixture')
    with pytest.raises(ValueError):m.windows_tag({'filename':filename})


def test_write_limiter_waits_before_payload_and_refuses_pressure(tmp_path,monkeypatch):
    m=load('tools/install-dfine-windows-runtime-v3.py','_write_fixture');events=[]
    monkeypatch.setattr(m,'WHEELS',tmp_path/'wheels');monkeypatch.setattr(m,'_CHECK',lambda:events.append('check'))
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p:SimpleNamespace(free=32*1024**3))
    limiter=m.WriteLimiter(sleep=lambda seconds:events.append(('wait',seconds)))
    limiter.before_write(m.CHUNK);events.append('write')
    assert events==['check',('wait',m.CHUNK/m.WRITE_RATE),'write']
    with pytest.raises(ValueError):limiter.before_write(m.CHUNK+1)
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p:SimpleNamespace(free=1))
    with pytest.raises(ValueError,match='reserve_low'):limiter.before_write(1)


def test_known_cache_is_unique_copy_and_owned_collision_preserved(tmp_path,monkeypatch):
    m=load('tools/install-dfine-windows-runtime-v3.py','_cache_fixture');cache=tmp_path/'old';cache.mkdir();target=tmp_path/'new';target.mkdir()
    source=cache/'demo.whl';source.write_bytes(b'cached');row={'filename':source.name,'bytes':6,'sha256':hashlib.sha256(b'cached').hexdigest()}
    monkeypatch.setattr(m,'WHEELS',target);monkeypatch.setattr(m,'CACHES',(cache,));monkeypatch.setattr(m.time,'sleep',lambda s:None)
    path,origin=m.obtain(row,SimpleNamespace(before_write=lambda n:None),'fixture')
    assert origin=='unique_cache_copy' and source.read_bytes()==path.read_bytes() and source.stat().st_ino!=path.stat().st_ino
    assert source.stat().st_nlink==path.stat().st_nlink==1
    path.write_bytes(b'bad')
    with pytest.raises(ValueError,match='collision_preserved'):m.obtain(row,SimpleNamespace(before_write=lambda n:None),'second')
    assert path.read_bytes()==b'bad'


def test_extra_runtime_file_and_hardlink_are_not_accepted(tmp_path):
    p=tmp_path/'x';p.write_bytes(b'a');rows=[{'path':'x','bytes':1,'sha256':runtime.file_hash(p)}]
    assert runtime._inventory(tmp_path,rows)['file_count']==1
    (tmp_path/'extra').write_bytes(b'foreign')
    with pytest.raises(ValueError,match='exact_inventory'):runtime._inventory(tmp_path,rows)
    import os
    os.link(p,tmp_path/'alias')
    with pytest.raises(ValueError,match='regular_file'):runtime.file_hash(p)


def test_owned_cpu_default_registration_blocks_before_lock_or_process(monkeypatch):
    m=load('tools/run-dfine-windows-runtime-preparation-v3.py','_default_owner')
    monkeypatch.setattr(m,'WORKER_SHA',None)
    monkeypatch.setattr(m,'owner_lock',lambda:pytest.fail('no lock before registration'))
    with pytest.raises(ValueError,match='not_registered'):m.execute()


def test_registered_actual_source_metadata_preflight_is_model_free(monkeypatch):
    import sys
    m=load('tools/run-dfine-windows-runtime-preparation-v3.py','_actual_registered_preparation')
    before=set(sys.modules)
    worker,native,members,support=m.metadata()
    assert worker.RUNTIME_SOURCE_SHA==m.RUNTIME_SHA==runtime.digest((ROOT/'mnc_harness/dfine_windows_runtime.py').read_bytes())
    assert m.WORKER_SHA==runtime.digest(m.WORKER.read_bytes()) and m.OWNED_MEMBERS_SHA==runtime.digest(m.OWNED_MEMBERS_SOURCE.read_bytes())
    assert m.PYTHON==Path(sys._base_executable).resolve() and callable(native._WindowsJob) and callable(members.observe_job_members)
    assert 'torch' not in set(sys.modules)-before and 'torchvision' not in set(sys.modules)-before


def test_new_profiles_execute_direct_base_python_never_venv_launcher():
    import sys
    for path in ('tools/run-dfine-windows-runtime-preparation-v3.py','tools/run-dfine-local-fit.py'):
        m=load(path,'_direct_base_'+Path(path).stem.replace('-','_'))
        assert m.PYTHON==Path(sys._base_executable).resolve()==Path(sys.base_prefix)/'python.exe'
        assert m.PYTHON_SHA=='b847bb9f4e48c19f585c8bf7d8b355f3f8c6d2125717ece9c9d7e16fb9f09de8'
        assert 'Scripts' not in m.PYTHON.parts


def test_runtime_rejects_launcher_leader_as_distinct_from_actual_worker(tmp_path,monkeypatch):
    import os
    owner={'job_id':tmp_path.name,'pid':111,'owner_sid':'S-fixture','process_created_filetime':77,'gpu_uuid':None,
        'job_memory_max_bytes':8*1024**3,'cpu_affinity_mask':15,'priority_class_value':0x4000,
        'job_assigned_before_resume':True,'breakaway_allowed':False}
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runtime,'os',SimpleNamespace(name='nt',getpid=lambda:222,environ={'CUDA_VISIBLE_DEVICES':''}))
    monkeypatch.setattr(runtime,'sys',SimpleNamespace(flags=SimpleNamespace(isolated=1,no_site=1,dont_write_bytecode=1)))
    with pytest.raises(ValueError,match='owned_no_site_context'):
        runtime.native_environment(owner,api=SimpleNamespace(kernel=SimpleNamespace(GetCurrentProcess=lambda:pytest.fail('PID mismatch before native proof'))),cpu_only=True)


def test_actual_native_cpu_control_function_with_inert_win32_readback(tmp_path,monkeypatch):
    import ctypes
    from ctypes import wintypes
    class Function:
        def __init__(self,fn):self.fn=fn
        def __call__(self,*args):return self.fn(*args)
    class Basic(ctypes.Structure):_fields_=[('LimitFlags',wintypes.DWORD)]
    class Extended(ctypes.Structure):_fields_=[('BasicLimitInformation',Basic),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t)]
    def in_job(handle,job,pointer):pointer._obj.value=1;return 1
    def start(handle,pointer,*args):pointer._obj.dwLowDateTime=77;return 1
    def limits(job,kind,pointer,*args):
        assert job is None and kind==9
        pointer._obj.BasicLimitInformation.LimitFlags=0x2300
        pointer._obj.ProcessMemoryLimit=pointer._obj.JobMemoryLimit=8*1024**3;return 1
    def affinity(handle,current,system):current._obj.value=15;system._obj.value=255;return 1
    kernel=SimpleNamespace(**{name:Function(fn) for name,fn in {'GetCurrentProcess':lambda:99,'IsProcessInJob':in_job,
        'GetProcessTimes':start,'QueryInformationJobObject':limits,'GetProcessAffinityMask':affinity,'GetPriorityClass':lambda h:0x4000}.items()})
    api=SimpleNamespace(kernel=kernel,checked=lambda x:x,owner_sid=lambda h:'S-fixture',ExtendedLimits=Extended)
    owner={'job_id':tmp_path.name,'pid':222,'owner_sid':'S-fixture','process_created_filetime':77,'gpu_uuid':None,
        'job_memory_max_bytes':8*1024**3,'cpu_affinity_mask':15,'priority_class_value':0x4000,
        'job_assigned_before_resume':True,'breakaway_allowed':False}
    monkeypatch.chdir(tmp_path);monkeypatch.setattr(runtime,'os',SimpleNamespace(name='nt',getpid=lambda:222,
        environ={'CUDA_VISIBLE_DEVICES':'','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1'}))
    monkeypatch.setattr(runtime,'sys',SimpleNamespace(flags=SimpleNamespace(isolated=1,no_site=1,dont_write_bytecode=1)))
    proof=runtime.native_environment(owner,api=api,cpu_only=True)
    assert proof['pid']==222 and proof['gpu_uuid'] is None and proof['cpu_count']==4
    assert proof['filesystem_network_os_sandbox_claimed'] is False
    owner['process_created_filetime']=78
    with pytest.raises(ValueError,match='job_limits_changed'):runtime.native_environment(owner,api=api,cpu_only=True)


def test_real_prior_a5_fp32_numeric_evidence_matches_new_shared_validator():
    # Existing LAB evidence tests syntax/math checks only, never Windows readiness.
    from mnc_harness import dfine_training as geometry
    p=ROOT/'qa-output/dfine-lab-fit-v5/00000000-0000-4000-8000-f6f4fa38f2ec.json'
    raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()=='ea4a9da1a8b6b11dc8f05478102d0415ec1b3f18c1df93e1e4489ff7a86e214a'
    report=json.loads(raw);audit=report['post_exit_audit'];fit=audit['fit_receipt']['value'];numeric=audit['numeric_diagnostics']['value']
    facts=runtime.validate_fit_records(fit,numeric,binding=report['expected_binding'],geometry=geometry)
    assert facts['fit_probe_verified'] is True and facts['training_qualified'] is False
    bad=deepcopy(numeric);bad['gradient_checks'][1]['positive_inf_elements']=1
    fit2=deepcopy(fit);fit2['numeric_diagnostics_sha256']=runtime.digest(runtime.canonical(bad))
    with pytest.raises(ValueError,match='finite_checks'):runtime.validate_fit_records(fit2,bad,binding=report['expected_binding'],geometry=geometry)


@pytest.mark.parametrize('phase',['start','resume','pressure','complete','success','cleanup_unknown'])
def test_real_owner_main_fake_private_job_boundary_and_cleanup(tmp_path,monkeypatch,phase):
    m=load('tools/run-dfine-windows-runtime-preparation-v3.py','_owned_prep_'+phase)
    actual=m.metadata()
    assert actual[0].RUNTIME_SOURCE_SHA==m.RUNTIME_SHA
    monkeypatch.setattr(m,'ROOT',tmp_path/'runtime');monkeypatch.setattr(m,'QA',tmp_path/'qa')
    m.ROOT.mkdir();events=[];holder={};fake_env=tmp_path/'env'
    assert m.WORKER_SHA==hashlib.sha256(m.WORKER.read_bytes()).hexdigest()
    @contextmanager
    def lock():events.append('locked');yield;events.append('unlocked')
    monkeypatch.setattr(m,'owner_lock',lock)
    class Member:
        pid=123
        def value(self):return {'pid':123,'process_created_filetime':77,'owner_sid':'S-fixture'}
    class Job:
        job=object();evidence={'pid':123,'owner_sid':'S-fixture','process_created_filetime':77,'job_assigned_before_resume':True,'breakaway_allowed':False}
        def start(self,args,env,cwd,memory):
            holder.update(cwd=cwd,args=args,env=env);events.append('start')
            assert args[1:4]==['-I','-S','-B'] and args[4]==str(m.WORKER) and memory==8192
            assert env['CUDA_VISIBLE_DEVICES']==''
            if phase=='start':raise ValueError('dfine_windows_fixture_start_failed')
        def resume(self):
            events.append('resume');owner=json.loads((holder['cwd']/'owner-context.json').read_bytes())
            assert owner['gpu_uuid'] is None and owner['pid']==123 and owner['job_memory_max_bytes']==8*1024**3
            assert owner['cpu_affinity_mask']==15 and owner['priority_class_value']==0x4000
            if phase=='resume':raise ValueError('dfine_windows_fixture_resume_failed')
            if phase in ('success','cleanup_unknown'):
                fake_env.mkdir();manifest=fake_env/'installed-runtime-manifest.json';manifest.write_bytes(b'{"explicit_fixture":true}')
                native={'pid':123,'owner_sid':'S-fixture','process_created_filetime':77,'cpu_count':4,'cpu_affinity_mask':15,
                    'priority_class':'BELOW_NORMAL','job_memory_max_bytes':8*1024**3,'gpu_uuid':None}
                leaf={'state':'private_runtime_prepared_not_model_probed','model_imported':False,'gpu_used':False,'source_environment_modified':False,
                    'native_controls_before':native,'native_controls_after':deepcopy(native),'base_python':{'explicit_fixture':True},'python_sha256':m.PYTHON_SHA,
                    'payload_write_limit_bytes_per_second':16*1024**2,'sequential_read_limit_bytes_per_second':64*1024**2,
                    'package_count':41,'file_count':1,'manifest_path':str(manifest),'manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest()}
                (holder['cwd']/'preparation-result.json').write_bytes(runtime.canonical(leaf))
        def poll(self):return None if phase=='pressure' else 0 if phase in ('success','cleanup_unknown') else 1
        def cleanup(self):
            events.append('cleanup');self.job=None
            return {'cleanup_verified':phase!='cleanup_unknown','remaining_processes':0 if phase!='cleanup_unknown' else 1}
    worker=SimpleNamespace(ENV=fake_env,LOCK_SHA='4'*64,PLANNER_SHA='5'*64,WRITE_RATE=16*1024**2,READ_RATE=64*1024**2)
    members=SimpleNamespace(observe_job_members=lambda c:(Member(),),remember_members=lambda history,current:history.update({123:current[0]}))
    support=SimpleNamespace(environment=lambda c:{},own_controls=lambda c:{'cpu_affinity_mask':15,'priority_class_value':0x4000,'cpu_count':4})
    monkeypatch.setattr(m,'metadata',lambda:(worker,SimpleNamespace(_WindowsJob=Job),members,support))
    monkeypatch.setattr(m.runtime,'verify_base_python',lambda:{'explicit_fixture':True})
    count=[0]
    def resources(p):
        count[0]+=1
        if phase=='pressure' and count[0]>=3:raise ValueError('dfine_windows_host_reserve_low')
        return {'available_ram_bytes':20*1024**3,'disk_free_bytes':40*1024**3,'observed_monotonic':m.time.monotonic()}
    monkeypatch.setattr(m.runtime,'host_resources',resources)
    assert m.main(['--execute'])==(0 if phase=='success' else 1)
    saved=json.loads(next(m.QA.glob('*.json')).read_bytes())
    assert saved['cleanup_verified'] is (phase!='cleanup_unknown') and saved['overall_verified'] is (phase=='success')
    assert saved['model_imported'] is saved['gpu_used'] is saved['gpu_queried'] is False
    assert events.index('cleanup')<events.index('unlocked') and events[0]=='locked'
    assert fake_env.exists() is (phase in ('success','cleanup_unknown'))
