"""Windows publication/resume/progress hooks around unchanged frozen A5 math.

No model imports or process operations at import. Publication records identify
this actual adapter, and explicitly registered CPU-migration publishers. This
does not turn the frozen Linux resolver into an implicit Windows authority.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import signal
from types import SimpleNamespace
from uuid import uuid4

PROTOCOL='immutable_generation_commit_pointer_v1'
GENERATION=re.compile(r'checkpoint-u([0-9]{8})-[0-9a-f]{32}\Z')
PRECISION={'precision_policy':'full_fp32_model_loss_backward_v1','runtime_precision_override':True,
    'settings_amp_declaration':'fp16','settings_amp_controls_runtime':False,'scaler_enabled':False,
    'autocast_enabled':False,'tf32_allowed':False,'effective_grad_scaler_scale':1.0}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if ok is not True:raise ValueError('dfine_windows_train_'+code)


def counts(value):
    cursor=value.get('cursor') or {};u=value.get('updates');e=value.get('committed_exposures')
    require(set(cursor)=={'epoch','index'} and all(type(v) is int for v in (*cursor.values(),u,e))
        and 0<=cursor['epoch']<=40 and 0<=cursor['index']<998 and cursor['index']%16==0
        and (cursor['epoch']!=40 or cursor['index']==0) and u==cursor['epoch']*63+cursor['index']//16
        and e==cursor['epoch']*998+cursor['index'],'committed_cursor_required')


class Publication:
    """One serialized writer; exact published closure, own-store pruning only."""
    def __init__(self,files,*,output,readable_folders,binding,publisher_sha256,registered_publishers,monitor):
        self.files,self.output,self.binding,self.monitor=files,Path(output),binding,monitor
        self.folders={Path(v).absolute() for v in readable_folders}|{self.output.absolute()}
        self.publisher=publisher_sha256;self.publishers=set(registered_publishers)
        require(self.publisher in self.publishers and all(type(v) is str and re.fullmatch('[0-9a-f]{64}',v) for v in self.publishers),
            'explicit_publication_sources_required')
    def raw(self,path,expected=None):return self.files.raw(path,expected,16384)
    def json(self,path,expected=None):return self.files.c.parse(self.raw(path,expected))
    def pin(self,pin,generation,suffix,limit=16384):
        require(type(pin) is dict and set(pin)=={'path','sha256','bytes'} and pin['path']=='checkpoints/'+generation+suffix
            and type(pin['sha256']) is str and re.fullmatch('[0-9a-f]{64}',pin['sha256']) is not None
            and type(pin['bytes']) is int and 0<pin['bytes']<=limit,'relative_generation_pin_changed')
    def record(self,path):return self.files.c.record(path,self.raw(path))
    def resolve(self,pointer_path,*,expected_binding=None,expected_settings_sha256=None,expected_pointer_sha256=None,verify_payload=True):
        pointer_path=Path(pointer_path).absolute();folder=pointer_path.parent
        require(folder in self.folders,'unregistered_checkpoint_folder')
        self.files.checked(folder,directory=True);self.files.checked(folder/'checkpoints',directory=True)
        name=pointer_path.name
        require(name in ('latest.checkpoint.json','epoch-10.checkpoint.json','epoch-20.checkpoint.json','epoch-40.checkpoint.json'),
            'published_pointer_required')
        selection='latest' if name=='latest.checkpoint.json' else name[:8]
        pointer_raw=self.raw(pointer_path,expected_pointer_sha256);p=self.files.c.parse(pointer_raw);g=p.get('generation_id')
        require(type(g) is str and GENERATION.fullmatch(g) is not None and type(p.get('schema_version')) is int and p=={'schema_version':1,
            'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':PROTOCOL,'selection':selection,
            'generation_id':g,'commit':p.get('commit')},'pointer_changed')
        self.pin(p['commit'],g,'.commit.json');commit_raw=self.raw(folder/p['commit']['path'],p['commit']['sha256']);c=self.files.c.parse(commit_raw)
        shared={'schema_version','checkpoint_protocol','generation_id','settings_sha256','cursor','updates','committed_exposures',
            'gradients_pending','publication_source_sha256','migration_attestation_sha256',*PRECISION}
        require(set(c)==shared|{'purpose','payload','receipt','previous_commit','binding_sha256'} and len(commit_raw)==p['commit']['bytes']
            and c.get('purpose')=='dfine_training_checkpoint_commit_v1','commit_changed')
        self.pin(c['payload'],g,'.pth',2*1024**3);self.pin(c['receipt'],g,'.receipt.json')
        side_raw=self.raw(folder/c['receipt']['path'],c['receipt']['sha256']);s=self.files.c.parse(side_raw)
        require(set(s)==shared|{'path','sha256','bytes','binding','purpose'} and len(side_raw)==c['receipt']['bytes']
            and s.get('purpose')=='training' and s.get('path')==g+'.pth' and s.get('sha256')==c['payload']['sha256']
            and s.get('bytes')==c['payload']['bytes'] and s.get('binding')==self.binding
            and sha(canonical(s['binding']))==c['binding_sha256'],'sidecar_or_binding_changed')
        for row in (c,s):
            counts(row)
            require(type(row['schema_version']) is int and row['schema_version']==1 and row['checkpoint_protocol']==PROTOCOL
                and row['generation_id']==g and row['publication_source_sha256'] in self.publishers
                and row['gradients_pending'] is False and all(type(row.get(k)) is type(v) and row[k]==v for k,v in PRECISION.items())
                and (row['migration_attestation_sha256'] is None or type(row['migration_attestation_sha256']) is str
                    and re.fullmatch('[0-9a-f]{64}',row['migration_attestation_sha256']) is not None),'unregistered_publisher_or_precision')
        require(all(c[k]==s[k] for k in shared) and int(GENERATION.fullmatch(g).group(1))==s['updates']
            and (selection=='latest' or s['cursor']=={'epoch':int(selection[-2:]),'index':0})
            and (expected_binding is None or expected_binding==s['binding'])
            and (expected_settings_sha256 is None or expected_settings_sha256==s['settings_sha256']),'generation_counts_changed')
        previous=c['previous_commit']
        if previous is not None:
            old=Path(previous.get('path','')).name.removesuffix('.commit.json')
            require(GENERATION.fullmatch(old) is not None and old!=g,'previous_commit_changed');self.pin(previous,old,'.commit.json')
            prior_raw=self.raw(folder/previous['path'],previous['sha256']);prior=self.files.c.parse(prior_raw)
            require(len(prior_raw)==previous['bytes'] and set(prior)==set(c) and prior['generation_id']==old
                and prior['binding_sha256']==c['binding_sha256'] and prior['settings_sha256']==c['settings_sha256']
                and prior['publication_source_sha256']==c['publication_source_sha256']
                and type(prior['updates']) is int and prior['updates']<c['updates'],'previous_commit_changed')
            counts(prior)
        path=folder/c['payload']['path'];require(self.files.checked(path).st_size==s['bytes'],'payload_size_changed')
        if verify_payload:require(self.files.hash(path)==s['sha256'],'payload_sha256_changed')
        return {'pointer_path':str(pointer_path),'pointer_sha256':sha(pointer_raw),'pointer':p,'commit':c,
            'path':str(path),'sha256':s['sha256'],'bytes':s['bytes'],'receipt_path':str(folder/c['receipt']['path']),
            'receipt_sha256':c['receipt']['sha256'],'receipt':s,'payload_bytes_reverified':verify_payload}
    def pointer(self,path,value,expected):
        path=Path(path);require(path.parent==self.output,'pointer_outside_own_output');temporary=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
        if expected is None:require(not path.exists() and not path.is_symlink(),'existing_pointer_preserved')
        else:require(sha(self.raw(path,expected))==expected,'previous_pointer_changed')
        self.files.write(temporary,canonical(value));self.files.replace(temporary,path)
        require(self.raw(path)==canonical(value),'pointer_readback_changed')
    def publish(self,folder,serializer,*,binding,settings_sha256,cursor,updates,exposures,migration_attestation_sha256=None):
        folder=Path(folder);require(folder==self.output and binding==self.binding,'publication_outside_own_output')
        require(settings_sha256==binding.get('settings_sha256'),'settings_binding_changed')
        counts({'cursor':cursor,'updates':updates,'committed_exposures':exposures})
        self.files.checked(folder,directory=True);store=folder/'checkpoints'
        if not store.exists():store.mkdir()
        self.files.checked(store,directory=True);pointer=folder/'latest.checkpoint.json';previous=None
        if pointer.exists():
            previous=self.resolve(pointer,verify_payload=False)
            require(updates>previous['receipt']['updates'],'nonadvancing_publication')
        g='checkpoint-u%08d-%s'%(updates,uuid4().hex);path=store/(g+'.pth')
        import os
        with path.open('xb') as stream:
            serializer(stream);stream.flush();os.fsync(stream.fileno())
        pin=self.files.hash(path);size=self.files.checked(path).st_size
        shared={'schema_version':1,'checkpoint_protocol':PROTOCOL,'generation_id':g,'settings_sha256':settings_sha256,
            'cursor':cursor,'updates':updates,'committed_exposures':exposures,'gradients_pending':False,
            'publication_source_sha256':self.publisher,'migration_attestation_sha256':migration_attestation_sha256,**PRECISION}
        side={**shared,'path':g+'.pth','sha256':pin,'bytes':size,'binding':binding,'purpose':'training'};side_raw=canonical(side)
        self.files.write(store/(g+'.receipt.json'),side_raw)
        def pin_raw(suffix,raw):return {'path':'checkpoints/'+g+suffix,'sha256':sha(raw),'bytes':len(raw)}
        commit={**shared,'purpose':'dfine_training_checkpoint_commit_v1','payload':{'path':'checkpoints/'+g+'.pth','sha256':pin,'bytes':size},
            'receipt':pin_raw('.receipt.json',side_raw),'previous_commit':None if previous is None else previous['pointer']['commit'],
            'binding_sha256':sha(canonical(binding))};commit_raw=canonical(commit);self.files.write(store/(g+'.commit.json'),commit_raw)
        value={'schema_version':1,'purpose':'dfine_training_checkpoint_pointer_v1','checkpoint_protocol':PROTOCOL,'selection':'latest',
            'generation_id':g,'commit':pin_raw('.commit.json',commit_raw)}
        self.pointer(pointer,value,None if previous is None else previous['pointer_sha256'])
        return self.resolve(pointer,verify_payload=False)
    def published(self,path,pin,*,binding=None,settings_sha256=None):
        path=Path(path).absolute();require(path.parent.name=='checkpoints','published_payload_required');found=None
        for name in ('latest.checkpoint.json','epoch-10.checkpoint.json','epoch-20.checkpoint.json','epoch-40.checkpoint.json'):
            p=path.parent.parent/name
            if p.exists():
                item=self.resolve(p,expected_binding=binding,expected_settings_sha256=settings_sha256,verify_payload=False)
                if Path(item['path'])==path and (pin is None or item['sha256']==pin):found=item
        require(found is not None,'unpublished_generation_rejected');return found
    def retain(self,folder,epoch,*,binding,settings_sha256):
        require(type(epoch) is int and epoch in (10,20,40) and Path(folder)==self.output,'named_epoch_invalid')
        item=self.resolve(Path(folder)/'latest.checkpoint.json',expected_binding=binding,expected_settings_sha256=settings_sha256,verify_payload=False)
        require(item['receipt']['cursor']=={'epoch':epoch,'index':0},'named_epoch_cursor_changed')
        path=self.output/('epoch-%02d.checkpoint.json'%epoch);self.pointer(path,{**item['pointer'],'selection':'epoch-%02d'%epoch},None)
        return self.resolve(path,verify_payload=False)
    def prune(self,folder,*,binding,settings_sha256):
        require(Path(folder)==self.output,'prune_outside_own_output');current=self.resolve(self.output/'latest.checkpoint.json',verify_payload=False)
        keep={current['pointer']['generation_id']}
        if current['commit']['previous_commit']:keep.add(Path(current['commit']['previous_commit']['path']).name.removesuffix('.commit.json'))
        for epoch in (10,20,40):
            p=self.output/('epoch-%02d.checkpoint.json'%epoch)
            if p.exists():keep.add(self.resolve(p,verify_payload=False)['pointer']['generation_id'])
        store=self.output/'checkpoints';entries=list(store.iterdir());require(len(entries)<=1024,'store_inventory_limit')
        for p in entries:require(re.fullmatch(r'checkpoint-u[0-9]{8}-[0-9a-f]{32}\.(?:pth|receipt\.json|commit\.json)',p.name) is not None,'unknown_store_entry');self.files.checked(p)
        for p in entries:
            if not p.name.endswith('.commit.json'):continue
            g=p.name.removesuffix('.commit.json')
            if g in keep:continue
            row=self.json(p);require(row.get('publication_source_sha256')==self.publisher and row.get('binding_sha256')==sha(canonical(binding))
                and row.get('settings_sha256')==settings_sha256,'prune_foreign_commit')
            self.pin(row['payload'],g,'.pth',2*1024**3);self.pin(row['receipt'],g,'.receipt.json')
            # Keep immutable commit facts; delete only own unreferenced bytes.
            for suffix in ('.pth','.receipt.json'):
                target=store/(g+suffix)
                if target.exists():self.files.checked(target);target.unlink()
        return {'kept_generation_ids':sorted(keep),'directory_fsync_claimed':False}


class TorchLoadProxy:
    def __init__(self,torch,files,capture):self.actual,self.files,self.capture=torch,files,capture
    def __getattr__(self,name):return getattr(self.actual,name)
    def load(self,path,*args,**kwargs):
        require(not args and kwargs=={'map_location':'cpu','weights_only':True},'exact_fd_weights_only_load_required')
        self.actual.serialization.clear_safe_globals()
        require(self.actual.serialization.get_safe_globals()==[],'empty_safe_globals_required')
        with self.files.reader(Path(path)) as stream:value=self.actual.load(stream,**kwargs)
        require(self.actual.serialization.get_safe_globals()==[],'safe_globals_changed_during_restore')
        self.capture.append(value);return value


def restored_rng_equal(torch,worker,state):
    require(worker.random.getstate()==state['python_rng'],'python_rng_restore_mismatch')
    require(bool(torch.equal(torch.get_rng_state(),state['torch_rng'])),'torch_rng_restore_mismatch')
    actual=torch.cuda.get_rng_state_all();expected=state['cuda_rng']
    require(type(actual) is list and len(actual)==len(expected)==1 and all(bool(torch.equal(a,b)) for a,b in zip(actual,expected)),
        'cuda_rng_restore_mismatch')
    return {'python_rng_equal':True,'torch_rng_equal':True,'cuda_rng_equal':True,'rng_reset_after_restore':False,
        'backend_training_bitwise_identity_claimed':False}


class ProgressStream:
    def __init__(self,stream,observer):self.stream,self.observer=stream,observer
    def __enter__(self):return self
    def __exit__(self,*args):return self.stream.__exit__(*args)
    def __getattr__(self,name):return getattr(self.stream,name)
    def write(self,value):
        count=self.stream.write(value);require(count==len(value),'progress_write_incomplete')
        self.stream.flush();self.observer(value);return count


def install(worker,*,torch_runtime,publication,files,output,resume_expected,capability,stop_path,soft_deadline,clock,memory_snapshot=None):
    """Only bootstrap/checkpoint/progress I/O hooks; original train/math intact."""
    original_restore=worker._restore_checkpoint;original_save=worker._save_checkpoint;original_plain=worker.plain
    state={'restore':None,'committed':None,'capability_checkpoint':None,'stop_requested':None,'objects':None,'checkpoint_lifecycle':[]}
    output=Path(output).absolute();base=type(Path())
    def request_stop(reason):
        handler=signal.getsignal(signal.SIGINT)
        require(callable(handler) and getattr(handler,'__name__',None)=='request_stop'
            and getattr(handler,'__module__',None)==worker.__name__,'owned_a5_stop_handler_required')
        handler(signal.SIGINT,None);state['stop_requested']=reason
    def observe(raw):
        event=json.loads(raw)
        if event.get('event')=='optimizer_committed':
            counts(event);state['committed']={k:event[k] for k in ('cursor','updates','committed_exposures')}
            if capability and event['updates']==resume_expected['updates']+1:
                require(event['committed_exposures']==resume_expected['committed_exposures']+16,'capability_exposure_changed')
                require(state['objects'] is not None,'restored_objects_required')
                torch,model,optimizer,scaler,kwargs=state['objects']
                worker._save_checkpoint(torch,output/'latest.pth',model,optimizer,scaler,**kwargs,
                    cursor=event['cursor'],updates=event['updates'],exposures=event['committed_exposures'])
                state['capability_checkpoint']=publication.resolve(output/'latest.checkpoint.json',verify_payload=True)
                request_stop('one_resumed_optimizer_update_and_checkpoint')
        if state['stop_requested'] is None:
            if Path(stop_path).exists():
                body=files.c.parse(files.raw(stop_path,limit=4096))
                require(body=={'schema_version':1,'reason':'owned_parent_cancel'},'cancel_marker_changed')
                request_stop('owned_parent_cancel')
            elif clock()>=soft_deadline:request_stop('registered_chunk_deadline')
    class OutputPath(base):
        def open(self,*args,**kwargs):
            stream=super().open(*args,**kwargs)
            return ProgressStream(stream,observe) if Path(self)==output/'progress.jsonl' else stream
    def plain(value):
        path=original_plain(value)
        return OutputPath(path) if Path(path).absolute()==output else path
    def restore(torch,path,model,optimizer,scaler,**kwargs):
        require(kwargs.get('purpose','training')=='training','training_resume_only')
        lifecycle={'operation':'restore','snapshots':[],'original_called':False,'original_completed':False}
        def capture(stage):
            if memory_snapshot is not None:lifecycle['snapshots'].append({'stage':stage,'memory':memory_snapshot(torch)})
        state['checkpoint_lifecycle'].append(lifecycle)
        files.monitor.sample();capture('before_cache_release');torch.cuda.empty_cache();capture('after_cache_release');files.monitor.sample();captured=[]
        lifecycle['original_called']=True
        result=original_restore(TorchLoadProxy(torch,files,captured),path,model,optimizer,scaler,**kwargs)
        lifecycle['original_completed']=True;capture('after_original_restore')
        require(len(captured)==1 and captured[0]['binding']==publication.binding,'single_restored_state_required')
        expected={k:captured[0][k] for k in ('cursor','updates','committed_exposures')}
        require(expected==resume_expected,'exact_resume_cursor_required')
        state['restore']={**expected,**restored_rng_equal(torch,worker,captured[0]),'original_restore_called':True,
            'load_policy':'owned_fd_weights_only_cpu','cache_release_before_restore':True,'safe_globals_cleared_and_empty':True}
        state['objects']=(torch,model,optimizer,scaler,{k:kwargs[k] for k in ('binding','settings')})
        del captured[:];return result
    def save(torch,path,model,optimizer,scaler,**kwargs):
        require(kwargs.get('purpose','training')=='training' and all(p.grad is None for p in model.parameters()),'save_requires_committed_no_pending_gradients')
        lifecycle={'operation':'save','cursor':kwargs['cursor'],'updates':kwargs['updates'],'snapshots':[],
            'original_called':False,'original_completed':False};state['checkpoint_lifecycle'].append(lifecycle)
        def capture(stage):
            if memory_snapshot is not None:lifecycle['snapshots'].append({'stage':stage,'memory':memory_snapshot(torch)})
        files.monitor.sample();capture('before_cache_release');torch.cuda.empty_cache();capture('after_cache_release');files.monitor.sample()
        lifecycle['original_called']=True;result=original_save(torch,path,model,optimizer,scaler,**kwargs)
        lifecycle['original_completed']=True;capture('after_original_save');return result
    worker.plain=plain;worker._restore_checkpoint=restore
    worker._save_checkpoint=save
    worker.file_hash=files.hash;worker.publish_training_checkpoint=publication.publish;worker.resolve_training_checkpoint=publication.resolve
    worker._published_training_payload=publication.published;worker.retain_training_checkpoint=publication.retain
    worker.prune_training_checkpoints=publication.prune
    # A5 itself supplies the serializer; its save body and state shape stay intact.
    def publish_bounded(folder,serializer,**kwargs):
        from io import RawIOBase
        class Bounded(RawIOBase):
            def writable(self):return True
            def tell(self):return self.stream.tell()
            def flush(self):
                if not self.stream.closed:self.stream.flush()
            def write(self,buffer):
                view=memoryview(buffer).cast('B');done=0
                require(self.stream.tell()+len(view)<=2*1024**3,'checkpoint_size_limit')
                while done<len(view):
                    block=view[done:done+1024**2];files.tick(len(block));n=self.stream.write(block)
                    require(n==len(block),'checkpoint_write_incomplete');done+=n
                return done
        def write(stream):
            writer=Bounded();writer.stream=stream;serializer(writer);writer.flush()
        return publication.publish(folder,write,**kwargs)
    worker.publish_training_checkpoint=publish_bounded
    return state
