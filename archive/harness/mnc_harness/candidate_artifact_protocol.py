"""Trusted future coding hint, with no candidate/runtime execution authority."""
from __future__ import annotations
import json

PROTOCOL='complete_model_dir_artifact_inventory_v1'
FIT_CONTRACT=(
    "Candidate worker interface (fixed trusted execution contract):\n"
    "Define fit(samples, output_dir, config) and predict(image_path, artifact, config).\n"
    "fit must return a nonempty dict (at most 64 entries) of stable identifier keys "
    "to file paths inside output_dir. EVERY file created anywhere in output_dir must "
    "be returned exactly once, including prerequisite, diagnostic, provenance and checkpoint files. "
    "Do not create output-manifest.json; the trusted worker creates it after checking the exact inventory. "
    "If you create prerequisite.json, include e.g. 'prerequisite': 'prerequisite.json' in the return dict. "
    "Do not hide an output or weaken the worker to bypass this check.\n"
    "A previous candidate omitted prerequisite.json and failed this artifact contract before DEV evaluation. "
    "Its failure and token cost remain recorded; it has no verified DEV metrics or retained optimizer counter. "
    "This is an interface constraint, not evidence that the model performs well.\n"
)


def prompt_with_contract(prompt):
    """Keep every old instruction/data value; only add the contract and reorder.

    Invariant seed/source data precedes the changing method. This promises no
    cache hit or token saving and does not truncate context or reasoning.
    """
    if type(prompt) is not str or len(prompt.encode())>2*1024**2:
        raise ValueError('artifact_protocol_prompt_invalid')
    begin,end='SOURCE_DATA_BEGIN\n','\nSOURCE_DATA_END\n'
    if prompt.count(begin)!=1 or prompt.count(end)!=1:
        raise ValueError('artifact_protocol_prompt_boundary_invalid')
    prefix,rest=prompt.split(begin,1);text,suffix=rest.rsplit(end,1)
    value=json.loads(text)
    if type(value) is not dict or set(value)!={'method','seed_fingerprint','sources'}:
        raise ValueError('artifact_protocol_codegen_payload_required')
    ordered={key:value[key] for key in ('seed_fingerprint','sources','method')}
    replacement=json.dumps(ordered,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    return prefix+FIT_CONTRACT+begin+replacement+end+suffix
