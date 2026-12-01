"""Stage exact reviewed diagnostic source/metadata; no candidate import or model read."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from mnc_harness.surface7b_train_response_diagnostic_v1 import HERE,LOCAL,CODEGEN,pin,checked,save,require,native_identity,qualify_codegen,normalize_metadata,source_check


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--Root-reviewed-candidate-sha256');p.add_argument('--source-inventory-sha256')
    p.add_argument('--candidate-qualification');p.add_argument('--candidate-qualification-sha256');a=p.parse_args()
    if not a.prepare:return 0
    require(bool(a.Root_reviewed_candidate_sha256 and a.source_inventory_sha256),'explicit_Root_candidate_and_boundary_review')
    ip=pin(HERE/'source-ready-inventory-v1.json');require(ip['sha256']==a.source_inventory_sha256,'Root_boundary_inventory');inv=checked(ip)
    rp=pin(CODEGEN/'codegen-result-v1.json');result=checked(rp);completion=checked(pin(CODEGEN/'owned-codegen-completion-v1.json'))
    require(bool(a.candidate_qualification and a.candidate_qualification_sha256),'explicit_qualified_derivative_receipt')
    qp=pin(a.candidate_qualification);require(qp['sha256']==a.candidate_qualification_sha256,'qualified_derivative_SHA');qualified=checked(qp)
    require(qualified['state']=='qualified_content_addressed_diagnostic_derivative_static_only' and qualified['Root_review_required'] is True
        and qualified['original_codegen_result']==rp and qualified['original_generated_source']==result['candidate']['source'],'preserved_original_failed_codegen_provenance')
    qualify_codegen(result,completion,reviewed_derivative=True)
    candidate=qualified['candidate'];cp=candidate['source'];require(cp['sha256']==a.Root_reviewed_candidate_sha256 and pin(cp['path'])==cp,'Root_reviewed_exact_candidate')
    require(qualified['Root_source_review']['state']=='Root_reviewed_frozen'
        and qualified['Root_source_review']['candidate_SHA']==cp['sha256'],'Root_full_generated_source_review')
    gate=checked(qualified['static_gate']);require(gate['state']=='qualified_reviewed_derivative_static_only_execution_blocked'
        and gate['derivative']['source']==cp and gate['candidate_execution'] is False and gate['execution_authority'] is False,'same_static_candidate')
    contractpin=pin(CODEGEN/'diagnostic-contract-v1.json');contract=checked(contractpin);original=checked(contract['original_inputs'])
    metadata=normalize_metadata(original,contract);HERE.mkdir(exist_ok=True);LOCAL.mkdir(parents=True,exist_ok=True)
    stage=LOCAL/'stage';source=stage/'source';(source/'src').mkdir(parents=True,exist_ok=False);(stage/'inputs').mkdir();output=LOCAL/'output';output.mkdir(exist_ok=False)
    target=source/'src/diagnostic.py';target.write_bytes(Path(cp['path']).read_bytes());require(pin(target)['sha256']==cp['sha256'],'staged_candidate_exact')
    normalized=save(HERE/'normalized-row-metadata-v1.json',metadata)
    assets=[]
    def add(name,ref):
        assets.append({**ref,'name':name,'identity':native_identity(ref['path'])})
    add('normalized_metadata',normalized)
    for step in ('200','400'):add('checkpoint'+step,contract['heads'][step]['checkpoint'])
    for i,row in enumerate(original['rows']):add(f'feature_{i:03d}',row['feature'])
    proof=pin(ROOT/'qa-output/os-isolation-ml/predict-receipt.json');old=checked(proof)
    require(old['state']=='succeeded' and old['cleanup_verified'] is old['payload_cleanup_verified'] is True,'reused_real_Torch_OS_proof')
    allsources=inv['source_pins']+[ip,contractpin,rp,qp,qualified['static_gate'],qualified['Root_source_review']['validator'],candidate['manifest'],
        pin(CODEGEN/'owned-codegen-completion-v1.json'),normalized,pin(target)]
    unique={}
    for ref in allsources:
        require(ref['path'] not in unique or unique[ref['path']]==ref,'consistent_diagnostic_source_pin')
        unique[ref['path']]=ref
    sources=list(unique.values())
    binding={'purpose':'one_originalTRAIN_paired_response_OS_isolated_diagnostic_v1','review_state':'Root_reviewed_frozen','candidate_source_reviewed':True,
        'source_pins':sources,'contract':contractpin,'candidate_source':cp,'candidate_fingerprint':candidate['fingerprint'],
        'stage_source':str(source),'output_dir':str(output),'normalized_metadata':normalized,'readonly_assets':assets,'existing_OS_proof':proof,
        'bubblewrap':pin(ROOT/'runtime/os-isolation/toolchain/extracted/usr/bin/bwrap'),
        'CPU_threads':1,'private_Job_memory_MiB':4096,'Linux_address_space_bytes':4294967296,'phase_timeout_seconds':300,
        'new_optimizer_updates':0,'head_row_views_exact':66518,'feature_bytes_exact':544915456,'new_7B_or_DEV_inference':0}
    source_check(binding);ref=save(HERE/'Root-diagnostic-binding-v1.json',binding)
    print(json.dumps({'state':'prepared_reviewed_OS_diagnostic_no_execution','binding':ref,'execute_argv':[sys.executable,str(ROOT/'tools/run-owned-surface7b-train-response-diagnostic-v1.py'),'--execute','--binding',ref['path'],'--binding-sha256',ref['sha256']]}))


if __name__=='__main__':main()
