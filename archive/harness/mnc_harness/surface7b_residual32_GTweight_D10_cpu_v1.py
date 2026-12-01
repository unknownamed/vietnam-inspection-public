"""Finite original selected-pool plus closed D10-only TRAIN metadata qualification."""
import hashlib,math,struct

def require(v,c):
    if v is not True:raise ValueError('GTweight_D10_'+c)

def qualify_inputs(inputs,original,received,cohort,closed):
    require(len(original['rows'])==56 and len(inputs['rows'])==57 and inputs['rows'][:56]==original['rows'],'unchanged_original56_chunks')
    for key in ('head','head_state_SHA','fixed_statistics_SHA'):
        require(inputs[key]==original[key],'original_'+key)
    require(inputs['original_rows_prefix_unchanged'] is True and inputs['old_L_native_grid_replacement_rows_reused']==0 and inputs['old_D_combined_pool_reused'] is False,'no_L_or_old_combined_pool')
    require(all(closed[k] is True for k in ('remote_parent_complete','two_cleanup_audits_verified','source_post_verified','SSH_connection_closed','original2795_positive_cache_reused_separately')),'closed_D_extraction')
    require(closed['positive_pool']==received and all(closed['positive_pool_manifest'][k]==inputs['D_only_received_positive_pool'][k] for k in ('sha256','bytes')) and closed['cohort_sha256']==inputs['D_only_execution_cohort']['sha256']==received['cohort_sha256'],'closed_D_bindings')
    require(received['rows']==3046 and received['columns']==4096 and received['dtype']=='float32' and received['byte_order']=='little' and received['new_forward_rows']==3046 and received['old_feature_reused_rows']==0 and received['new_CAL_DEV_backbone_forwards']==0 and received['new_optimizer_updates']==0,'D_only_format')
    row=inputs['rows'][-1];require(row['feature']==received['feature'] and row['feature']['bytes']==49905664 and row['original_role']=='TRAIN' and row['labels']==[True]*3046,'D_only_positive_rows')
    tiles=received['tiles'];require(len(tiles)==len(cohort['selected_TRAIN_tiles'])==len(inputs['D_positive_row_provenance'])==20,'twenty_closed_crops')
    source_ids=[];GT_ids=[];offset=0
    for ordinal,(tile,crop,prov) in enumerate(zip(tiles,cohort['selected_TRAIN_tiles'],inputs['D_positive_row_provenance'])):
        n=tile['row_count'];require(tile['tile_ordinal']==crop['tile_ordinal']==prov['tile_ordinal']==ordinal and tile['row_start']==prov['pool_row_start']==offset and prov['pool_row_count']==n,'tile_row_order')
        require(tile['origin']=='new_forward' and crop['role']==prov['original_role']=='TRAIN' and tile['crop_xyxy']==crop['crop_xyxy']==[0,0,1024,1024] and crop['width']==crop['height']==1024,'TRAIN_native1024_new_forward')
        require(tile['positive_patch_indices']==crop['export_patch_indices']==prov['positive_patch_indices'] and tile['positive_patch_GT_indices']==crop['positive_patch_GT_indices']==prov['original_GT_indices'] and len(tile['positive_patch_indices'])==n,'exact_native_patch_GT_order')
        require(tile['source_sample_id']==crop['source_sample_id']==prov['canonical_source_sample_id'] and tile['original_source_sample_id']==crop['original_source_sample_id']==prov['original_source_sample_id'],'source_photo_identity')
        require(tile['original_GT_boxes']==crop['original_GT_boxes']==prov['original_GT_boxes'] and tile['original_crop_xyxy']==crop['original_crop_xyxy']==prov['original_crop_xyxy'] and tile['feature']['sha256']==prov['new_feature_SHA'],'original_weak_bbox_geometry')
        require(all(type(i)is int and 0<=i<4096 for i in tile['positive_patch_indices']) and len(set(tile['positive_patch_indices']))==n and all(type(g)is int and 0<=g<len(tile['original_GT_boxes']) for g in tile['positive_patch_GT_indices']),'bounded_GT_patch_indices')
        source_ids.extend([tile['source_sample_id']]*n);GT_ids.extend(tile['positive_patch_GT_indices']);offset+=n
    require(offset==3046 and row['source_sample_ids']==source_ids and row['original_GT_indices']==GT_ids,'appended_exact_D_pool_order')
    original_photos={s for r in original['rows'] for s,l in zip(r['source_sample_ids'],r['labels']) if l}
    require(len(set(source_ids))==10 and not (set(source_ids)&original_photos) and len(set(zip(source_ids,GT_ids)))==20,'D10_20GT_disjoint_original43')
    return {'original_chunks':56,'original_rows':33259,'original_positive_rows':2795,'D_only_chunks':1,'D_only_crops':20,'D_positive_rows':3046,'D_photos':10,'D_GT':20,'L_replacement_rows':0,'old_combined_pool_used':False,'weak_bbox_labels_unchanged':True,'feature_payload_bytes_read':0}

def build_weights(inputs):
    labels=[];groups={};offset=0
    require(len(inputs['rows'])==57,'exact57feature_chunks')
    for ordinal,row in enumerate(inputs['rows']):
        n=len(row['labels']);require(row['feature']['bytes']==n*4096*4 and n==len(row['source_sample_ids'])==len(row['original_GT_indices']),'aligned_metadata')
        require(row['original_role']==('REF' if ordinal==0 else 'TRAIN'),'original_roles')
        for j,(label,sample,gt) in enumerate(zip(row['labels'],row['source_sample_ids'],row['original_GT_indices'])):
            require(type(label)is bool and (type(gt)is int and 0<=gt<=3 if label else gt is None),'weak_label_GT_pair')
            labels.append(label)
            if label:groups.setdefault((sample,gt),[]).append(offset+j)
        offset+=n
    require(offset==36305 and sum(labels)==5841 and len(groups)==76 and len({s for s,g in groups})==53,'rows_GT_photos')
    require(sum(labels[:33259])==2795 and labels[33259:]==[True]*3046 and min(map(len,groups.values()))==2 and max(map(len,groups.values()))==357,'original_prefix_D_addon_support')
    weights=[1.0]*36305;metadata=[]
    for (sample,gt),indices in sorted(groups.items()):
        theoretical=(5841.0/76.0)/len(indices);actual=struct.unpack('<f',struct.pack('<f',theoretical))[0]
        require(math.isfinite(actual) and actual>0,'finite_positive_weight')
        for index in indices:weights[index]=actual
        metadata.append({'source_sample_id':sample,'original_GT_index':gt,'positive_rows':len(indices),'positive_global_rows':indices,'source_pool':'original' if indices[0]<33259 else 'D10_only',
            'positive_row_weight_FP32':actual,'formula':'(5841/76)/n_GT','theoretical_GT_weight_sum':5841.0/76.0,'actual_FP32_GT_weight_sum':math.fsum(weights[i] for i in indices)})
    raw=struct.pack('<36305f',*weights);positive_sum=math.fsum(w for w,l in zip(weights,labels) if l);negative_sum=math.fsum(w for w,l in zip(weights,labels) if not l)
    require(abs(positive_sum-5841)<0.001 and negative_sum==30464 and all(w==1 for w,l in zip(weights,labels) if not l),'class_weight_totals_FP32_roundoff_only')
    return weights,{'purpose':'fixed_original_plus_D10_TRAIN_positive_GT_equal_row_weights_v1','positive_GT':metadata,'rows':36305,'positive_rows':5841,'negative_rows':30464,
        'row_weights_FP32_little_endian_SHA256':hashlib.sha256(raw).hexdigest(),'row_weights_bytes':len(raw),'theoretical_positive_weight_sum':5841,
        'actual_FP32_positive_weight_sum':positive_sum,'negative_weight_sum':negative_sum,'negative_row_weight':1,
        'objective':'.5*((positive_BCE*wpos).sum()/5841 + negative_BCE.mean())','positive_class_denominator':5841,'negative_class_denominator':30464,
        'class_balance':[0.5,0.5],'no_sampling_or_RNG':True,'photo_local_GT_pair_identity':True,'original_GT_groups':56,'D_added_GT_groups':20}
