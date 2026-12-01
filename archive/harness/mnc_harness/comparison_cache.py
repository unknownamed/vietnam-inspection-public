"""Phase-scoped frozen feature caches for actual CPU postprocessor development.

No model imports, feature extraction or execution at construction. A completed
cache-execution verifier remains a separate trusted application registration.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import struct
from threading import Lock

from . import candidate_runtime as base
from .comparison_candidate import ComparisonCandidateRuntime,DATASET_SHA
from .experiments import ArtifactFile

SCHEMA='frozen_patchcore512_grid_cache_v1'
EXPOSURE='all_499_normal_TRAIN_images_informed_global_coreset_selection_not_independent_LOO'
POLICY={'source':'fixed512_WR50_layer2_layer3_squared_L2_grid','cell_pixels':8,
    'raw_score_normalization':'none','normal_support_exclusion':'same_original_support_excluded',
    'normal_selection_exposure':EXPOSURE,'other_TRAIN_and_DEV_bank':'same_frozen_full_bank',
    'cache_use':'CPU_postprocessing_of_retained_raw_features_not_new_backbone_forward',
    'DEV_labels_in_cache':False,'factory_qualified':False,'confidence':None}


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class CachePhase:
    role:str
    index:ArtifactFile
    data:ArtifactFile

    def __post_init__(self):
        if self.role not in ('TRAIN','DEV') or type(self.index) is not ArtifactFile or type(self.data) is not ArtifactFile:
            raise ValueError('comparison_cache_phase_registration_invalid')


@dataclass(frozen=True)
class CacheRegistration:
    train:CachePhase
    dev:CachePhase
    lineage_sha256:str
    execution_proof:ArtifactFile

    def __post_init__(self):
        if (type(self.train) is not CachePhase or type(self.dev) is not CachePhase
                or self.train.role!='TRAIN' or self.dev.role!='DEV' or type(self.execution_proof) is not ArtifactFile
                or not base.re.fullmatch('[0-9a-f]{64}',self.lineage_sha256)):
            raise ValueError('comparison_cache_registration_invalid')
        if len({p.path.absolute() for p in self.assets})!=4:raise ValueError('comparison_cache_phase_paths_overlap')

    @property
    def assets(self):return (self.train.index,self.train.data,self.dev.index,self.dev.data)

    def metadata(self):
        row=lambda p:{'path':str(p.path.absolute()),'sha256':p.sha256}
        return {'schema_version':1,'purpose':'registered_phase_scoped_patchcore512_postprocess_v1',
            'lineage_sha256':self.lineage_sha256,'policy':POLICY,'execution_proof':row(self.execution_proof),
            'phases':{r.role:{'index':row(r.index),'data':row(r.data)} for r in (self.train,self.dev)}}

    @property
    def fingerprint(self):return digest(canonical(self.metadata()))


def validate_index(raw,*,role,data_sha256,data_bytes,expected_samples,lineage_sha256):
    """No label or arbitrary metadata fields can enter a candidate cache."""
    value=json.loads(raw)
    if (type(value) is not dict or set(value)!={'schema_version','kind','role','dataset_manifest_sha256',
            'lineage_sha256','policy','data_sha256','data_bytes','samples'} or value.get('schema_version')!=1
            or type(value.get('schema_version')) is not int or value['kind']!=SCHEMA or value['role']!=role
            or value['dataset_manifest_sha256']!=DATASET_SHA or value['lineage_sha256']!=lineage_sha256
            or canonical(value['policy'])!=canonical(POLICY) or value['data_sha256']!=data_sha256
            or type(value['data_bytes']) is not int or value['data_bytes']!=data_bytes
            or type(value['samples']) is not dict or set(value['samples'])!=set(expected_samples)):
        raise ValueError('comparison_cache_index_scope_changed')
    offset=0
    for identity,row in sorted(value['samples'].items(),key=lambda pair:pair[1].get('offset',-1)):
        expected=expected_samples[identity]
        if (set(row)!={'image_sha256','width','height','rows','columns','offset','bytes','sha256','bank_scope'}
                or any(type(row.get(k)) is not int for k in ('width','height','rows','columns','offset','bytes'))
                or any(row[k]!=expected[k] for k in ('image_sha256','width','height'))
                or row['rows']!=(row['height']+7)//8 or row['columns']!=(row['width']+7)//8
                or min(row['rows'],row['columns'])<=0 or row['rows']*row['columns']>1024**2
                or row['offset']!=offset or row['bytes']!=row['rows']*row['columns']*4
                or not base.re.fullmatch('[0-9a-f]{64}',row.get('sha256',''))
                or row['bank_scope'] not in ('own_support_excluded','frozen_full_bank')
                or role=='DEV' and row['bank_scope']!='frozen_full_bank'):
            raise ValueError('comparison_cache_grid_mapping_changed')
        offset+=row['bytes']
    if offset!=data_bytes:raise ValueError('comparison_cache_pack_inventory_changed')
    return value


def verify_cache(registration,dataset,*,verify_bytes=False):
    if type(registration) is not CacheRegistration:raise ValueError('comparison_cache_exact_registration_required')
    output={}
    for phase in (registration.train,registration.dev):
        for pin in (phase.index,phase.data):base._plain(pin.path)
        if base._hash_file(phase.index.path)!=phase.index.sha256:raise ValueError('comparison_cache_index_changed')
        descriptors={x.sample_id:x.model_dump(mode='json') for x in dataset.model_inputs(phase.role)}
        if len(descriptors)!=(542 if phase.role=='TRAIN' else 175):raise ValueError('comparison_cache_real_cohort_required')
        value=validate_index(phase.index.path.read_bytes(),role=phase.role,data_sha256=phase.data.sha256,
            data_bytes=phase.data.path.stat().st_size,expected_samples=descriptors,lineage_sha256=registration.lineage_sha256)
        # Exactly499 original TRAIN normals are excluded from their own selected
        # support; positive43 and DEV use the same immutable complete bank.
        if phase.role=='TRAIN':
            labels={x.sample_id:x for x in dataset.trusted_labels('TRAIN')}
            if sum(not x.is_defect for x in labels.values())!=499:raise ValueError('comparison_cache_TRAIN_class_counts_changed')
            for identity,row in value['samples'].items():
                if row['bank_scope']!=('frozen_full_bank' if labels[identity].is_defect else 'own_support_excluded'):
                    raise ValueError('comparison_cache_support_exclusion_changed')
        if verify_bytes:
            if base._hash_file(phase.data.path)!=phase.data.sha256:raise ValueError('comparison_cache_pack_changed')
            with phase.data.path.open('rb') as stream:
                for row in sorted(value['samples'].values(),key=lambda r:r['offset']):
                    raw=stream.read(row['bytes'])
                    if digest(raw)!=row['sha256'] or any(not math.isfinite(v[0]) or v[0]<0 for v in struct.iter_unpack('<f',raw)):
                        raise ValueError('comparison_cache_native_grid_changed')
                if stream.read(1):raise ValueError('comparison_cache_pack_trailing_bytes')
        output[phase.role]=value
    return output


class PhaseScopedComparisonCandidateRuntime(ComparisonCandidateRuntime):
    """Frozen evaluator/TRAIN protocol; only exact phase cache mounts differ."""
    def __init__(self,*args,cache_registration:CacheRegistration,**kwargs):
        if type(cache_registration) is not CacheRegistration:raise ValueError('comparison_cache_exact_registration_required')
        if 'readonly_assets' in kwargs:raise ValueError('comparison_cache_assets_are_registered_not_arbitrary')
        self.cache_registration=cache_registration;self._cache_phase=None;self._cache_lock=Lock()
        super().__init__(*args,readonly_assets=cache_registration.assets,**kwargs)

    def _configuration(self):
        return json.dumps({'base':json.loads(super()._configuration()),'cache':self.cache_registration.metadata()},
            sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)

    def _run(self,snapshot,stage,samples,phase,output_dir,artifact):
        if phase not in ('fit','predict') or not self._cache_lock.acquire(blocking=False):
            raise ValueError('comparison_cache_phase_or_concurrent_execution_invalid')
        try:
            self._cache_phase='TRAIN' if phase=='fit' else 'DEV'
            return super()._run(snapshot,stage,samples,phase,output_dir,artifact)
        finally:self._cache_phase=None;self._cache_lock.release()

    def _assets(self):
        if self._cache_phase not in ('TRAIN','DEV'):raise ValueError('comparison_cache_phase_not_bound')
        all_rows=super()._assets();names={'asset_0','asset_1'} if self._cache_phase=='TRAIN' else {'asset_2','asset_3'}
        rows=[row for row in all_rows if row['name'] in names]
        if len(rows)!=2:raise ValueError('comparison_cache_phase_assets_missing')
        return rows
