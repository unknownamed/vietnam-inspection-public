"""Cooperative DEV pacing around the exact frozen A5 prediction function.

Tiles, input tensors, model execution, box restoration and NMS stay in A5.
Only runtime import, tile iteration and the final assets audit announce quiet
boundaries. A single tile/initialization is not a hard GPU time partition.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import sys
from types import ModuleType

A5_SHA = 'a5f6371291b8fd2758e13ffa64b8a3aa06252fc531915bd6c344c5578bf7ba9e'
INFERENCE_SCOPE = 'dfine_x_native1024_dev_inputs_only_predict'


def install(worker, pacer, *, expected_torch):
    original_import = worker._import_runtime
    original_tiles = worker.fixed_tiles
    original_assets = worker._verify_assets
    originals = {name: getattr(worker, name) for name in (
        'predict', '_make_model', '_configure_fp32_runtime', '_require_fp32_model',
        '_require_fp32_runtime', 'restore_box', 'global_nms', '_photo',
        '_published_training_payload', '_checkpoint_counts', '_precision_matches',
        '_precision_evidence', 'validate_inference_request', '_runtime_environment',
        '_offline_guard', 'file_hash', 'plain', '_atomic_json')}
    counts = {'tile_boundaries': 0, 'first_tile_gate_completed': False,
              'post_prediction_cpu_audits': 0}

    def imports(*args, **kwargs):
        result = original_import(*args, **kwargs)
        if result[0] is not expected_torch:
            raise ValueError('lab_quiescence_torch_namespace_changed')
        pacer.boundary('initializing', force=True)
        return result

    class PacedTiles:
        def __init__(self, values):
            self.values = values

        def __len__(self):
            return len(self.values)

        def __iter__(self):
            for tile in self.values:
                # A5 receives the exact original tile object only after the
                # release, before crop creation, tensor preparation or CUDA.
                first = not counts['first_tile_gate_completed']
                pacer.boundary('training', force=first)
                counts['first_tile_gate_completed'] = True
                counts['tile_boundaries'] += 1
                yield tile

    def tiles(*args, **kwargs):
        return PacedTiles(original_tiles(*args, **kwargs))

    def assets(*args, **kwargs):
        # A5 predict's final audit follows del model/empty_cache. Its initial
        # pre-import audit must remain in the original initialization phase.
        if pacer.training_started:
            pacer.boundary('cpu_maintenance', force=True)
            counts['post_prediction_cpu_audits'] += 1
        return original_assets(*args, **kwargs)

    worker._import_runtime = imports
    worker.fixed_tiles = tiles
    worker._verify_assets = assets

    def unchanged():
        return all(getattr(worker, name) is value for name, value in originals.items())

    return {'unchanged': unchanged, 'original_predict_code': originals['predict'].__code__,
            'math_functions_replaced': False, 'rng_calls_added': False, 'counts': counts}


def run_prediction_and_complete(worker, pacer, *, state, binding, write_once, completion):
    code = worker.main()
    if type(code) is not int or code != 0:
        return code
    if not state['unchanged']() or worker.predict.__code__ is not state['original_predict_code']:
        raise ValueError('lab_quiescence_original_math_changed')
    before = pacer.evidence()
    if (before.get('binding') != binding or before.get('training_gate_opened') is not True
            or type(before.get('completed_quiet_windows')) is not int
            or before['completed_quiet_windows'] < 2 or type(before.get('last_release')) is not dict):
        raise ValueError('lab_quiescence_completed_prediction_gates_required')
    prior_sequence = before['last_release'].get('sequence')
    # WorkerPacer synchronizes the owned context, publishes a drained ACK and
    # waits for the matching fresh quiet release. No CUDA is called afterwards.
    released = pacer.boundary('training', force=True)
    after = pacer.evidence()
    last = after.get('last_release')
    if (released is not True or after.get('binding') != binding
            or after.get('training_gate_opened') is not True
            or type(after.get('completed_quiet_windows')) is not int
            or after['completed_quiet_windows'] != before['completed_quiet_windows'] + 1
            or type(prior_sequence) is not int or type(last) is not dict
            or last.get('sequence') != prior_sequence + 1 or last.get('stage') != 'training'):
        raise ValueError('lab_quiescence_final_prediction_quiet_release_required')
    write_once('quiescence-compute-finished.json', {
        'schema_version': 1, 'purpose': 'quiescent_gpu_compute_finished_v1',
        'binding': binding, 'last_release': last, 'no_more_gpu_launches': True})
    completion.update(marker_published=True, successful_entrypoint_returncode=code,
                      original_main_completed=True, fresh_final_training_quiet_release=True,
                      no_cuda_calls_after_marker_in_frontend=True)
    return code


def run_entrypoint(spec, *, guard, torch, protocol):
    """Only the registered DEV guardian invokes this after owned runtime gates."""
    if (spec.policy.mode != 'shared_dfine_dev_inference'
            or spec.command.inference_scope != INFERENCE_SCOPE
            or guard.INFERENCE_SCOPE != INFERENCE_SCOPE
            or spec.command.entrypoint_sha256 != A5_SHA
            or spec.command.arguments[:2] != ('predict', '--assets')):
        raise ValueError('lab_quiescence_fixed_prediction_entrypoint_required')
    identity = guard.read_identity(os.getpid())
    if identity.uid != spec.own_uid or identity.cwd != spec.cwd or identity.pgid != identity.pid:
        raise ValueError('lab_quiescence_worker_identity_unverified')

    def read_file(name):
        return guard._quiescence_read_json(spec, name)

    expected = read_file('quiescence-binding.json')
    protocol.binding(expected)
    if expected['worker'] != {key: getattr(identity, key) for key in ('pid', 'uid', 'start_ticks', 'pgid')}:
        raise ValueError('lab_quiescence_recorded_worker_changed')

    def write_once(name, value):
        if not (re.fullmatch(r'quiescence-ack-[0-9]{6}\.json', name)
                or name in ('quiescence-worker-result.json', 'quiescence-compute-finished.json')):
            raise ValueError('lab_quiescence_worker_output_path_changed')
        guard._quiescence_write_once(spec, name, value, producer='worker')

    pacer = protocol.WorkerPacer(expected, write_once=write_once, read_optional=read_file,
                                synchronize=torch.cuda.synchronize)
    raw = guard._runtime_bytes(Path(spec.command.entrypoint), spec.own_uid,
                               limit=512 * 1024, expected_sha256=A5_SHA)
    worker = ModuleType('_registered_original_a5_quiescent_prediction')
    worker.__file__ = spec.command.entrypoint
    sys.modules[worker.__name__] = worker
    exec(compile(raw, spec.command.entrypoint, 'exec'), worker.__dict__)
    state = install(worker, pacer, expected_torch=torch)
    primary = None
    completion = {'marker_published': False, 'successful_entrypoint_returncode': None}
    try:
        if not state['unchanged']() or worker.predict.__code__ is not state['original_predict_code']:
            raise ValueError('lab_quiescence_original_math_changed')
        return run_prediction_and_complete(worker, pacer, state=state, binding=expected,
                                           write_once=write_once, completion=completion)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            value = {'schema_version': 1, 'purpose': protocol.PURPOSE,
                     'mathematical_a5_sha256': A5_SHA,
                     'original_predict_code_unchanged': worker.predict.__code__ is state['original_predict_code'],
                     'mathematical_function_objects_unchanged': state['unchanged'](),
                     'pacing': pacer.evidence(), 'tile_pacing': dict(state['counts']),
                     'initialization_cuda_transfers_have_hard_burst_bound': False,
                     'single_tile_has_hard_compute_burst_bound': False, 'rng_calls_added': False,
                     'hard_compute_partition': False, 'zero_impact_claimed': False,
                     'completion': dict(completion)}
            write_once('quiescence-worker-result.json', value)
        except BaseException:
            if primary is None:
                raise
