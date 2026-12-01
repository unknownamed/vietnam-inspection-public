"""Pure original-TRAIN metadata -> fixed positive GT-equal FP32 row weights."""
import hashlib,math,struct


def require(value,code):
    if value is not True:raise ValueError('GTweight_'+code)


def build_weights(inputs):
    labels=[];groups={};offset=0
    require(len(inputs['rows'])==56,'original56featuregroups')
    for ordinal,row in enumerate(inputs['rows']):
        n=len(row['labels']);require(row['feature']['bytes']==n*4096*4 and n==len(row['source_sample_ids'])==len(row['original_GT_indices']),'aligned_metadata')
        require(row['original_role']==('REF' if ordinal==0 else 'TRAIN'),'original_roles')
        for j,(label,sample,gt) in enumerate(zip(row['labels'],row['source_sample_ids'],row['original_GT_indices'])):
            require(type(label) is bool and (type(gt) is int and 0<=gt<=3 if label else gt is None),'weak_label_GT_pair')
            labels.append(label)
            if label:groups.setdefault((sample,gt),[]).append(offset+j)
        offset+=n
    require(offset==33259 and sum(labels)==2795 and len(groups)==56 and len({s for s,g in groups})==43,'original_rows_GT_photos')
    require(min(map(len,groups.values()))==2 and max(map(len,groups.values()))==168,'actual_positive_support_range')
    weights=[1.0]*33259;metadata=[]
    for (sample,gt),indices in sorted(groups.items()):
        theoretical=(2795.0/56.0)/len(indices)
        actual=struct.unpack('<f',struct.pack('<f',theoretical))[0]
        require(math.isfinite(actual) and actual>0,'finite_positive_weight')
        for index in indices:weights[index]=actual
        metadata.append({'source_sample_id':sample,'original_GT_index':gt,'positive_rows':len(indices),'positive_global_rows':indices,
            'positive_row_weight_FP32':actual,'formula':'(2795/56)/n_GT','theoretical_GT_weight_sum':2795.0/56.0,'actual_FP32_GT_weight_sum':math.fsum(weights[i] for i in indices)})
    raw=struct.pack('<33259f',*weights);positive_sum=math.fsum(w for w,label in zip(weights,labels) if label)
    negative_sum=math.fsum(w for w,label in zip(weights,labels) if not label)
    require(abs(positive_sum-2795)<0.001 and negative_sum==30464 and all(w==1 for w,l in zip(weights,labels) if not l),'preserved_class_weight_totals_FP32_roundoff_only')
    return weights,{'purpose':'fixed_original_TRAIN_positive_GT_equal_row_weights_v1','positive_GT':metadata,'rows':33259,'positive_rows':2795,'negative_rows':30464,
        'row_weights_FP32_little_endian_SHA256':hashlib.sha256(raw).hexdigest(),'row_weights_bytes':len(raw),'theoretical_positive_weight_sum':2795,
        'actual_FP32_positive_weight_sum':positive_sum,'negative_weight_sum':negative_sum,'negative_row_weight':1,
        'objective':'.5*((positive_BCE*wpos).sum()/2795 + negative_BCE.mean())','positive_class_denominator':2795,'negative_class_denominator':30464,
        'class_balance':[0.5,0.5],'no_sampling_or_RNG':True,'photo_local_GT_pair_identity':True}
