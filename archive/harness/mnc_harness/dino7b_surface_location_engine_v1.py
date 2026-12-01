"""Confirmed fullframe broker -> frozen owned native9 executor -> retained result.

Construction and retained replay never start inference. Only explicit assess
calls prepare/execute; the registered executor owns all resource/exit checks.
"""
from copy import deepcopy
from pathlib import Path
from threading import Lock
from types import ModuleType, SimpleNamespace
from uuid import UUID, uuid4
import hashlib
import json
import os
import sys

from .dino7b_surface_location_contract_v1 import (
    ROOT, CUT, HEAD_SHA, HEAD_STATE_SHA, STATS_SHA, canonical, digest,
    geometry, profile, read_pin, require, require_native_request, signed_components,
)
from .roi_inspection_provider import prepare_roi_crops

PARENT = 'qa-output/surface7b-location-query9-v1/run-owned-query9-v1.py'
RUNTIME = ROOT/'runtime/surface7b-location-query9-v1'
QA = ROOT/'qa-output/surface7b-location-query9-v1'


def write(path, value=None, raw=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = raw if raw is not None else (canonical(value)+'\n').encode('utf-8')
    with path.open('xb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body)}


class SurfaceLocationEngine:
    def __init__(self, reviews, source_freeze, *, catalog_sha256):
        self.reviews = reviews
        self.source_path = Path(source_freeze).resolve()
        raw = read_pin(self.source_path)
        self.source_pin = {'path': str(self.source_path), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
        self.static = json.loads(raw)
        require(self.static['review_state'] == 'Root_reviewed_frozen', 'Root_reviewed_source_freeze_required')
        gpu = self.static.get('execution_gpu_uuid')
        require(type(gpu) is str and gpu.startswith('GPU-') and str(UUID(gpu[4:])) == gpu[4:],
                'Root_explicit_canonical_execution_GPU_required')
        self.sources = {str((ROOT/p['path']).resolve()): p for p in self.static['source_pins']}
        require(len(self.sources) == len(self.static['source_pins']), 'unique_source_registration')
        require(str((ROOT/PARENT).resolve()) in self.sources, 'owned_native9_executor_source_required')
        binding, self.policy, self.best = profile(catalog_sha256)
        self.recipe = SimpleNamespace(binding=binding)
        self.lock = Lock()
        self.last = None
        self.verify_sources()

    def verify_sources(self):
        raw = read_pin(self.source_path, self.source_pin['sha256'])
        require(len(raw) == self.source_pin['bytes'], 'source_freeze_size')
        for row in self.sources.values():
            require(len(read_pin(row['path'], row['sha256'])) == row['bytes'], 'registered_source_size')
        require(os.environ.get('CUDA_VISIBLE_DEVICES') == '', 'API_CPU_hidden_context')

    def _parent(self):
        row = self.sources[str((ROOT/PARENT).resolve())]
        raw = read_pin(row['path'], row['sha256'])
        module = ModuleType('_Surface_native9_parent_'+uuid4().hex)
        module.__file__ = str(ROOT/PARENT)
        sys.modules[module.__name__] = module
        exec(compile(raw, module.__file__, 'exec'), module.__dict__)
        return module

    def _project(self, proof, request, broker):
        require(type(proof) is dict and proof['request_sha256'] == digest(request)
                and proof['broker_sha256'] == broker['sha256'] and proof['image'] == request['image']
                and proof['model_binding'] == self.recipe.binding.model_dump()
                and proof['head_checkpoint_sha256'] == HEAD_SHA and proof['cutoff'] == CUT
                and proof['tile_grid'] == self.policy['tile_grid']
                and all(type(proof[k]) is int for k in ('new_backbone_forwards', 'head_inference_tiles',
                    'new_optimizer_updates', 'REF_CAL_forwards'))
                and proof['new_backbone_forwards'] == proof['head_inference_tiles'] == 9
                and proof['new_optimizer_updates'] == proof['REF_CAL_forwards'] == 0
                and proof['cleanup_verified'] is proof['source_post_verified'] is proof['ssh_connection_closed'] is True
                and type(proof['remaining_processes']) is int and proof['remaining_processes'] == 0,
                'verified_native9_query_binding_and_cleanup')
        maps = proof['tile_logits']
        locations = signed_components(maps)
        score = max(v for tile in maps for row in tile for v in row)
        return {'role': 'SURFACE_NATIVE9_LOCATION_ASSESSMENT', 'request_sha256': digest(request),
                'image': deepcopy(request['image']), 'roi_version': request['roi_version'], 'roi_sha256': request['roi_sha256'],
                'model_binding': self.recipe.binding.model_dump(),
                'image_assessment': {'is_defect': score > CUT, 'logit': score, 'cutoff': CUT,
                    'score_is_probability': False, 'confidence': None, 'defect_type': None},
                'locations': [{**r, 'defect_type': None, 'confidence': None} for r in locations],
                'execution_receipt': deepcopy(proof['execution_receipt']), 'execution_receipt_sha256': proof['execution_receipt']['sha256'],
                'cleanup_verified': True, 'remaining_processes': 0, 'actual_backbone_forwards': 9,
                'head_inference_tiles': 9, 'new_optimizer_updates': 0, 'REF_CAL_forwards': 0,
                'operator_review_decision_changed': False, 'factory_qualified': False}

    def assess(self, request, image_path):
        self.verify_sources()
        require_native_request(request, self.recipe.binding)
        require(self.lock.acquire(False), 'one_owned_query_at_a_time')
        self.last = None
        try:
            state = self.reviews.get(request['inspection_id'])
            expected = {'expected_revision': request['inspection_revision'], 'expected_roi_version': request['roi_version'],
                        'expected_review_revision': state['review']['review_revision']}
            bound = self.reviews.execution_binding(request['inspection_id'], model=self.recipe.binding, **expected)
            require(bound['request'] == request, 'exact_current_reference_confirmation')
            crops = prepare_roi_crops(request, image_path)
            require(len(crops) == 1 and crops[0].width == 2448 and crops[0].height == 2048
                    and crops[0].pixel_sha256 == request['image']['decoded_pixel_sha256'], 'original_fullframe_pixels')
            original = read_pin(image_path, request['image']['image_sha256'], limit=16*1024**2)
            session = str(uuid4())
            write(RUNTIME/'once'/(digest(bound)+'.json'), {'session_id': session,
                'confirmed_binding_sha256': digest(bound), 'source_registration': self.source_pin,
                'automatic_retry': False})
            local, qa = RUNTIME/session, QA/session
            local.mkdir(parents=True, exist_ok=False)
            qa.mkdir(parents=True, exist_ok=False)
            original_pin = write(local/'original.png', raw=original)
            request_pin = write(local/'operator-request.json', request)
            cohort = write(local/'cohort.json', {'schema_version': 1, 'role': 'SURFACE_FULLFRAME_NATIVE9_INPUT',
                'request': request_pin, 'request_sha256': digest(request), 'image': request['image'],
                'region': request['regions'][0], 'tile_grid': self.policy['tile_grid']})
            inputs = write(local/'inputs.json', {'schema_version': 1, 'cohort_sha256': cohort['sha256'], 'samples': [{
                'role': 'QUERY', 'sample_id': digest(request), 'image_path': original_pin['path'],
                **request['image']}]})
            broker = write(local/'binding.json', {'schema_version': 1,
                'purpose': 'server_owned_Surface_location_native9_QUERY_v1', 'session_id': session,
                'request': request_pin, 'request_sha256': digest(request), 'inputs': inputs, 'cohort': cohort,
                'model_binding': request['model_binding']})
            sources = deepcopy(self.static['source_pins']) + [original_pin, request_pin, inputs, cohort, broker]
            freeze = write(qa/'query-source-freeze.json', {**self.static, 'source_pins': sources,
                'static_registration': self.source_pin, 'query_broker': broker,
                'dynamic_data': 'server_owned_confirmed_original_Surface_fullframe_QUERY_only'})
            self.last = {'session_id': session, 'broker': broker, 'freeze': freeze, 'state': 'preparing'}
            parent = self._parent()
            parent.configure(broker['path'])
            prepared = parent.prepare(freeze['path'])
            require(prepared['state'] == 'prepared_no_compute', 'owned_native9_preparation_not_ready')
            self.reviews.validate_current_binding(request['inspection_id'], bound, model=self.recipe.binding, **expected)
            self.last['state'] = 'executing'
            execution = parent.execute(freeze['path'])
            self.last['execution'] = execution
            require(execution['state'] == 'complete_unscored', 'closed_owned_native9_query_required')
            proof = parent.verify_closed_result(execution['receipt'], broker)
            result = self._project(proof, request, broker)
            self.reviews.validate_current_binding(request['inspection_id'], bound, model=self.recipe.binding, **expected)
            result.update(reference_binding=bound, query_session_id=session, broker=broker,
                          source_registration=self.source_pin)
            result['retained_assessment'] = write(qa/'surface-assessment.json', result)
            self.last['state'] = 'complete_closed_native9'
            return self.verify_result(result, request, image_path)
        finally:
            self.lock.release()

    def verify_result(self, result, request, image_path):
        self.verify_sources()
        require_native_request(request, self.recipe.binding)
        require(str(UUID(result['query_session_id'])) == result['query_session_id'], 'canonical_query_session')
        retained = result['retained_assessment']
        require(Path(retained['path']).resolve() == QA/result['query_session_id']/'surface-assessment.json',
                'owned_retained_result_path')
        stored = json.loads(read_pin(retained['path'], retained['sha256']))
        require({k: v for k, v in result.items() if k != 'retained_assessment'} == stored
                and result['source_registration'] == self.source_pin, 'retained_result_and_registration')
        read_pin(image_path, request['image']['image_sha256'], limit=16*1024**2)
        broker = result['broker']
        require(Path(broker['path']).resolve() == RUNTIME/result['query_session_id']/'binding.json', 'owned_broker_path')
        proof = self._parent().verify_closed_result(result['execution_receipt'], broker)
        projected = self._project(proof, request, broker)
        require(all(projected[k] == result[k] for k in projected), 'actual_native9_projection_replay')
        return deepcopy(result)

    def public_result(self, result):
        value = deepcopy(result)
        for key in ('broker', 'retained_assessment', 'source_registration', 'reference_binding'):
            value.pop(key, None)
        value.pop('execution_receipt', None)
        value.pop('query_session_id', None)
        return value
