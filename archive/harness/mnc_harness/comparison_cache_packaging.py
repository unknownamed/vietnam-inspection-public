"""CPU byte packaging only; does not run or certify a backbone/model/exporter."""
from __future__ import annotations
import hashlib
import math
from pathlib import Path
import struct

from .comparison_cache import CachePhase,POLICY,SCHEMA,DATASET_SHA,canonical,digest,validate_index
from .candidate_runtime import _plain
from .experiments import ArtifactFile


def from_raw_result(result,descriptors):
    """Retain original FP32 grid values; no resizing, smoothing or GT access."""
    samples=result.get('samples')
    if type(samples) is not dict or set(samples)!=set(descriptors):raise ValueError('cache_pack_exact_raw_membership_required')
    for identity in sorted(samples):
        row=samples[identity];descriptor=descriptors[identity]
        if (type(row) is not dict or set(row)!={'image_sha256','image_score','tile_scores','score_grid'}
                or row['image_sha256']!=descriptor['image_sha256'] or type(row['tile_scores']) is not list
                or len(row['tile_scores'])!=63 or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in row['tile_scores'])
                or type(row['image_score']) not in (int,float) or not math.isfinite(row['image_score'])
                or row['image_score']!=max(row['tile_scores'])):raise ValueError('cache_pack_raw_model_row_changed')
        grid=row['score_grid'];height=(descriptor['height']+7)//8;width=(descriptor['width']+7)//8
        if type(grid) is not list or len(grid)!=height or any(type(r) is not list or len(r)!=width for r in grid):
            raise ValueError('cache_pack_original_cell8_geometry_required')
        flat=[v for r in grid for v in r]
        if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in flat):raise ValueError('cache_pack_raw_nonfinite')
        yield identity,struct.pack('<%df'%len(flat),*flat)


def from_normal_spool(path,ordered_descriptors,*,expected_sha256):
    """The original499 order determines byte offsets; preserve each raw byte."""
    path=Path(path).absolute();_plain(path);h=hashlib.sha256()
    with path.open('rb') as stream:
        for row in ordered_descriptors:
            count=((row['height']+7)//8)*((row['width']+7)//8)*4;raw=stream.read(count);h.update(raw)
            if len(raw)!=count:raise ValueError('cache_pack_partial_normal_spool')
            yield row['sample_id'],raw
        if stream.read(1):raise ValueError('cache_pack_normal_spool_trailing_bytes')
    if h.hexdigest()!=expected_sha256:raise ValueError('cache_pack_normal_spool_sha256_changed')


def package_phase(output,*,role,descriptors,grids,bank_scopes,lineage_sha256):
    """Write a new exclusive directory. An incomplete index is never published.

    A complete origin verifier must independently relate resulting pins to the
    actual model receipts; this byte operation grants no execution trust.
    """
    output=Path(output).absolute();_plain(output)
    if role not in ('TRAIN','DEV') or not descriptors or set(bank_scopes)!=set(descriptors):
        raise ValueError('cache_pack_phase_scope_invalid')
    output.mkdir(parents=True,exist_ok=False);data=output/'score-grids.f32';index=output/'index.json'
    seen=set();offset=0;rows={};pack=hashlib.sha256()
    with data.open('xb') as stream:
        for identity,raw in grids:
            if identity not in descriptors or identity in seen or type(raw) is not bytes:raise ValueError('cache_pack_duplicate_or_foreign_grid')
            d=descriptors[identity];r=(d['height']+7)//8;c=(d['width']+7)//8
            if len(raw)!=r*c*4 or any(not math.isfinite(v[0]) or v[0]<0 for v in struct.iter_unpack('<f',raw)):
                raise ValueError('cache_pack_raw_grid_invalid')
            rows[identity]={'image_sha256':d['image_sha256'],'width':d['width'],'height':d['height'],
                'rows':r,'columns':c,'offset':offset,'bytes':len(raw),'sha256':digest(raw),'bank_scope':bank_scopes[identity]}
            stream.write(raw);pack.update(raw);offset+=len(raw);seen.add(identity)
        stream.flush()
    if seen!=set(descriptors):raise ValueError('cache_pack_missing_grid')
    value={'schema_version':1,'kind':SCHEMA,'role':role,'dataset_manifest_sha256':DATASET_SHA,
        'lineage_sha256':lineage_sha256,'policy':POLICY,'data_sha256':pack.hexdigest(),'data_bytes':offset,'samples':rows}
    raw=canonical(value);validate_index(raw,role=role,data_sha256=pack.hexdigest(),data_bytes=offset,
        expected_samples=descriptors,lineage_sha256=lineage_sha256)
    with index.open('xb') as stream:stream.write(raw)
    return CachePhase(role=role,index=ArtifactFile(path=index,sha256=digest(raw)),data=ArtifactFile(path=data,sha256=pack.hexdigest()))
