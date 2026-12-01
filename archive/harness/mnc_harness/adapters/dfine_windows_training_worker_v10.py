"""Pinned V8 TRAIN body plus the reviewed publish1000 then own-stop hook."""
from __future__ import annotations
import ast,hashlib
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[2]
BASE=PROJECT/'mnc_harness/adapters/dfine_windows_training_worker_v8.py'
BASE_SHA='466c780132286084c1141364c72e5e4f15ad4fec5b208d0c364968c49ba30b88'


def build_worker():
    raw=BASE.read_bytes()
    if len(raw)>512*1024 or hashlib.sha256(raw).hexdigest()!=BASE_SHA:raise ValueError('dfine_windows_train_fixed_worker_changed')
    tree=ast.parse(raw);counts={'contract':0,'publisher':0,'target':0}
    class Trial(ast.NodeTransformer):
        def visit_Constant(self,node):
            if node.value=='mnc_harness/dfine_windows_training_contract_v8.py':
                counts['contract']+=1;return ast.copy_location(ast.Constant('mnc_harness/dfine_windows_training_contract_v10.py'),node)
            return node
        def visit_keyword(self,node):
            if node.arg=='registered_publishers' and ast.unparse(node.value)=="{io_pin['sha256'], contract.MIGRATION['worker'][1]}":
                counts['publisher']+=1;node.value=ast.parse("{io_pin['sha256']}",mode='eval').body;return node
            return self.generic_visit(node)
        def visit_Assign(self,node):
            if ast.unparse(node)=='pilot_state = contract.normal_measurement_state()':
                counts['target']+=1
                return ast.parse("""
contract.require(manifest.get('trial_target_updates')==(1000 if resume['updates']<1000 else None),'fixed_trial_target_for_current_tip_required')
if resume['updates']<1000:
    pilot_state=pilot.install_worker_pilot(a5,io_state=state,publication=publication,output=cwd/'training',target_updates=1000)
    pilot_state.update(purpose=contract.NORMAL_MEASUREMENT,measurement_source_sha256=contract.LOCAL_PILOT_SHA,
        normal_policy_sha256=contract.fingerprint(contract.NORMAL_POLICY),fixed_target_stop_installed=True)
else:
    pilot_state=contract.normal_measurement_state()
""").body
            return self.generic_visit(node)
    tree=Trial().visit(tree);ast.fix_missing_locations(tree)
    if counts!={'contract':2,'publisher':1,'target':1}:raise ValueError('dfine_windows_train_fixed_trial_worker_shape_changed')
    namespace={'__file__':str(Path(__file__).resolve()),'__name__':'_fixed_v10_native_worker'}
    exec(compile(tree,str(BASE),'exec'),namespace);return namespace


def main(argv=None):return build_worker()['main'](argv)
if __name__=='__main__':raise SystemExit(main())
