"""Fixed reviewed-worker exception instrumentation; default invocation is inert.

No raw exception message, locals, source text, tensors, argv or environment is
published. Only the externally guarded, exact fit-probe invocation is accepted.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import stat
import sys
from uuid import UUID, uuid4

ROOT=Path('/tmp/mnc-harness-1015')
ASSETS=ROOT/'assets/dfine-train-seed42-v2'
CORRECTION=ROOT/'assets/dfine-pixel-contract-v3'
WORKER=CORRECTION/'code/mnc_harness/adapters/dfine_worker.py'
WORKER_SHA='83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7'
RUNTIME=ROOT/'environments/cuda-cp310-v1/site'
PURPOSE='fixed_dfine83_fit_exception_diagnostic_only_v1'
MAX_FRAMES=24
MAX_CHAIN=3
_FUNCTION=re.compile(r'[A-Za-z_<>][A-Za-z0-9_.<>]{0,79}\Z')
_TYPES=frozenset({'RuntimeError','OutOfMemoryError','ValueError','TypeError','KeyError','AttributeError',
    'IndexError','AssertionError','NotImplementedError','ImportError','ModuleNotFoundError','MemoryError',
    'FileNotFoundError','PermissionError','OSError','SystemExit','KeyboardInterrupt'})


def category(error):
    # Text is examined in memory only. None of it is returned or written.
    text=str(error).lower()
    if type(error).__name__=='OutOfMemoryError' or 'out of memory' in text:return 'CudaOrHostOutOfMemory'
    if any(token in text for token in ('non-finite','nonfinite','not finite')):return 'NonfiniteValueOrGradient'
    if any(token in text for token in ('modified by an inplace operation','in-place operation','inplace operation')):
        return 'AutogradInplace'
    if any(token in text for token in ('size mismatch','sizes of tensors must match','must match the size',
            'mat1 and mat2 shapes','cannot be multiplied','shape mismatch','invalid for input of size')):
        return 'ShapeMismatch'
    if isinstance(error,AttributeError):return 'MissingAttribute'
    if isinstance(error,KeyError):return 'MissingKey'
    if isinstance(error,(ImportError,ModuleNotFoundError)):return 'ImportCompatibility'
    if isinstance(error,(SystemExit,KeyboardInterrupt)):return 'ControlExit'
    if isinstance(error,ValueError) and re.fullmatch('dfine_[a-z0-9_]{1,100}',str(error)):
        return 'ReviewedWorkerContractViolation'
    return 'OtherRuntimeException'


def source_label(filename):
    path=Path(filename).absolute()
    if path==WORKER.absolute():return 'worker/dfine_worker.py'
    if path==Path(__file__).absolute():return 'diagnostic/lab-dfine-fit-diagnostic.py'
    for root,prefix in ((ASSETS/'source','official/'),(RUNTIME,'runtime/')):
        if path.is_relative_to(root.absolute()):
            relative=path.relative_to(root.absolute()).as_posix()
            if len(relative)<=220 and re.fullmatch(r'[A-Za-z0-9_./-]+\.py',relative):return prefix+relative
    return None


def structured_details(error):
    text=str(error);details={}
    identifier=r'([A-Za-z_][A-Za-z0-9_]{0,63})'
    if isinstance(error,KeyError) and len(error.args)==1 and type(error.args[0]) is str and re.fullmatch(identifier,error.args[0]):
        details['key_identifier']=error.args[0]
    if isinstance(error,TypeError):
        unexpected=re.search(r"unexpected keyword argument ['\"]"+identifier+r"['\"]",text)
        if unexpected:details['unexpected_keyword_identifier']=unexpected.group(1)
        if re.search(r'missing \d+ required (?:positional|keyword-only) arguments?',text):
            details['missing_argument_identifiers']=re.findall(r"['\"]"+identifier+r"['\"]",text)[-8:]
    if isinstance(error,AttributeError):
        attribute=re.search(r"['\"]"+identifier+r"['\"] object has no attribute ['\"]"+identifier+r"['\"]",text)
        if attribute:details.update(class_identifier=attribute.group(1),attribute_identifier=attribute.group(2))
        else:
            attribute=re.search(r"has no attribute ['\"]"+identifier+r"['\"]",text)
            if attribute:details['attribute_identifier']=attribute.group(1)
    if category(error)=='ShapeMismatch':
        shapes=[]
        for raw in re.findall(r'[\[(]([0-9 ,x]+)[\])]',text[:4096]):
            values=[int(value) for value in re.findall(r'\d+',raw)]
            if 1<=len(values)<=8 and all(value<=10000000 for value in values):shapes.append(values)
            if len(shapes)==8:break
        if shapes:details['numeric_shapes']=shapes
    return details


def runtime_supplement():
    value={'metadata_read_only':True,'new_cuda_context_requested':False,'state':'unavailable'}
    torch=sys.modules.get('torch')
    if torch is None:return value
    try:
        version=str(getattr(torch,'__version__',''));backend=str(getattr(getattr(torch,'version',None),'cuda',''))
        if re.fullmatch(r'[0-9][0-9A-Za-z.+_-]{0,63}',version):value['torch_version']=version
        if re.fullmatch(r'[0-9]+(?:\.[0-9]+){0,2}',backend):value['torch_cuda_version']=backend
        if torch.cuda.is_initialized():
            allocated=torch.cuda.max_memory_allocated();reserved=torch.cuda.max_memory_reserved()
            if type(allocated) is int and type(reserved) is int and 0<=allocated<=reserved:
                value.update(peak_allocated_bytes=allocated,peak_reserved_bytes=reserved)
        value['state']='available_loaded_runtime_only'
    except BaseException:value['state']='supplement_unavailable_diagnostic_preserved'
    return value


def exception_diagnostic(error):
    chain=[];seen=set()
    while error is not None and id(error) not in seen and len(chain)<MAX_CHAIN:
        seen.add(id(error));frames=[];omitted=0;trace=error.__traceback__
        while trace is not None:
            code=trace.tb_frame.f_code;label=source_label(code.co_filename)
            if label is not None:
                frames.append({'source':label,'function':code.co_name if _FUNCTION.fullmatch(code.co_name) else '<redacted>',
                    'line':int(trace.tb_lineno)})
            else:omitted+=1
            trace=trace.tb_next
        omitted+=max(0,len(frames)-MAX_FRAMES)
        chain.append({'exception_type':type(error).__name__ if type(error).__name__ in _TYPES else 'OtherException',
            'category':category(error),'details':structured_details(error),'frames':frames[-MAX_FRAMES:],'omitted_frame_count':omitted})
        error=error.__cause__ if error.__cause__ is not None else None if error.__suppress_context__ else error.__context__
    return {'exception_chain':chain,'chain_limit':MAX_CHAIN,'frames_per_exception_limit':MAX_FRAMES,
        'raw_messages_saved':False,'locals_saved':False,'source_text_saved':False}


def private_directory(path):
    value=path.lstat()
    if not stat.S_ISDIR(value.st_mode) or value.st_uid!=1015 or stat.S_IMODE(value.st_mode)!=0o700:
        raise ValueError('dfine_diagnostic_private_directory_required')


def verified_worker():
    for directory in (WORKER.parent,*WORKER.parent.parents):
        private_directory(directory)
        if directory==ROOT:break
    before=WORKER.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_uid!=1015 or before.st_nlink!=1
            or stat.S_IMODE(before.st_mode)!=0o600 or before.st_size>128*1024):
        raise ValueError('dfine_diagnostic_worker_identity_invalid')
    fd=os.open(WORKER,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    key=lambda value:(value.st_dev,value.st_ino,value.st_uid,value.st_mode,value.st_nlink,value.st_size,value.st_mtime_ns,value.st_ctime_ns)
    with os.fdopen(fd,'rb') as stream:
        first=os.fstat(stream.fileno());raw=stream.read(128*1024+1);last=os.fstat(stream.fileno())
    if (key(before)!=key(first) or key(before)!=key(last) or key(before)!=key(WORKER.lstat())
            or hashlib.sha256(raw).hexdigest()!=WORKER_SHA):raise ValueError('dfine_diagnostic_worker_source_changed')
    return raw


def publish(folder,value):
    private_directory(folder)
    path=folder/'fit-diagnostic.json';temporary=folder/('fit-diagnostic-'+uuid4().hex+'.tmp')
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    if len(raw)>32768:raise ValueError('dfine_diagnostic_output_limit')
    fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def invoke_fixed_train(namespace,folder,base):
    original=namespace['main'].__globals__['train']
    def instrumented(*args,**kwargs):
        publish(folder,{**base,'state':'fixed_train_entered','model_loaded':None,'gpu_used':None})
        try:
            result=original(*args,**kwargs)
        except BaseException as error:
            diagnostic={**base,'state':'exception_captured',**exception_diagnostic(error)}
            publish(folder,diagnostic)
            # Save the core diagnosis first; optional loaded-runtime metadata
            # cannot erase it or import a package/create a CUDA context.
            diagnostic['runtime_supplement']=runtime_supplement();publish(folder,diagnostic)
            raise
        publish(folder,{**base,'state':'fixed_train_returned_without_exception'})
        return result
    namespace['main'].__globals__['train']=instrumented
    return namespace['main']()


def main():
    if len(sys.argv)==1:
        print(json.dumps({'state':'not_executed','model_loaded':False,'gpu_used':False}));return 0
    folder=Path.cwd();job=folder.name
    expected=['fit-probe','--assets',str(CORRECTION/'assets.v3.json'),'--train-manifest',str(ASSETS/'train/train-manifest.json'),
        '--settings',str(ASSETS/'settings.json'),'--device','cuda','--output',str(folder/'fit-probe')]
    if (os.getuid()!=1015 or folder.parent!=ROOT or str(UUID(job))!=job or sys.argv[1:]!=expected
            or not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode):
        raise ValueError('dfine_diagnostic_exact_guarded_fit_required')
    private_directory(folder);verified_worker()
    base={'schema_version':1,'purpose':PURPOSE,'job_id':job,'worker_path':str(WORKER),'worker_sha256':WORKER_SHA,
        'diagnostic_only':True,'fit_promotion_allowed':False,'training_completed':False,
        'numeric_algorithm_modified':False,'raw_messages_saved':False,'locals_saved':False,'source_text_saved':False}
    # Non-main name keeps the original worker's CLI catch boundary callable.
    namespace=runpy.run_path(str(WORKER),run_name='mnc_fixed_dfine83_diagnostic_source')
    return invoke_fixed_train(namespace,folder,base)


if __name__=='__main__':raise SystemExit(main())
