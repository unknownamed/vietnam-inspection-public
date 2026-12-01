"""Fixed Surface native9 closed-result bridge; no model or connection here."""
from pathlib import Path
from types import ModuleType
from uuid import uuid4
import sys

from .dino7b_surface_location_contract_v1 import ROOT, read_pin, require

PARENT = 'tools/run-lab-Surface-native9-query-v2.py'
GUARD = 'mnc_harness/Surface_native9_query_guard_v2.py'
SOURCE_PINS = {
    PARENT: 'e85b410ab4179d583d3c99570d5dd934cc356e18310e6aab3466f7270d157a26',
    GUARD: '0da7c01436a185ae9b41916956f54bf0f66e6a8d16852ace7e24d7039adea105',
}


def load_parent(sources):
    for name, sha in SOURCE_PINS.items():
        row = sources[str((ROOT / name).resolve())]
        raw = read_pin(name, sha)
        require(row['sha256'] == sha and row['bytes'] == len(raw), 'Surface_reviewed_sampled_stop_source')
    raw = read_pin(PARENT, SOURCE_PINS[PARENT])
    module = ModuleType('_Surface_native9_sampled_stop_' + uuid4().hex)
    module.__file__ = str(ROOT / PARENT)
    sys.modules[module.__name__] = module
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    original = module.verify_closed_result

    def strict_closed(receipt, broker):
        report = module.checked(receipt)
        require(report.get('execution_attempted') is True and len(report['audits']) == 2
                and all(a['receipt'].get('training_runtime_postexit_verified') is True for a in report['audits']),
                'Surface_normal_result_two_runtime_audits_required')
        spec = report['spec']
        require(spec['guardian_sha256'] == SOURCE_PINS[GUARD], 'Surface_exact_new_guardian')
        return original(receipt, broker)
    module.verify_closed_result = strict_closed
    return module
