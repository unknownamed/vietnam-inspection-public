"""Real TRAIN-only Torch CPU postprocessor training on fixed512 feature grids.

This learns a new postprocessor, not a new WR50/bank and not a fresh forward.
Only original TRAIN labels enter fit; DEV labels and grids are absent. Raw cache origin
and normal global-coreset selection exposure are retained in every artifact.
"""
import hashlib
import json
import math
from pathlib import Path
import struct

_PREDICT_CACHE=None


def _canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def _sha(raw):return hashlib.sha256(raw).hexdigest()


def _inputs(config,role):
    names=('asset_0','asset_1') if role=='TRAIN' else ('asset_2','asset_3')
    assets=config['_readonly_assets']
    if set(assets)!=set(names):raise ValueError('phase_assets_must_be_exact_and_disjoint')
    index=json.loads(Path(assets[names[0]]).read_bytes())
    if (index.get('kind')!='frozen_patchcore512_grid_cache_v1' or index.get('role')!=role
            or index.get('dataset_manifest_sha256')!=config['dataset_manifest_sha256']
            or index.get('lineage_sha256')!=config['cache_lineage_sha256']
            or index.get('policy')!=config['cache_policy'] or index.get('data_sha256')!=config['cache_data_sha256'][role]
            or len(index.get('samples',{}))!=(542 if role=='TRAIN' else 175)):
        raise ValueError('cache_scope_changed')
    return index,Path(assets[names[1]])


def _grid(torch,index,data,identity,image_sha):
    row=index['samples'][identity]
    if row['image_sha256']!=image_sha:raise ValueError('cache_original_image_changed')
    if row['rows']!=(row['height']+7)//8 or row['columns']!=(row['width']+7)//8:
        raise ValueError('cache_original_geometry_changed')
    with data.open('rb') as stream:stream.seek(row['offset']);raw=stream.read(row['bytes'])
    if _sha(raw)!=row['sha256'] or len(raw)!=row['rows']*row['columns']*4:raise ValueError('cache_grid_changed')
    values=struct.unpack('<%df'%(len(raw)//4),raw)
    if any(not math.isfinite(v) or v<0 for v in values):raise ValueError('cache_nonfinite_score')
    return torch.log1p(torch.tensor(values,dtype=torch.float32).reshape(1,1,row['rows'],row['columns'])),row


def _mask_rectangles(rows,columns,width,height,boxes):
    rectangles=[]
    for item in boxes:
        if item['source_class']!=0:raise ValueError('source_class_semantics_changed')
        b=item['box'];x,y,w,h=(b[k] for k in ('x','y','width','height'))
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in (x,y,w,h)) or not (0<=x<x+w<=1 and 0<=y<y+h<=1):
            raise ValueError('TRAIN_box_invalid')
        rectangles.append((max(0,int(math.floor(x*width/8))),max(0,int(math.floor(y*height/8))),
            min(columns,int(math.ceil((x+w)*width/8))),min(rows,int(math.ceil((y+h)*height/8)))))
    return rectangles


def _heads(torch):
    dense=torch.nn.Conv2d(1,1,3,padding=1)
    image=torch.nn.Linear(4,1)
    with torch.no_grad():
        dense.weight.zero_();dense.weight[0,0,1,1]=1.;dense.bias.fill_(-3.)
        image.weight.zero_();image.bias.zero_()
    return dense,image


def _image_features(torch,grid):
    values=grid.flatten();k=max(1,values.numel()//100)
    return torch.stack((values.mean(),values.std(unbiased=False),values.max(),torch.topk(values,k).values.mean())).reshape(1,4)


def _regions(grid,rows,columns,width,height,*,min_cells=2):
    """4-connected dense logits >=0; order is learned-logit then size/position."""
    if len(grid)!=rows*columns or any(type(v) not in (int,float) or not math.isfinite(v) for v in grid):
        raise ValueError('postprocess_dense_output_invalid')
    seen=set();regions=[]
    for y in range(rows):
        for x in range(columns):
            if (y,x) in seen or grid[y*columns+x]<0:continue
            todo=[(y,x)];seen.add((y,x));cells=[]
            while todo:
                py,px=todo.pop();cells.append((py,px))
                for ny,nx in ((py-1,px),(py+1,px),(py,px-1),(py,px+1)):
                    if 0<=ny<rows and 0<=nx<columns and (ny,nx) not in seen and grid[ny*columns+nx]>=0:
                        seen.add((ny,nx));todo.append((ny,nx))
            if len(cells)<min_cells:continue
            x1=min(px for _,px in cells)*8;y1=min(py for py,_ in cells)*8
            x2=min(width,(max(px for _,px in cells)+1)*8);y2=min(height,(max(py for py,_ in cells)+1)*8)
            regions.append((max(grid[py*columns+px] for py,px in cells),len(cells),
                {'x':x1/width,'y':y1/height,'width':(x2-x1)/width,'height':(y2-y1)/height}))
    return [v[2] for v in sorted(regions,key=lambda v:(-v[0],-v[1],v[2]['y'],v[2]['x']))[:100]]


def fit(samples,output_dir,config):
    import torch
    torch.set_num_threads(4);torch.manual_seed(42)
    index,data=_inputs(config,'TRAIN')
    if (len(samples)!=542 or {s['sample_id'] for s in samples}!=set(index['samples'])
            or any(type(s.get('is_defect')) is not bool or s['is_defect']!=bool(s.get('boxes')) for s in samples)
            or sum(s['is_defect'] for s in samples)!=43):raise ValueError('exact_TRAIN542_required')
    ordered=sorted(samples,key=lambda s:s['sample_id']);total=squared=count=0.
    with torch.no_grad():
        for sample in ordered:
            if sample['is_defect']:continue
            grid,_=_grid(torch,index,data,sample['sample_id'],sample['image_sha256'])
            total+=grid.double().sum().item();squared+=grid.double().square().sum().item();count+=grid.numel()
    mean=total/count;std=max(1e-6,math.sqrt(max(0.,squared/count-mean*mean)))
    dense,image=_heads(torch);optimizer=torch.optim.Adam([*dense.parameters(),*image.parameters()],lr=.003)
    epochs=config.get('epochs',1)
    if type(epochs) is not int or not 1<=epochs<=8:raise ValueError('bounded_training_epochs_required')
    updates=0;loss_total=0.
    for epoch in range(epochs):
        order=torch.randperm(len(ordered),generator=torch.Generator().manual_seed(42+epoch)).tolist()
        for position in order:
            sample=ordered[position];grid,row=_grid(torch,index,data,sample['sample_id'],sample['image_sha256']);grid=(grid-mean)/std
            target=torch.zeros_like(grid)
            for x1,y1,x2,y2 in _mask_rectangles(row['rows'],row['columns'],row['width'],row['height'],sample['boxes']):target[:,:,y1:y2,x1:x2]=1.
            optimizer.zero_grad(set_to_none=True)
            dense_logits=dense(grid);image_logits=image(_image_features(torch,grid))
            dense_loss=torch.nn.functional.binary_cross_entropy_with_logits(dense_logits,target,pos_weight=torch.tensor(30.))
            image_loss=torch.nn.functional.binary_cross_entropy_with_logits(image_logits,torch.tensor([[float(sample['is_defect'])]]),pos_weight=torch.tensor(499/43))
            loss=dense_loss+image_loss
            if not bool(torch.isfinite(loss)):raise ValueError('nonfinite_TRAIN_loss')
            loss.backward()
            if any(p.grad is not None and not bool(torch.isfinite(p.grad).all()) for p in (*dense.parameters(),*image.parameters())):
                raise ValueError('nonfinite_TRAIN_gradient')
            torch.nn.utils.clip_grad_norm_([*dense.parameters(),*image.parameters()],10.,error_if_nonfinite=True)
            optimizer.step();updates+=1;loss_total+=float(loss.detach())
    if (not math.isfinite(mean) or not math.isfinite(std) or std<=0
            or any(not bool(torch.isfinite(p).all()) for p in (*dense.parameters(),*image.parameters()))):
        raise ValueError('nonfinite_final_TRAIN_parameters_or_normalization')
    path=output_dir/'postprocess.pt'
    state={'schema_version':1,'purpose':'TRAIN_only_frozen_grid_postprocessor_v1','dense':dense.state_dict(),'image':image.state_dict(),
        'mean':mean,'std':std,'cache_lineage_sha256':config['cache_lineage_sha256'],'cache_policy':config['cache_policy'],
        'train_index_sha256':config['cache_index_sha256']['TRAIN'],'updates':updates,'TRAIN_samples':542,'TRAIN_positive':43,
        'DEV_used_in_fit':False,'confidence':None,'factory_qualified':False}
    torch.save(state,path)
    metadata={k:v for k,v in state.items() if k not in ('dense','image')};metadata.update(epochs=epochs,mean_TRAIN_loss=loss_total/updates,
        actual_backbone_forward_performed=False,calibration_or_final_qualification=False)
    (output_dir/'postprocess.json').write_bytes(_canonical(metadata))
    return {'checkpoint':path.name,'provenance':'postprocess.json'}


def predict(image_path,artifact,config):
    import torch
    global _PREDICT_CACHE
    index,data=_inputs(config,'DEV');image_raw=image_path.read_bytes()
    grid,row=_grid(torch,index,data,image_path.stem,_sha(image_raw))
    checkpoint=Path(artifact['checkpoint'])
    if _PREDICT_CACHE is None or _PREDICT_CACHE[0]!=str(checkpoint):
        state=torch.load(checkpoint,map_location='cpu',weights_only=True)
        if (state.get('purpose')!='TRAIN_only_frozen_grid_postprocessor_v1' or state.get('cache_lineage_sha256')!=config['cache_lineage_sha256']
                or state.get('cache_policy')!=config['cache_policy'] or state.get('train_index_sha256')!=config['cache_index_sha256']['TRAIN']
                or state.get('DEV_used_in_fit') is not False):raise ValueError('postprocess_training_binding_changed')
        dense,image=_heads(torch);dense.load_state_dict(state['dense'],strict=True);image.load_state_dict(state['image'],strict=True)
        _PREDICT_CACHE=(str(checkpoint),state,dense.eval(),image.eval())
    _,state,dense,image=_PREDICT_CACHE
    with torch.inference_mode():
        grid=(grid-state['mean'])/state['std'];dense_logits=dense(grid).flatten().tolist()
        logit=float(image(_image_features(torch,grid)).item())
    if not math.isfinite(logit):raise ValueError('postprocess_image_logit_invalid')
    defective=logit>=0
    boxes=_regions(dense_logits,row['rows'],row['columns'],row['width'],row['height']) if defective else []
    return {'image_defective':defective,'boxes':boxes}
