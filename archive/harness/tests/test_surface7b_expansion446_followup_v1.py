from copy import deepcopy
import pytest
from mnc_harness.surface7b_expansion446_followup_v1 import PARAMETERS,qualify


def records():
    a=dict(unit_inactive=True,source_pins_unchanged=True,proc_scan_complete=True,cgroup_members=[],
           owned_cwd_processes=[],receipt=dict(worker_cleanup_verified=True,remaining_owned_gpu_processes=0))
    p=dict(state='complete_trained_final446_unscored',job_id='same',exit_code=0,cleanup_verified=True,
           source_post_verified=True,ssh_connection_closed=True,audits=[a,deepcopy(a)],
           closed_checkpoints=[dict(path='/own/backbone-state-446.pt',sha256='a'*64,bytes=200000,actual_optimizer_updates=446)])
    w=dict(job_id='same',state=p['state'],teacher_forwards=382,reused_teacher_count=64,
        actual_backbone_optimizer_updates=446,actual_backbone_forwards_completed=446,total_model_forwards_completed=828,
        distinct_adaptation_photos=446,parameter_count=16384,parameter_names=sorted(PARAMETERS),labels_loaded=False,
        head_optimizer_updates=0,source_pre_post_verified=True,no_more_GPU_launches=True,
        all_other_backbone_parameter_versions_unchanged=True)
    return p,w


def test_only_exact_closed446_delta_enters_matched_preparation():
    p,w=records();assert qualify(p,w)['path'].endswith('446.pt')


@pytest.mark.parametrize('key,value',[('actual_backbone_optimizer_updates',64),('teacher_forwards',446),
    ('labels_loaded',True),('distinct_adaptation_photos',64),('all_other_backbone_parameter_versions_unchanged',False)])
def test_partial_old_or_unqualified_body_does_not_enter_followup(key,value):
    p,w=records();w[key]=value
    with pytest.raises(ValueError):qualify(p,w)


def test_missing_owned_cleanup_or_checkpoint_does_not_trigger_next():
    p,w=records();p['audits'][1]['receipt']['remaining_owned_gpu_processes']=1
    with pytest.raises(ValueError):qualify(p,w)
    p,w=records();p['closed_checkpoints']=[]
    with pytest.raises(ValueError):qualify(p,w)
