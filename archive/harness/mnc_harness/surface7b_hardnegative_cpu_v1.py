"""New single-factor CPU head experiment; frozen prior helper remains unchanged."""
from pathlib import Path
from types import ModuleType
import hashlib,math,os,stat,struct,sys

OLD_HELPER_SHA='86f6efabf7365e522bcc0e9a68be61b71cd8ff8f855ba544819d9b3817166ed4'
def require(v,c):
 if v is not True:raise ValueError('surface7B_hardnegative_'+c)
def sha(b):return hashlib.sha256(b).hexdigest()
def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def read_owned(pin,*,allowed,boundary,limit,discard_cache=False):
    """Necessary payload read with exact allowlist, retained O_RDONLY FD and SHA."""
    p=Path(pin['path']);require(str(p) in allowed and allowed[str(p)]['sha256']==pin['sha256']
        and allowed[str(p)]['bytes']==pin['bytes'],'exact_feature_allowlist')
    before=p.lstat();require(stat.S_ISREG(before.st_mode) and not p.is_symlink() and before.st_uid==1015
        and before.st_nlink==1 and stat.S_IMODE(before.st_mode)==0o600 and 0<before.st_size==pin['bytes']<=limit,'private_regular_feature')
    if 'stat_key' in pin:require(key(before)==pin['stat_key'],'recorded_feature_identity')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK);blocks=[];h=hashlib.sha256();total=0
    try:
        require(key(before)==key(os.fstat(fd)),'open_feature_identity')
        while True:
            b=os.read(fd,1024**2)
            if not b:break
            blocks.append(b);h.update(b);total+=len(b)
            require(total<=limit,'bounded_feature_stream')
            if total%(16*1024**2)==0:boundary()
        require(key(before)==key(os.fstat(fd))==key(p.lstat()) and total==pin['bytes'] and h.hexdigest()==pin['sha256'],'necessary_feature_SHA_and_identity')
        if discard_cache and hasattr(os,'posix_fadvise'):os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED)
    finally:os.close(fd)
    return b''.join(blocks)

def load_original_helper(path,*,fixed_mean,fixed_std,reader):
    raw=Path(path).read_bytes();require(sha(raw)==OLD_HELPER_SHA,'unchanged_original_CPU_helper')
    source=raw.decode('utf-8').replace('\r\n','\n');old='    mean=data.mean(dim=0);std=data.std(dim=0,unbiased=False).clamp_min(1e-6)\n'
    require(source.count(old)==1,'exact_original_standardizer_site')
    source=source.replace(old,'    mean=_fixed_mean.detach().clone();std=_fixed_std.detach().clone()\n',1)
    ns=ModuleType('_surface7B_hardnegative_fixed_statistics_private');ns.__file__=str(path)
    exec(compile(source,str(path),'exec'),ns.__dict__)
    ns._fixed_mean=fixed_mean;ns._fixed_std=fixed_std;ns.read_feature=lambda pin,root:reader(pin)
    return ns

def statistics_sha(mean,std):
    return sha(struct.pack('<8192f',*mean.tolist(),*std.tolist()))

def rank512(scores,global_start):
    require(len(scores)==4096 and all(type(x) is float and math.isfinite(x) for x in scores),'finite4096_TRAIN_selection_logits')
    ranked=sorted(range(4096),key=lambda i:(-scores[i],global_start+i))[:512]
    return ranked,sorted(ranked)

def load_old_head(torch,checkpoint_bytes,expected_state,original_helper):
    import io
    cp=torch.load(io.BytesIO(checkpoint_bytes),map_location='cpu',weights_only=True)
    require(cp['step']==200 and cp['seed']==20261017 and cp['patch_draws']=={'positive':51200,'negative':51200},'fixed_old_head200_metadata')
    with torch.random.fork_rng(devices=[]):model=torch.nn.Linear(4096,1,bias=True,device='cpu',dtype=torch.float32)
    model.load_state_dict(cp['model_state'],strict=True);model.eval().requires_grad_(False)
    mean=cp['TRAIN_mean'];std=cp['TRAIN_population_std_floor1e6']
    require(original_helper.fingerprint(model)==expected_state and tuple(mean.shape)==tuple(std.shape)==(4096,)
        and mean.device.type==std.device.type=='cpu' and mean.dtype==std.dtype==torch.float32
        and bool(torch.isfinite(mean).all()) and bool(torch.isfinite(std).all()) and bool((std>=1e-6).all()),'fixed_old_selection_head_and_TRAIN_statistics')
    return model,mean,std
