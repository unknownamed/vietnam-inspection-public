"""Explicit synthetic private-file readback; no filesystem/model authority."""
import base64
from copy import deepcopy
from mnc_harness import lab_training_guard_v5 as guard


def publication(folder,binding,*,epoch=1,index=0,sha='6'*64,size=1000):
    updates=epoch*63+index//16;generation='checkpoint-u%08d-'%updates+'a'*32
    relative='checkpoints/'+generation
    def record(path,value):
        raw=guard.canonical(value).encode()
        return {'path':path,'sha256':guard.fingerprint(value),'bytes':len(raw),'value':value,
            'raw_base64':base64.b64encode(raw).decode(),'identity':{'device':1,'inode':len(path)+100,
            'uid':1015,'mode':'0600','nlink':1,'regular_file':True}}
    side={'schema_version':1,'path':generation+'.pth','sha256':sha,'bytes':size,'binding':binding,
        'settings_sha256':binding['settings_sha256'],'purpose':'training','cursor':{'epoch':epoch,'index':index},
        'updates':updates,'committed_exposures':epoch*998+index,'gradients_pending':False,
        'checkpoint_protocol':guard.CHECKPOINT_PROTOCOL,'generation_id':generation,
        'publication_source_sha256':guard.TRAINING_WORKER_SHA256,'migration_attestation_sha256':None,**guard.fp32_precision_evidence()}
    receipt=record(folder+'/'+relative+'.receipt.json',side)
    commit={'schema_version':1,'purpose':'dfine_training_checkpoint_commit_v1','checkpoint_protocol':guard.CHECKPOINT_PROTOCOL,
        'generation_id':generation,'payload':{'path':relative+'.pth','sha256':sha,'bytes':size},
        'receipt':{'path':relative+'.receipt.json','sha256':receipt['sha256'],'bytes':receipt['bytes']},'previous_commit':None,
        'binding_sha256':guard.fingerprint(binding),**{k:side[k] for k in ('settings_sha256','cursor','updates','committed_exposures',
        'gradients_pending','publication_source_sha256','migration_attestation_sha256')},**guard.fp32_precision_evidence()}
    commit_row=record(folder+'/'+relative+'.commit.json',commit)
    pointer={'schema_version':1,'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':guard.CHECKPOINT_PROTOCOL,
        'selection':'latest','generation_id':generation,'commit':{'path':relative+'.commit.json','sha256':commit_row['sha256'],'bytes':commit_row['bytes']}}
    pointer_row=record(folder+'/latest.checkpoint.json',pointer)
    audit={'checkpoint_receipt':receipt,'checkpoint_commit':commit_row,'checkpoint_pointer':pointer_row,
        'checkpoint_related_metadata':[receipt,commit_row,pointer_row],
        'checkpoint_related_payloads':[{'path':folder+'/'+relative+'.pth','bytes':size,'identity':deepcopy(receipt['identity'])}]}
    durable={'path':folder+'/'+relative+'.pth','sha256':sha,'bytes':size,
        **{k:{a:row[a] for a in ('path','sha256')} for k,row in [('receipt',receipt),('commit',commit_row),('pointer',pointer_row)]},
        **{k:side[k] for k in ('binding','settings_sha256','cursor','updates','committed_exposures','purpose','gradients_pending','checkpoint_protocol')},
        **guard.fp32_precision_evidence()}
    return side,durable,audit
