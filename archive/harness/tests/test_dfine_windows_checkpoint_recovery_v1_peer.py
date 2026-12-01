"""Metadata-only CPU650 bootstrap regression; no payload, Torch or process use."""
from __future__ import annotations

import builtins
from copy import deepcopy
import hashlib
from pathlib import Path
import sys
from types import ModuleType

import pytest

import mnc_harness
from mnc_harness import dfine_training as project_geometry
from mnc_harness import dfine_windows_checkpoint_recovery_v1 as recovery
from test_dfine_windows_checkpoint_recovery_v1 import completed_stage


PROJECT = Path(__file__).resolve().parents[1]
GEOMETRY_SHA = '410f24573e136361edd9d264e4addbd09df9cd3a4198918f5454d3a15952eef2'


def module(relative, name):
    path = PROJECT / relative
    value = ModuleType(name)
    value.__file__ = str(path)
    sys.modules[name] = value
    exec(compile(path.read_bytes(), str(path), 'exec'), value.__dict__)
    return value


@pytest.fixture
def metadata_only(monkeypatch):
    original_open = Path.open
    original_import = builtins.__import__

    def no_payload(path, *args, **kwargs):
        if path.suffix == '.pth':
            pytest.fail('peer metadata preparation must not read model/checkpoint bytes')
        return original_open(path, *args, **kwargs)

    def no_ml(name, *args, **kwargs):
        if name.split('.')[0] in {'torch', 'torchvision'}:
            pytest.fail('peer metadata preparation must not import ML packages')
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', no_payload)
    monkeypatch.setattr(builtins, '__import__', no_ml)
    # Restore both canonical bindings after the worker's explicit asset rebind.
    monkeypatch.setitem(sys.modules, 'mnc_harness.dfine_training', project_geometry)
    monkeypatch.setattr(mnc_harness, 'dfine_training', project_geometry)
    return module('tools/verify-dfine-windows-checkpoint-recovery-v1.py', '_peer_cpu650_worker')


def test_real_metadata_prepare_then_asset_geometry_and_original_a5_import(metadata_only):
    worker = metadata_only
    contract = module('mnc_harness/dfine_windows_checkpoint_recovery_v1.py', '_peer_cpu650_contract')
    ledger = PROJECT / contract.STOPPED_LEDGER[0]
    live = contract.LIVE_LEDGER
    before = (ledger.read_bytes(), live.read_bytes())
    context = contract.prepare()
    assert context['plan']['expected_durable']['updates'] == 650
    assert context['plan']['snapshot']['journal']['last_observed_updates'] == 669
    assert sys.modules['mnc_harness.dfine_training'] is project_geometry

    assets = PROJECT / 'runtime/dfine-windows-assets-v1'
    geometry = worker.load_pinned_assets_geometry(context['mc'], assets, GEOMETRY_SHA)
    asset_path = assets / 'code/mnc_harness/dfine_training.py'
    assert Path(geometry.__file__).resolve() == asset_path.resolve()
    assert hashlib.sha256(asset_path.read_bytes()).hexdigest() == GEOMETRY_SHA
    assert sys.modules['mnc_harness.dfine_training'] is geometry
    assert mnc_harness.dfine_training is geometry

    # Compile the unchanged mathematical worker, whose canonical imports must
    # point at these exact asset objects before its strict asset-origin check.
    a5 = module('runtime/dfine-windows-assets-v1/code/mnc_harness/adapters/dfine_worker.py', '_peer_cpu650_original_a5')
    assert a5.TrainSettings is geometry.TrainSettings
    assert a5.validate_original_training_manifest is geometry.validate_original_training_manifest
    runtime_pins = context['mc'].parse(context['mc'].bounded_raw(assets / 'assets.json'))['runtime_pins']
    assert any(Path(pin['path']).resolve() == Path(geometry.__file__).resolve()
               and pin['sha256'] == GEOMETRY_SHA for pin in runtime_pins)
    assert (ledger.read_bytes(), live.read_bytes()) == before


def test_wrong_asset_geometry_hash_rejects_before_replacing_canonical_module(metadata_only):
    metadata = module('mnc_harness/dfine_windows_checkpoint_migration_v5.py', '_peer_cpu650_metadata')
    with pytest.raises(ValueError):
        metadata_only.load_pinned_assets_geometry(metadata, PROJECT / 'runtime/dfine-windows-assets-v1', '0' * 64)
    assert sys.modules['mnc_harness.dfine_training'] is project_geometry
    assert mnc_harness.dfine_training is project_geometry


@pytest.mark.parametrize('mutation', [
    'runtime_missing_both', 'runtime_empty_both', 'runtime_manifest',
    'runtime_same_count_foreign_hash', 'runtime_byte_sum',
    'inputs_missing_both', 'inputs_empty_both', 'inputs_incomplete',
    'native_missing_both', 'native_empty_both', 'native_wrong_sid',
    'payload_before_missing', 'payload_after_missing', 'payload_both_wrong',
    'payload_identity_unknown',
])
def test_resigned_leaf_cannot_replace_positive_cpu_evidence(completed_stage, mutation):
    """Explicit fake native fixture; mutation cannot gain leaf authority by SHA."""
    t = completed_stage
    if mutation in {'runtime_missing_both', 'runtime_empty_both'}:
        for key in ('runtime_before', 'runtime_after'):
            t.leaf[key] = None if mutation == 'runtime_missing_both' else {}
    elif mutation in {'runtime_manifest', 'runtime_same_count_foreign_hash', 'runtime_byte_sum'}:
        before = t.leaf['runtime_before']
        if mutation == 'runtime_manifest':
            before['manifest_sha256'] = 'd' * 64
        elif mutation == 'runtime_same_count_foreign_hash':
            before['environment']['inventory_sha256'] = 'd' * 64
        else:
            before['base_python']['bytes'] += 1
        t.leaf['runtime_after'] = deepcopy(before)
    elif mutation in {'inputs_missing_both', 'inputs_empty_both'}:
        for key in ('inputs_before', 'inputs_after'):
            t.leaf[key] = None if mutation == 'inputs_missing_both' else {}
    elif mutation == 'inputs_incomplete':
        t.leaf['inputs_before']['image_count'] = 541
        t.leaf['inputs_after'] = deepcopy(t.leaf['inputs_before'])
    elif mutation in {'native_missing_both', 'native_empty_both'}:
        for key in ('native_before', 'native_after'):
            t.leaf[key] = None if mutation == 'native_missing_both' else {}
    elif mutation == 'native_wrong_sid':
        t.leaf['native_before']['owner_sid'] = 'S-1-5-21-9999'
        t.leaf['native_after'] = deepcopy(t.leaf['native_before'])
    elif mutation == 'payload_before_missing':
        t.leaf.pop('payload_sha256_before')
    elif mutation == 'payload_after_missing':
        t.leaf.pop('payload_sha256_after')
    elif mutation == 'payload_both_wrong':
        t.leaf['payload_sha256_before'] = t.leaf['payload_sha256_after'] = 'd' * 64
    else:
        t.leaf['payload_identity_stable'] = None
    t.resign()
    with pytest.raises(ValueError):
        recovery.validate_cpu_stage(t.stage, context=t.context)
    assert t.calls == ['native']
