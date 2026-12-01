"""Current Thread query with explicitly pinned historical registrations.

Reading an older report reuses its original verifier. It never starts a query.
"""
from pathlib import Path
from .thread_context25_type_engine_v1 import ThreadContext25TypeEngine as OriginalEngine
from .thread_context25_type_query_verifier_v1 import ROOT,pin,require

class ThreadContext25TypeEngine(OriginalEngine):
    def __init__(self,*,data_dir,source_freeze):
        super().__init__(data_dir=data_dir,source_freeze=source_freeze)
        refs=self.static.get('allowed_historical_source_registrations',[])
        require(type(refs) is list,'explicit_history_registration_allowlist')
        self._history={}
        for ref in refs:
            require(set(ref)=={'path','sha256','bytes'} and all(pin(ref['path'])[k]==ref[k] for k in ('sha256','bytes')),'exact_history_source_registration')
            actual=str((ROOT/ref['path']).resolve())
            require(actual in self.verifier.static_sources and self.verifier.static_sources[actual]['sha256']==ref['sha256'],'history_registration_frozen_as_source')
            require(ref['sha256'] not in self._history,'unique_history_registration')
            self._history[ref['sha256']]=(dict(ref),None)
        require(str(Path(__file__).resolve()) in self.verifier.static_sources,'history_engine_registered')

    def verify_result(self,result,snapshot,crop_binding):
        self.verify_sources()
        origin=result['evidence']['source_registration']
        if origin==self.source_pin:
            return super().verify_result(result,snapshot,crop_binding)
        ref,engine=self._history.get(origin.get('sha256'),(None,None))
        require(ref is not None and pin(origin['path'])==origin and str((ROOT/ref['path']).resolve())==str(Path(origin['path']).resolve())
                and all(ref[k]==origin[k] for k in ('sha256','bytes')),'historical_registration_not_authorized')
        if engine is None:
            engine=OriginalEngine(data_dir=self.data_dir,source_freeze=origin['path'])
            self._history[ref['sha256']]=(ref,engine)
        engine.verify_result(result,snapshot,crop_binding)
        self.verify_sources()
