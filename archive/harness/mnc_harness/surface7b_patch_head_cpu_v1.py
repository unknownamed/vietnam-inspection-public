"""Trusted fixed CPU patch classifier; no import-time tensor/model execution.

Original bbox-derived patch labels are weak supervision, not semantic GT.
The owned selected7B worker supplies already-pinned unit FP32 patch features.
"""
from pathlib import Path
import hashlib,json,math,os,struct,time

DIM=4096
STEPS=200
SEED=20261017
POSITIVE_ROWS=2795
NEGATIVE_ROWS=30464
TRAIN_ROWS=33259
TRAIN_BYTES=544915456

def require(value,code):
    if value is not True:raise ValueError('surface7B_CPU_head_'+code)
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def atomic(path,raw):
    path=Path(path);temporary=path.with_name(path.name+'.part')
    require(not path.exists(),'preserve_existing_output')
    with temporary.open('xb') as handle:
        os.chmod(temporary,0o600);handle.write(raw);handle.flush();os.fsync(handle.fileno())
    os.replace(temporary,path)
    return {'path':str(path),'sha256':sha(raw),'bytes':len(raw)}
def read_feature(pin,root):
    path=Path(pin['path']);before=path.lstat()
    require(path.is_relative_to(root) and path.is_file() and not path.is_symlink()
        and before.st_uid==1015 and before.st_nlink==1 and before.st_mode&0o777==0o600
        and before.st_size==pin['bytes'] and 0<before.st_size<=268435456,'owned_feature_chunk')
    raw=path.read_bytes();after=path.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
        and sha(raw)==pin['sha256'],'feature_chunk_changed')
    return raw
def fingerprint(model):
    output=hashlib.sha256()
    for name,tensor in sorted(model.state_dict().items()):
        require(tensor.device.type=='cpu' and str(tensor.dtype)=='torch.float32','CPU_FP32_state')
        values=tensor.detach().flatten().tolist();require(all(math.isfinite(x) for x in values),'finite_state')
        output.update(canonical({'name':name,'shape':list(tensor.shape),'dtype':'float32'}));output.update(b'\0')
        output.update(struct.pack('<'+'f'*len(values),*values))
    return output.hexdigest()

def train(torch,*,chunks,out,cohort_sha256,targets_sha256,normal_alias_sha256,boundary):
    """Exactly200 optimizer updates, fixed final checkpoint; no CAL/DEV access."""
    out=Path(out);started=time.monotonic();parts=[];ys=[];source_rows=[];row_sources=[]
    boundary()
    for part in chunks:
        values=read_feature(part['feature'],out);labels=part['labels']
        require(type(labels) is list and all(type(v) is bool for v in labels)
            and len(values)==len(labels)*DIM*4,'patch_labels_match_feature_rows')
        parts.append(torch.frombuffer(bytearray(values),dtype=torch.float32).clone().reshape(len(labels),DIM))
        require(len(part['row_sources'])==len(labels),'original_photo_GT_row_mapping')
        row_sources.extend(part['row_sources'])
        ys.extend(labels);source_rows.append({'sample_id':part['sample_id'],'rows':len(labels),'positive':sum(labels),'feature':part['feature']})
        boundary()
    require(len(ys)==TRAIN_ROWS and sum(ys)==POSITIVE_ROWS and len(ys)-sum(ys)==NEGATIVE_ROWS,'fixed_TRAIN_patch_coverage')
    data=torch.cat(parts,dim=0);parts=None
    require(data.device.type=='cpu' and data.dtype==torch.float32 and bool(torch.isfinite(data).all()),'finite_CPU_features')
    require(bool((torch.abs(torch.linalg.vector_norm(data,dim=1)-1)<=1e-4).all()),'unit_patch_features')
    target=torch.tensor(ys,dtype=torch.float32).reshape(-1,1)
    mean=data.mean(dim=0);std=data.std(dim=0,unbiased=False).clamp_min(1e-6)
    normalized=(data-mean)/std;data=None
    require(bool(torch.isfinite(normalized).all()),'finite_TRAIN_standardization')
    positive=torch.tensor([i for i,v in enumerate(ys) if v],dtype=torch.int64)
    negative=torch.tensor([i for i,v in enumerate(ys) if not v],dtype=torch.int64)
    sampling=torch.Generator(device='cpu');sampling.manual_seed(SEED)
    losses={};draws={'positive':0,'negative':0};photo_draws={};GT_draws={};ledger=[];checkpoints=[]
    for source in row_sources:
        photo_draws.setdefault(source['source_sample_id'],0)
        if source['original_GT_index'] is not None:GT_draws.setdefault(source['source_sample_id']+':'+str(source['original_GT_index']),0)
    with torch.inference_mode(False),torch.enable_grad(),torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(SEED)
        model=torch.nn.Linear(DIM,1,bias=True,device='cpu',dtype=torch.float32)
        before=fingerprint(model)
        optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01,betas=(.9,.999),eps=1e-8,amsgrad=False)
        for step in range(1,STEPS+1):
            boundary()
            ip=positive[torch.randint(len(positive),(256,),generator=sampling)]
            inn=negative[torch.randint(len(negative),(256,),generator=sampling)]
            indices=torch.cat((ip,inn));optimizer.zero_grad(set_to_none=True)
            loss=torch.nn.functional.binary_cross_entropy_with_logits(model(normalized[indices]),target[indices],reduction='mean')
            require(bool(torch.isfinite(loss)),'finite_TRAIN_loss')
            loss.backward()
            require(all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in model.parameters()),'finite_real_head_gradients')
            optimizer.step();draws['positive']+=256;draws['negative']+=256
            for index in indices.tolist():
                source=row_sources[index];sid=source['source_sample_id'];photo_draws[sid]=photo_draws.get(sid,0)+1
                if source['original_GT_index'] is not None:
                    label=sid+':'+str(source['original_GT_index']);GT_draws[label]=GT_draws.get(label,0)+1
            ledger.append({'step':step,'actual_weight_optimizer_step':int(optimizer.state[model.weight]['step'].item()),
                'actual_bias_optimizer_step':int(optimizer.state[model.bias]['step'].item()),
                'positive_draws':256,'negative_draws':256,'cumulative_positive_draws':draws['positive'],
                'cumulative_negative_draws':draws['negative'],'TRAIN_loss':float(loss.detach())})
            progress={'schema_version':1,'cohort_sha256':cohort_sha256,'optimizer_updates_completed':step,
                'optimizer_and_exposure_ledger':ledger,'patch_draws':draws,'source_photo_draws':photo_draws,
                'original_GT_draws':GT_draws,'last_step_state_SHA':fingerprint(model),'not_performance_score':True}
            temporary_progress=out/'patch-head-training-progress.json.tmp'
            with temporary_progress.open('xb') as handle:
                os.chmod(temporary_progress,0o600);handle.write(canonical(progress));handle.flush();os.fsync(handle.fileno())
            os.replace(temporary_progress,out/'patch-head-training-progress.json')
            if step in (50,100,200):losses[str(step)]=float(loss.detach())
            if step in (50,100):
                temporary=out/f'patch-head{step}.pt.part';final=out/f'patch-head{step}.pt'
                require(not temporary.exists() and not final.exists(),'preserve_intermediate_checkpoint')
                with temporary.open('xb') as handle:
                    os.chmod(temporary,0o600);torch.save({'schema_version':1,'step':step,'model_state':model.state_dict(),
                        'optimizer_state':optimizer.state_dict(),'CPU_RNG':torch.random.default_generator.get_state(),
                        'sampling_RNG':sampling.get_state(),'TRAIN_mean':mean,'TRAIN_population_std_floor1e6':std,
                        'cohort_sha256':cohort_sha256,'targets_sha256':targets_sha256,'normal_alias_sha256':normal_alias_sha256,
                        'patch_draws':dict(draws),'photo_draws':dict(photo_draws),'original_GT_draws':dict(GT_draws)},handle)
                    handle.flush();os.fsync(handle.fileno())
                os.replace(temporary,final);checkpoints.append({'path':str(final),'sha256':sha(final.read_bytes()),'bytes':final.stat().st_size,'step':step})
        steps={name:int(optimizer.state[p]['step'].item()) for name,p in model.named_parameters()}
        require(steps=={'weight':200,'bias':200},'actual_optimizer_steps')
        after=fingerprint(model);require(before!=after,'actual_head_parameter_change')
        state={'schema_version':1,'step':200,'model_state':model.state_dict(),'optimizer_state':optimizer.state_dict(),
            'TRAIN_mean':mean,'TRAIN_population_std_floor1e6':std,'CPU_RNG':torch.random.default_generator.get_state(),
            'sampling_RNG':sampling.get_state(),'seed':SEED,'cohort_sha256':cohort_sha256,
            'targets_sha256':targets_sha256,'normal_alias_sha256':normal_alias_sha256,'patch_draws':draws,
            'photo_draws':photo_draws,'original_GT_draws':GT_draws,
            'original_TRAIN_positive_photos':43,'original_bbox_GT':56,'weak_bbox_supervision_not_semantic_GT':True}
        temporary=out/'patch-head200.pt.part';require(not temporary.exists() and not (out/'patch-head200.pt').exists(),'fresh_checkpoint')
        with temporary.open('xb') as handle:os.chmod(temporary,0o600);torch.save(state,handle);handle.flush();os.fsync(handle.fileno())
        os.replace(temporary,out/'patch-head200.pt')
        optimizer.zero_grad(set_to_none=True);model.eval().requires_grad_(False)
    result={'schema_version':1,'state':'complete_trained_final200','architecture':'torch.nn.Linear4096to1_bias_true_CPU',
        'optimizer_updates_completed':200,'optimizer_actual_parameter_steps':steps,'state_SHA_before':before,'state_SHA_after':after,
        'state_changed':True,'TRAIN_patch_rows':TRAIN_ROWS,'positive_rows':POSITIVE_ROWS,'negative_rows':NEGATIVE_ROWS,
        'patch_draws':draws,'batch_positive':256,'batch_negative':256,'losses':losses,
        'optimizer_and_exposure_ledger_200':ledger,'source_photo_draws':photo_draws,'original_GT_draws':GT_draws,
        'intermediate_checkpoints_not_selected_by_DEV':checkpoints,
        'feature_source_rows':source_rows,'cohort_sha256':cohort_sha256,'targets_sha256':targets_sha256,
        'normal_alias_sha256':normal_alias_sha256,'TRAIN_statistics_only':True,'CAL_DEV_used_by_optimizer':False,
        'CAL_fit_or_DEV_score_produced_in_trainer':False,'confidence':None,'weak_bbox_supervision_not_semantic_GT':True,
        'checkpoint':{'path':str(out/'patch-head200.pt'),'sha256':sha((out/'patch-head200.pt').read_bytes()),'bytes':(out/'patch-head200.pt').stat().st_size},
        'elapsed_CPU_seconds':time.monotonic()-started}
    result['training_receipt']=atomic(out/'patch-head-training-result.json',canonical(result))
    return model,mean,std,result

def score(torch,features,model,mean,std):
    require(tuple(features.shape)==(4096,4096),'native4096_patch_features')
    with torch.inference_mode():
        data=features.detach().to(device='cpu',dtype=torch.float32)
        require(bool(torch.isfinite(data).all()),'finite_query_patch_features')
        values=model((data-mean)/std).flatten()
        require(tuple(values.shape)==(4096,) and bool(torch.isfinite(values).all()),'finite_head_logits')
    return values
