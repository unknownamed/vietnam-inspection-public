"""Diagnostic source-only fixtures; no sockets, native Job or worker process."""
import builtins,hashlib,importlib.util,json,socket,sys
from pathlib import Path
from types import SimpleNamespace
import pytest

ROOT=Path(__file__).resolve().parents[1]

def module():
    path=ROOT/'tools/diagnose-lab800-checkpoint-bootstrap.py';s=importlib.util.spec_from_file_location('_LAB800_bootstrap_diagnostic_test',path)
    m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m);return m

def test_default_does_not_load_original_or_native(monkeypatch,capsys):
    m=module();monkeypatch.setattr(m,'execute',lambda:pytest.fail('default inert'))
    assert m.main([])==0 and json.loads(capsys.readouterr().out)['state']=='not_executed'

@pytest.mark.parametrize('change',['safe','unsafe_value','unknown_exception'])
def test_only_typed_static_diagnostic_no_untrusted_error_message(change):
    m=module();error=ValueError('lab800_transfer_native_owned_nosite_context_required')
    if change=='unsafe_value':error=ValueError('secret=never-log-this/path')
    elif change=='unknown_exception':error=RuntimeError('secret=never-log-this/path')
    result=m.diagnostic_error(error,set());assert result['frames']==[] and 'never-log-this' not in json.dumps(result)
    assert result['error_code']==('lab800_transfer_native_owned_nosite_context_required' if change=='safe' else None)

@pytest.mark.parametrize('kind',['connect_boundary','network_blocked','model_blocked','pretry_error'])
def test_guarded_bootstrap_never_connects_and_preserves_primary_phase(kind,tmp_path,monkeypatch):
    m=module();monkeypatch.chdir(tmp_path)
    expected_exec=builtins.exec;expected_connect=socket.socket.connect;expected_import=builtins.__import__
    def run(_):
        if kind=='network_blocked':socket.create_connection(('test.invalid',123))
        elif kind=='model_blocked':__import__('torch')
        elif kind=='pretry_error':raise ValueError('checkpoint_transfer_native_owned_nosite_context_required')
        else:
            namespace={'__file__':str(ROOT/'tools/run-lab-cuda-smoke.py')}
            exec(compile("def connect(): raise AssertionError('unpatched connect')",namespace['__file__'],'exec'),namespace)
            try:namespace['connect']()
            except ValueError as error:assert str(error)=='lab800_bootstrap_connect_sentinel'
        return 1
    result=m.bootstrap({'source_pins':{},'frozen_request_sha256':'a'*64},loader=lambda *a:SimpleNamespace(local_download=run))
    assert builtins.exec is expected_exec and builtins.__import__ is expected_import and socket.socket.connect is expected_connect
    assert result['SSH_or_network_connected'] is result['model_or_GPU_called'] is result['checkpoint_payload_read'] is False
    if kind=='connect_boundary':assert result['state']=='frozen_bootstrap_reached_blocked_connect_boundary'
    elif kind=='network_blocked':assert result['network_attempts_blocked']==1 and result['failure']['error_code']=='lab800_bootstrap_network_blocked'
    elif kind=='model_blocked':assert result['model_import_attempts_blocked']==1 and result['failure']['error_code']=='lab800_bootstrap_model_import_blocked'
    else:assert result['failure']['error_code']=='checkpoint_transfer_native_owned_nosite_context_required'
