"""One bounded read-only diagnostic for the frozen observer's owned-unit catch.

No retry, lease/control/model changes, raw exception text, paths or PID details.
Uses the exact V3 active-job/profile admission and frozen observation validator.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

PROJECT=Path(__file__).resolve().parents[1]
BASE=PROJECT/'tools/check-lab-dfine-training-status-v3.py'
BASE_SHA='20236a91a629dd95291f2c66928f9fb04ae260acfa0dfa13acd38c19ef4c653d'
DIAGNOSTIC_FIELD='owned_unit_diagnostic'
EXCEPTION_TYPES={'FileNotFoundError','ProcessLookupError','PermissionError','TimeoutExpired','CalledProcessError',
    'SubprocessError','ValueError','KeyError','OSError','BlockingIOError','InterruptedError','NotADirectoryError',
    'IsADirectoryError','ChildProcessError','OtherCaughtException'}


def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def base():
    raw=BASE.read_bytes()
    if digest(raw)!=BASE_SHA:raise ValueError('training_status_diagnostic_base_changed')
    value=ModuleType('_fixed_observer_diagnostic_base');value.__file__=str(BASE);sys.modules[value.__name__]=value
    exec(compile(raw,str(BASE),'exec'),value.__dict__);return value


def derive_remote(source,guardian_source):
    """Exactly one catch instrumentation and one new nullable output field."""
    tree=ast.parse(source);target="except(OSError,ValueError,KeyError,subprocess.SubprocessError):result['error_codes'].append('owned_unit_or_kernel_observation_unknown')"
    if source.count(target)!=1:raise ValueError('training_status_diagnostic_catch_shape_changed')
    catch=next(node for node in ast.walk(tree) if isinstance(node,ast.ExceptHandler) and
        any(isinstance(n,ast.Constant) and n.value=='owned_unit_or_kernel_observation_unknown' for n in ast.walk(node)))
    guarded=next(node for node in tree.body if isinstance(node,ast.Try) and catch in node.handlers)
    guard_tree=ast.parse(guardian_source)
    names=('read_identity','assert_owned_identity','_control_reasons')
    ranges={node.name:[node.lineno,node.end_lineno] for node in guard_tree.body
        if isinstance(node,ast.FunctionDef) and node.name in names}
    if set(ranges)!=set(names):raise ValueError('training_status_diagnostic_guard_shape_changed')
    remote_ranges={'<module>':[guarded.lineno,guarded.end_lineno],'<listcomp>':[guarded.lineno,guarded.end_lineno],
        '<genexpr>':[guarded.lineno,guarded.end_lineno],'<dictcomp>':[guarded.lineno,guarded.end_lineno]}
    remote_ranges.update({n.name:[n.lineno,n.end_lineno] for n in tree.body if isinstance(n,ast.FunctionDef)})
    codes={n.args[0].value for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
        and n.func.id=='ValueError' and len(n.args)==1 and isinstance(n.args[0],ast.Constant)
        and isinstance(n.args[0].value,str) and n.args[0].value.startswith('training_status_')}
    codes.add('lab_process_ownership_changed')
    # c427 is compiled by the frozen SSH helper with exactly one constants line
    # prepended. Instrumentation is after the failing block, preserving its lines.
    instrument="""except(OSError,ValueError,KeyError,subprocess.SubprocessError) as diagnostic_error:
    result['error_codes'].append('owned_unit_or_kernel_observation_unknown')
    diagnostic_type=type(diagnostic_error).__name__
    if diagnostic_type not in EXCEPTION_NAMES:diagnostic_type='OtherCaughtException'
    diagnostic_errno=getattr(diagnostic_error,'errno',None)
    if type(diagnostic_errno) is not int or not 0<diagnostic_errno<=4095:diagnostic_errno=None
    diagnostic_code=str(diagnostic_error) if type(diagnostic_error) is ValueError else None
    if diagnostic_code not in ERROR_CODES:diagnostic_code=None
    diagnostic={'exception_type':diagnostic_type,'errno':diagnostic_errno,'reviewed_source':None,
        'reviewed_function':None,'reviewed_line':None,'error_code':diagnostic_code}
    diagnostic_tb=diagnostic_error.__traceback__
    while diagnostic_tb is not None:
        diagnostic_frame=diagnostic_tb.tb_frame.f_code;diagnostic_name=diagnostic_frame.co_name
        diagnostic_line=diagnostic_tb.tb_lineno
        if diagnostic_frame.co_filename==spec.guardian_path and diagnostic_name in GUARD_RANGES:
            diagnostic_bounds=GUARD_RANGES[diagnostic_name]
            if diagnostic_bounds[0]<=diagnostic_line<=diagnostic_bounds[1]:
                diagnostic.update(reviewed_source='registered_guardian',reviewed_function=diagnostic_name,reviewed_line=diagnostic_line)
        elif diagnostic_frame.co_filename=='<mnc-fixed-helper>' and diagnostic_name in REMOTE_RANGES:
            diagnostic_line-=1;diagnostic_bounds=REMOTE_RANGES[diagnostic_name]
            if diagnostic_bounds[0]<=diagnostic_line<=diagnostic_bounds[1]:
                diagnostic.update(reviewed_source='frozen_observer_remote',reviewed_function=diagnostic_name,reviewed_line=diagnostic_line)
        diagnostic_tb=diagnostic_tb.tb_next
    result['owned_unit_diagnostic']=diagnostic
"""
    for name,value in (('EXCEPTION_NAMES',sorted(EXCEPTION_TYPES)),('ERROR_CODES',sorted(codes)),
                       ('GUARD_RANGES',ranges),('REMOTE_RANGES',remote_ranges)):
        instrument=instrument.replace(name,repr(value))
    instrument=instrument.rstrip()
    replacement="'unit':None,'gpu':None,'host':None,'progress_tail':None,'checkpoint_metadata':None,'error_codes':[]}"
    if source.count(replacement)!=1:raise ValueError('training_status_diagnostic_output_shape_changed')
    new_field=replacement[:-1]+",'owned_unit_diagnostic':None}"
    derived=source.replace(target,instrument).replace(replacement,new_field)
    reversed_=derived.replace(instrument,target).replace(new_field,replacement)
    if reversed_!=source or ast.dump(ast.parse(reversed_))!=ast.dump(tree):
        raise ValueError('training_status_diagnostic_other_changes_forbidden')
    proof={'base_remote_sha256':digest(source.encode()),'diagnostic_remote_sha256':digest(derived.encode()),
        'changed_catch_count':1,'additional_nullable_output_fields':[DIAGNOSTIC_FIELD],
        'exception_types':sorted(EXCEPTION_TYPES),'value_error_codes':sorted(codes),
        'guardian_function_ranges':ranges,'remote_function_ranges':remote_ranges,
        'other_observation_logic_unchanged':True,'original_failure_cause_confirmed':False,
        'lease_or_control_or_model_changes':False}
    return derived,proof


def validate_diagnostic(value,core,proof):
    unknown='owned_unit_or_kernel_observation_unknown' in core['error_codes']
    if value is None:
        if unknown:raise ValueError('training_status_diagnostic_missing_caught_failure')
        return None
    keys={'exception_type','errno','reviewed_source','reviewed_function','reviewed_line','error_code'}
    if (not unknown or type(value) is not dict or set(value)!=keys or value['exception_type'] not in EXCEPTION_TYPES
            or value['errno'] is not None and (type(value['errno']) is not int or not 0<value['errno']<=4095)
            or value['error_code'] is not None and value['error_code'] not in proof['value_error_codes']):
        raise ValueError('training_status_diagnostic_projection_invalid')
    source=value['reviewed_source'];fn=value['reviewed_function'];line=value['reviewed_line']
    if source is None:
        if fn is not None or line is not None:raise ValueError('training_status_diagnostic_frame_invalid')
    else:
        ranges=proof['guardian_function_ranges'] if source=='registered_guardian' else proof['remote_function_ranges'] if source=='frozen_observer_remote' else {}
        if fn not in ranges or type(line) is not int or not ranges[fn][0]<=line<=ranges[fn][1]:
            raise ValueError('training_status_diagnostic_frame_invalid')
    return value


def prepare():
    wrapper=base();observer,train,guard,reviewed,profile,audited=wrapper.prepare()
    raw=reviewed.read_pin(train.GUARD_SOURCE,wrapper.GUARD_SHA)
    derived,proof=derive_remote(observer.REMOTE_OBSERVE,raw)
    original_validate=observer.validate_observation
    def validate(value,spec):
        if type(value) is not dict or DIAGNOSTIC_FIELD not in value:
            raise ValueError('training_status_diagnostic_field_missing')
        core={k:v for k,v in value.items() if k!=DIAGNOSTIC_FIELD}
        original_validate(core,spec)
        diagnostic=validate_diagnostic(value[DIAGNOSTIC_FIELD],core,proof)
        return {**core,DIAGNOSTIC_FIELD:diagnostic}
    observer.validate_observation=validate;observer.REMOTE_OBSERVE=derived
    observer.QA=PROJECT/'qa-output/dfine-lab-training-status-diagnostic'
    return wrapper,observer,train,guard,reviewed,profile,audited,proof


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--observe',action='store_true');parser.add_argument('--job')
    args=parser.parse_args(argv)
    if not args.observe:
        print(json.dumps({'state':'not_executed','ssh_connected':False,'advisory_status_only':True}));return 0
    try:
        own_before=digest(Path(__file__).read_bytes())
        wrapper,o,t,g,c,profile,audited,proof=prepare()
        job=wrapper.selected_job(args.job,o,t);o.active_job(job,t,g)
        value=o.observe(job,t,g)
        c.validate_profile(PROJECT,audited.DEFAULT_PROFILE,wrapper.PROFILE_SHA);wrapper.validate_profile()
        if digest(BASE.read_bytes())!=BASE_SHA or digest(Path(__file__).read_bytes())!=own_before:
            raise ValueError('training_status_diagnostic_sources_changed')
        folder=o.QA/job/value['observation_id'];observation=value.get('observation') or {}
        provenance={'schema_version':1,'purpose':'caught_owned_unit_observation_diagnostic_only_v1',
            'wrapper_sha256':own_before,'base_wrapper_sha256':BASE_SHA,'derivation':proof,
            'observer_profile_sha256':wrapper.CONFIG_SHA,'training_profile_sha256':wrapper.PROFILE_SHA,
            'observation_sha256':digest((folder/'observation.json').read_bytes()),
            'advisory_status_only':True,'qualification_granted':False,'original_failure_cause_confirmed':False}
        o.write_once(folder/'diagnostic-provenance.json',canonical(provenance))
        o.write_once(folder/'diagnostic-remote-source.py',o.REMOTE_OBSERVE.encode())
        summary={'state':value['state'],'job_id':job,'observation_path':str(folder/'observation.json'),
            'ssh_closed':value['ssh_closed'],'advisory_status_only':True,'qualification_granted':False,
            'unit':observation.get('unit'),'gpu':observation.get('gpu'),'host':observation.get('host'),
            'progress_tail':observation.get('progress_tail'),'error_codes':observation.get('error_codes'),
            DIAGNOSTIC_FIELD:observation.get(DIAGNOSTIC_FIELD),'exception_type':value.get('exception_type')}
        wire=canonical(summary)
        if len(wire)>16384:raise ValueError('training_status_terminal_summary_bound_exceeded')
        print(wire.decode());return 0 if value['state']=='advisory_observation_recorded' and value['ssh_closed'] is True else 2
    except Exception as error:
        code=str(error) if isinstance(error,ValueError) and str(error).startswith('training_status_') else None
        print(json.dumps({'state':'observation_not_verified','advisory_status_only':True,'exception_type':type(error).__name__,'error_code':code}));return 2


if __name__=='__main__':raise SystemExit(main())
