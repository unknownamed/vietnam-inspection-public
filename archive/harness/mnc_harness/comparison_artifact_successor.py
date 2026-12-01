"""Versioned coding-protocol successor over the unchanged three-cycle history.

Only SHA-verified ancestor source is compiled. The coding prompt gains the
artifact contract and static-first JSON order. All execution/scoring/resource
functions remain ancestors' code. Original registration and ledgers stay put.
"""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from types import ModuleType

from . import comparison_launcher as original
from . import candidate_artifact_protocol as protocol

PROJECT=Path(__file__).resolve().parents[1]
ANCESTORS={
    'mnc_harness/coding.py':'cd1b186cf1c284eb1d08ad298cecfec9f7725f4999b19fe9c214bfb0b91cfc00',
    'mnc_harness/comparison_cache_autonomy.py':'15f8c9a960a277efcb2cee546dcec0de031560fa69e11adf098f9203233f6b95',
    'mnc_harness/comparison_launcher.py':'ab4e323a89a97fbf1afb5dfbf01b7ca008f8f95812fd96cce5f9d9cf27c94cf6',
}
ORIGINAL_REGISTRATION=PROJECT/'configs/comparison/patchcore512-autonomy-cache-v1.json'
ORIGINAL_SHA='4a62e5a9406f8031ff40942c533205db4d91ab7c4b9af85b2688d560c24e67b9'
HISTORY='configs/comparison/patchcore512-protocol-successor-history-v1.json'
HISTORY_SHA='38c9aae507c2285e389d43a5acfcd5a71518295b8b508ba79dfcad4a95cce747'
PROTOCOL_SHA='bff6bbd15d5e16c2ad1109c8abe2e0c654d91907d2879ee46b4171e8e5568eb3'
SUCCESSOR_FILE='mnc_harness/comparison_artifact_successor.py'
CLI_FILE='tools/run-comparison-artifact-successor.py'
_MODULES=None


def require(value,code):
    if value is not True:raise ValueError('comparison_successor_'+code)


def _raw(relative,sha):return original.read_pin(PROJECT/relative,sha)


def coding_tree(raw):
    tree=ast.parse(raw);cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='CodexCandidateBuilder')
    call=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='__call__')
    node=next(n for n in call.body if isinstance(n,ast.Assign) and any(isinstance(v,ast.Name) and v.id=='prompt' for v in n.targets))
    node.value=ast.Call(func=ast.Attribute(value=ast.Name(id='_artifact_protocol',ctx=ast.Load()),attr='prompt_with_contract',ctx=ast.Load()),args=[node.value],keywords=[])
    return ast.fix_missing_locations(tree)


def application_tree(raw):
    tree=ast.parse(raw)
    class RenameSelf(ast.NodeTransformer):
        def visit_Constant(self,node):
            if node.value=='comparison_cache_autonomy.py':return ast.copy_location(ast.Constant(value='comparison_artifact_successor.py'),node)
            return node
    return ast.fix_missing_locations(RenameSelf().visit(tree))


def launcher_tree(raw):
    tree=ast.parse(raw);fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='execute_one_cycle')
    owned_block=next(n for n in ast.walk(fun) if isinstance(n,ast.If) and ast.unparse(n.test)=='owned.exists()')
    replacement=ast.parse('_register_successor_under_lock(owned, raw, pin)').body[0]
    class ReplaceOwned(ast.NodeTransformer):
        def visit_If(self,node):return ast.copy_location(replacement,node) if node is owned_block else self.generic_visit(node)
    return ast.fix_missing_locations(ReplaceOwned().visit(tree))


def _compile(name,tree,**bindings):
    value=ModuleType('mnc_harness.'+name);value.__file__=str(Path(__file__).resolve());value.__package__='mnc_harness'
    value.__dict__.update(bindings);sys.modules[value.__name__]=value
    exec(compile(tree,value.__file__,'exec'),value.__dict__);return value


def modules():
    global _MODULES
    if _MODULES is not None:return _MODULES
    raws={path:_raw(path,sha) for path,sha in ANCESTORS.items()}
    _raw('mnc_harness/candidate_artifact_protocol.py',PROTOCOL_SHA);_raw(HISTORY,HISTORY_SHA)
    coding=_compile('_artifact_successor_coding_v1',coding_tree(raws['mnc_harness/coding.py']),_artifact_protocol=protocol)
    app=_compile('_artifact_successor_application_v1',application_tree(raws['mnc_harness/comparison_cache_autonomy.py']))
    app.CodexCandidateBuilder=coding.CodexCandidateBuilder
    # Ancestors remain pinned as ancestors; the derivative file is separately
    # present in inspect_application_implementation, never labelled old code.
    app.APPLICATION_PINS={**app.APPLICATION_PINS,'comparison_cache_autonomy.py':ANCESTORS['mnc_harness/comparison_cache_autonomy.py'],
        'candidate_artifact_protocol.py':PROTOCOL_SHA}
    launcher=_compile('_artifact_successor_launcher_v1',launcher_tree(raws['mnc_harness/comparison_launcher.py']),
        _register_successor_under_lock=_register_successor_under_lock)
    launcher.application=app
    launcher.SOURCE_FILES=tuple(sorted(set(original.SOURCE_FILES)|{SUCCESSOR_FILE,CLI_FILE,'mnc_harness/candidate_artifact_protocol.py',HISTORY}))
    frozen_load=launcher.load_registration
    def load_registration(path,pin):
        old=original.load_registration(ORIGINAL_REGISTRATION,ORIGINAL_SHA)
        new=frozen_load(path,pin)
        require({k:v for k,v in new.items() if k!='source_pins'}=={k:v for k,v in old.items() if k!='source_pins'},'only_coding_protocol_sources_may_change')
        require(all(new['source_pins'].get(k)==v for k,v in old['source_pins'].items()),'ancestor_source_pins_changed')
        return new
    launcher.load_registration=load_registration
    _MODULES=(coding,app,launcher);return _MODULES


def _query(root,database,table,order='rowid'):
    path=root/database;original.base._plain(path)
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON');db.row_factory=sqlite3.Row
        rows=[dict(r) for r in db.execute('SELECT * FROM '+table+' ORDER BY '+order).fetchmany(513)]
    require(len(rows)<=512,'bounded_history_required');return rows


def verify_history(root):
    """No DB writes; immutable original prefixes plus current known cleanup."""
    root=Path(root).absolute();require(root==PROJECT/original.ROOT,'same_persistent_root_required')
    history=json.loads(_raw(HISTORY,HISTORY_SHA))
    retained={}
    for entry in history['tables']:
        rows=_query(root,entry['database'],entry['table'],entry['order'])
        expected=entry['row_sha256'];actual=[original.digest(original.canonical(r)) for r in rows[:len(expected)]]
        require(len(rows)>=len(expected) and actual==expected,'original_ledger_prefix_changed')
        retained[(entry['database'],entry['table'])]=rows
    for key in [('experiments/experiments.sqlite3','jobs'),('planning/planning.sqlite3','planning_requests'),('coding/builds.sqlite3','builds')]:
        require(all(r['cleanup_verified']==1 for r in retained[key]),'unresolved_prior_cleanup')
    usage=retained[('controller/research.sqlite3','usage_ledger')]
    require(all(r['usage_status']=='reported' and type(r['consumed_tokens']) is int and r['consumed_tokens']>=0 for r in usage),'unknown_prior_usage')
    controller=_query(root,'controller/research.sqlite3','controller')[0]
    service=_query(root,'controller/research.sqlite3','research_service')[0]
    require(controller['tokens_used']==sum(r['consumed_tokens'] for r in usage)>=142806
        and controller['lease_owner'] is None and controller['safety_hold'] is None,'cost_or_owner_changed')
    require(service['state']=='stopped' and service['owner'] is None and service['cleanup_verified']==1,'service_not_quiescent')
    return {'history_sha256':HISTORY_SHA,'same_root':True,'original_prefixes_unchanged':True,
        'reported_tokens':controller['tokens_used'],'original_three_cycle_tokens':142806,'same_seed_and_planner_scope':True}


def _register_successor_under_lock(owned,raw,pin):
    require(owned==PROJECT/original.ROOT/'launch-registration.json','original_registration_path_changed')
    require(owned.is_file() and not owned.is_symlink() and owned.read_bytes()==original.read_pin(ORIGINAL_REGISTRATION,ORIGINAL_SHA),
        'original_launch_registration_changed')
    verify_history(owned.parent)
    require(original.digest(raw)==pin,'successor_registration_sha_changed')
    directory=owned.parent/'launch-successors';original.base._plain(directory);directory.mkdir(exist_ok=True)
    path=directory/(pin+'.json');original.base._plain(path)
    if path.exists():require(path.read_bytes()==raw,'successor_claim_changed')
    else:
        with path.open('xb') as stream:
            stream.write(raw);stream.flush()
            import os
            os.fsync(stream.fileno())


def registration_template():
    old=original.load_registration(ORIGINAL_REGISTRATION,ORIGINAL_SHA);launcher=modules()[2]
    return {**old,'source_pins':{p:original.base._hash_file(PROJECT/p) for p in launcher.SOURCE_FILES}}


def inspect_registration(path,pin):
    launcher=modules()[2];status=launcher.inspect_registration(path,pin)
    return {**status,'successor_protocol':protocol.PROTOCOL,'same_root_history':verify_history(PROJECT/original.ROOT),
        'predecessor_registration':{'path':str(ORIGINAL_REGISTRATION),'sha256':ORIGINAL_SHA}}


def execute_one_cycle(path,pin,*,cache_origin_verifier):
    # Same frozen lock, start/readiness/finally/cancellation implementation.
    result=modules()[2].execute_one_cycle(path,pin,cache_origin_verifier=cache_origin_verifier)
    return {**result,'successor_registration':{'path':str(Path(path).absolute()),'sha256':pin},
        'predecessor_registration':{'path':str(ORIGINAL_REGISTRATION),'sha256':ORIGINAL_SHA},
        'coding_protocol':protocol.PROTOCOL,'same_seed_and_planner_scope':True}
