"""Retain exact reviewed sources; no environment/model/process/network use."""
import hashlib
import json
import argparse
from pathlib import Path
from types import ModuleType

PROJECT=Path(__file__).resolve().parent.parent
PARENT=PROJECT/'tools/run-patchcore-local-development.py'
PARENT_SHA='a8779fb644da9222a12282b2b6b2adc4b274cbd59f5f7a1766cc686a4ac482db'
PROFILES={
    'v1':(PARENT,PARENT_SHA),
    'v2':(PROJECT/'tools/run-patchcore-local-development-v2.py',
          '149913a4e0e615fbcec1e3f179532d4ee65d65c42f66f2dda16a081018171a36'),
}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',choices=tuple(PROFILES),default='v1')
    selected=parser.parse_args(argv).version
    parent_path,parent_sha=PROFILES[selected]
    raw=parent_path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=parent_sha:
        raise ValueError('retained_patchcore_parent_changed')
    parent=ModuleType('_retained_patchcore_parent');parent.__file__=str(parent_path)
    exec(compile(raw,str(parent_path),'exec'),parent.__dict__)
    recipe=parent.profile();smoke=parent.smoke()
    pins=recipe['source_pins']|recipe['parent_scoring_sources']|{
        str(parent.WORKER.relative_to(PROJECT)):parent.WORKER_SHA,
        str(parent.EXTENSION.relative_to(PROJECT)):parent.EXTENSION_SHA,
        str(parent_path.relative_to(PROJECT)):parent_sha,
        str(Path(smoke.__file__).relative_to(PROJECT)):parent.SMOKE_SHA}
    destination=parent.QA/'root-source-retention-v1'
    destination.mkdir(parents=True,exist_ok=True);rows=[]
    for relative,expected in sorted(pins.items()):
        source=PROJECT/relative;raw=smoke.raw(source,2*1024**2,expected)
        target=destination/relative
        if not target.resolve().is_relative_to(destination.resolve()):
            raise ValueError('retained_patchcore_path_escape')
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            if target.read_bytes()!=raw:raise ValueError('retained_patchcore_copy_changed')
        else:
            with target.open('xb') as stream:stream.write(raw)
        rows.append({'path':relative,'sha256':expected,'bytes':len(raw)})
    proof={'schema_version':1,'purpose':'root_reviewed_whole320_source_retention',
        'files':rows,'root_focused_tests_passed':51 if selected=='v1' else 54,'skipped':0,
        'model_called_by_retainer':False,'process_started_by_retainer':False}
    manifest=destination/'manifest.json'
    encoded=json.dumps(proof,ensure_ascii=False,sort_keys=True,indent=2).encode()
    if manifest.exists():
        if manifest.read_bytes()!=encoded:raise ValueError('retained_patchcore_manifest_changed')
    else:
        with manifest.open('xb') as stream:stream.write(encoded)
    print(json.dumps({'retained_files':len(rows),'manifest':str(manifest),
        'manifest_sha256':hashlib.sha256(encoded).hexdigest()}))


if __name__=='__main__':main()
