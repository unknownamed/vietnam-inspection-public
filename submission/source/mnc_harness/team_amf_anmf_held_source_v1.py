"""Finite Windows source closure: hold read-share handles and validate live bytes/names.

Initial SHA/semantics qualification and current observations are distinct. Live
checks rehash the same held FDs, including potential writable-mapping mutations.
No ACL changes, directory locks or outside-root reads; original asset checks remain.
"""
from pathlib import Path
from threading import RLock
import ctypes
from ctypes import wintypes as w
import hashlib,json,os,time

ROOT=Path(__file__).resolve().parents[1]
SELF='mnc_harness/team_amf_anmf_held_source_v1.py'
RUNNER='mnc_harness/team_amf_anmf_runner_v12.py'


def require(value,code):
    if value is not True:raise ValueError('held_source_'+code)


def canonical(value):
    p=Path(value);p=p if p.is_absolute()else ROOT/p
    p=p.absolute()
    require('..'not in p.parts and p.is_relative_to(ROOT),'project_canonical_path')
    require(p.resolve()==p,'canonical_no_alias')
    return p


def closure(registration):
    """The exact finite Registration.verify read closure, deduplicated, not discovered."""
    raw=registration.raw;ref=registration.ref
    require(type(raw)is bytes and len(raw)==ref['bytes']and hashlib.sha256(raw).hexdigest()==ref['sha256'],
        'initial_exact_registration_bytes')
    d=json.loads(raw);require(d==registration.data,'parsed_graph_matches_exact_registration')
    refs=list(d['source_pins'])+[registration.ref,d['original_comparison'],
        d['private_functional_registration_provenance'],d['capture_profile_metadata']]
    refs += [d['parts'][name]['calibration']for name in('AMF','ANMF')]
    rows={}
    for ref in refs:
        require(type(ref)is dict and set(ref)=={'path','sha256','bytes'}and type(ref['bytes'])is int
            and 0<ref['bytes']<=8*1024**2 and type(ref['sha256'])is str and len(ref['sha256'])==64
            and all(c in'0123456789abcdef'for c in ref['sha256']),'exact_bounded_pin')
        p=canonical(ref['path']);key=os.path.normcase(str(p));row=dict(ref,path=str(p))
        require(key not in rows or rows[key]==row,'conflicting_duplicate_pin');rows[key]=row
    required={os.path.normcase(str(ROOT/n))for n in(SELF,RUNNER)}
    require(required<=set(rows),'helper_and_runner_in_actual_source_graph')
    return tuple(rows[k]for k in sorted(rows))


class Native:
    class Info(ctypes.Structure):
        _fields_=[('attrs',w.DWORD),('created',w.FILETIME),('accessed',w.FILETIME),('written',w.FILETIME),
            ('volume',w.DWORD),('size_hi',w.DWORD),('size_lo',w.DWORD),('links',w.DWORD),('id_hi',w.DWORD),('id_lo',w.DWORD)]
    class Basic(ctypes.Structure):
        _fields_=[('created',ctypes.c_longlong),('accessed',ctypes.c_longlong),('written',ctypes.c_longlong),
            ('changed',ctypes.c_longlong),('attrs',w.DWORD)]
    class Standard(ctypes.Structure):
        _fields_=[('allocated',ctypes.c_longlong),('size',ctypes.c_longlong),('links',w.DWORD),
            ('delete_pending',ctypes.c_ubyte),('directory',ctypes.c_ubyte)]
    def __init__(self):
        require(os.name=='nt','Windows_only')
        self.k=ctypes.WinDLL('kernel32',use_last_error=True);k=self.k
        k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE];k.CreateFileW.restype=w.HANDLE
        k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
        k.GetFileInformationByHandle.argtypes=[w.HANDLE,ctypes.POINTER(self.Info)];k.GetFileInformationByHandle.restype=w.BOOL
        k.GetFileInformationByHandleEx.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD];k.GetFileInformationByHandleEx.restype=w.BOOL
        k.GetFinalPathNameByHandleW.argtypes=[w.HANDLE,w.LPWSTR,w.DWORD,w.DWORD];k.GetFinalPathNameByHandleW.restype=w.DWORD
        k.GetFileType.argtypes=[w.HANDLE];k.GetFileType.restype=w.DWORD
        k.GetHandleInformation.argtypes=[w.HANDLE,ctypes.POINTER(w.DWORD)];k.GetHandleInformation.restype=w.BOOL
    def checked(self,ok):
        if not ok:raise ctypes.WinError(ctypes.get_last_error())
    def open(self,p,directory=False):
        # Directory names are observed, never exclusively locked. Files share READ only.
        h=self.k.CreateFileW(str(p),0x80 if directory else 0x80000000,7 if directory else 1,
            None,3,0x00200000|(0x02000000 if directory else 0),None)
        if h in(None,ctypes.c_void_p(-1).value):raise ctypes.WinError(ctypes.get_last_error())
        return h
    def info(self,h,p,directory=False):
        i=self.Info();b=self.Basic();s=self.Standard();flags=w.DWORD()
        self.checked(self.k.GetHandleInformation(h,ctypes.byref(flags)));require(not(flags.value&1),'noninherited_handle')
        require(self.k.GetFileType(h)==1,'disk_file_type')
        self.checked(self.k.GetFileInformationByHandle(h,ctypes.byref(i)))
        self.checked(self.k.GetFileInformationByHandleEx(h,0,ctypes.byref(b),ctypes.sizeof(b)))
        self.checked(self.k.GetFileInformationByHandleEx(h,1,ctypes.byref(s),ctypes.sizeof(s)))
        require(not(i.attrs&0x400)and not(b.attrs&0x400)and not bool(s.delete_pending),'no_reparse_or_delete_pending')
        require(bool(i.attrs&0x10)==directory and bool(s.directory)==directory,'regular_file_or_directory')
        text=ctypes.create_unicode_buffer(32768);n=self.k.GetFinalPathNameByHandleW(h,text,len(text),0)
        self.checked(n);require(n<len(text),'bounded_final_path')
        actual=text.value
        if actual.startswith('\\\\?\\UNC\\'):actual='\\\\'+actual[8:]
        elif actual.startswith('\\\\?\\'):actual=actual[4:]
        require(os.path.normcase(actual)==os.path.normcase(str(p)),'same_current_canonical_path')
        fileid=(int(i.volume),(int(i.id_hi)<<32)|int(i.id_lo))
        if directory:return fileid
        size=(int(i.size_hi)<<32)|int(i.size_lo)
        require(i.links==s.links==1 and size==s.size and i.attrs==b.attrs,'single_link_size_attributes')
        created=(int(i.created.dwHighDateTime)<<32)|int(i.created.dwLowDateTime)
        written=(int(i.written.dwHighDateTime)<<32)|int(i.written.dwLowDateTime)
        require(created==b.created and written==b.written,'same_native_creation_write_times')
        return (*fileid,size,int(i.links),int(i.attrs),created,written,int(b.changed))
    def observe_path(self,p,directory=False):
        h=self.open(p,directory)
        try:
            first=self.info(h,p,directory);last=self.info(h,p,directory)
            require(first==last,'stable_current_native_identity');return first
        finally:self.checked(self.k.CloseHandle(h))


class HeldSourceProof:
    """Only owned source handles; no destructor releasing a still-live worker's proof."""
    def __init__(self,rows):
        self.native=Native();self.lock=RLock();self.files=[];self.ancestors={};self.released=False
        self.hash_started=time.monotonic();self.qualified_at=None;self.last_live=None
        try:
            normalized={}
            for ref in rows:
                p=canonical(ref['path']);key=os.path.normcase(str(p));row=dict(ref,path=str(p))
                require(type(row['bytes'])is int and 0<row['bytes']<=8*1024**2,'bounded_source_bytes')
                require(key not in normalized or normalized[key]==row,'conflicting_source');normalized[key]=row
            self.rows=tuple(normalized[k]for k in sorted(normalized));require(bool(self.rows),'nonempty_source_set')
            ancestors=set()
            for row in self.rows:
                for p in Path(row['path']).parents:
                    if not p.is_relative_to(ROOT):break
                    ancestors.add(p)
            # Exactly one snapshot for each shared ancestor, independent of file count.
            for p in sorted(ancestors,key=str):self.ancestors[p]=self.native.observe_path(p,True)
            import msvcrt
            for row in self.rows:
                p=Path(row['path']);h=self.native.open(p);stream=None
                try:
                    before=self.native.info(h,p);require(before[2]==row['bytes'],'expected_source_size')
                    descriptor=msvcrt.open_osfhandle(int(h),os.O_RDONLY|os.O_BINARY);h=None
                    try:stream=os.fdopen(descriptor,'rb',buffering=0)
                    except BaseException:os.close(descriptor);raise
                    os.set_inheritable(stream.fileno(),False)
                    handle=msvcrt.get_osfhandle(stream.fileno());raw=stream.read(row['bytes']+1)
                    after=self.native.info(handle,p)
                    require(before==after and len(raw)==row['bytes']and hashlib.sha256(raw).hexdigest()==row['sha256'],'held_FD_initial_SHA')
                    self.files.append({'stream':stream,'handle':handle,'path':p,'identity':before});stream=None
                finally:
                    if stream is not None:stream.close()
                    if h is not None:self.native.checked(self.native.k.CloseHandle(h))
            self.hash_completed=time.monotonic();self.check()
        except BaseException:
            self._close_owned();raise
    @classmethod
    def qualify(cls,registration):
        raw=registration.raw;ref=dict(registration.ref);parsed=json.loads(raw)
        proof=cls(closure(registration))
        try:
            require(proof.held_bytes(ref)==raw,'registration_same_held_FD_bytes')
            # Original semantic verification reads the same exact, now held bytes.
            registration.verify()
            require(registration.raw==raw and registration.ref==ref and registration.data==parsed,
                'immutable_initial_semantic_graph')
            proof.check();proof.qualified_at=time.monotonic();return proof
        except BaseException:
            proof._close_owned();raise  # Called before worker creation/resume only.
    def qualification(self):
        require(not self.released and self.qualified_at is not None,'complete_initial_qualification')
        return {'kind':'held_share_READ_same_FD_SHA_source_closure_v1','source_pins':[dict(r)for r in self.rows],
            'initial_native_file_identities':[{'path':str(r['path']),'identity':list(r['identity'])}for r in self.files],
            'initial_unique_ancestor_identities':[{'path':str(p),'native_id':list(i)}for p,i in self.ancestors.items()],
            'unique_ancestor_count':len(self.ancestors),'file_count':len(self.files),
            'SHA_observation_started_monotonic':self.hash_started,'SHA_observation_completed_monotonic':self.hash_completed,
            'registration_semantics_qualified_monotonic':self.qualified_at,'file_handles_noninherited':True}
    def held_bytes(self,ref):
        with self.lock:
            require(not self.released,'held_bytes_before_release')
            p=canonical(ref['path']);row=next(r for r in self.files if r['path']==p)
            row['stream'].seek(0);raw=row['stream'].read(ref['bytes']+1)
            require(len(raw)==ref['bytes']and hashlib.sha256(raw).hexdigest()==ref['sha256'],'same_held_FD_bytes')
            return raw
    def check(self,checkpoint=None):
        import msvcrt
        with self.lock:
            started=time.monotonic();require(not self.released and len(self.files)==len(self.rows),'all_handles_continuously_held')
            if checkpoint is not None:checkpoint()
            for p,expected in self.ancestors.items():
                require(self.native.observe_path(p,True)==expected,'same_unique_ancestor_native_identity')
            if checkpoint is not None:checkpoint()
            observed_bytes=0
            for index,(row,expected_pin) in enumerate(zip(self.files,self.rows)):
                if checkpoint is not None and index%8==0:checkpoint()
                h=msvcrt.get_osfhandle(row['stream'].fileno());require(h==row['handle'],'same_owned_held_handle')
                before=self.native.info(h,row['path'])
                current_before=self.native.observe_path(row['path'])
                row['stream'].seek(0);raw=row['stream'].read(expected_pin['bytes']+1)
                require(len(raw)==expected_pin['bytes']and hashlib.sha256(raw).hexdigest()==expected_pin['sha256'],
                    'live_same_held_FD_SHA_size_EOF')
                observed_bytes+=len(raw)
                current=self.native.observe_path(row['path'])
                after=self.native.info(h,row['path'])
                require(before==after==current_before==current==row['identity'],'live_held_current_file_identity_join')
            if checkpoint is not None:checkpoint()
            for p,expected in self.ancestors.items():
                require(self.native.observe_path(p,True)==expected,'same_unique_ancestor_native_identity_after')
            if checkpoint is not None:checkpoint()
            self.last_live={'kind':'live_continuously_held_source_proof_v1','observation_started_monotonic':started,
                'observation_completed_monotonic':time.monotonic(),'initial_SHA_qualified_monotonic':self.hash_completed,
                'file_count':len(self.files),'unique_ancestors_checked':len(self.ancestors),'ancestor_passes':2,
                'content_SHA_rerun':True,'same_held_FD_bytes_rehashed':observed_bytes}
            return dict(self.last_live)
    def _close_owned(self):
        errors=[]
        for row in self.files:
            try:
                if not row['stream'].closed:row['stream'].close()
            except BaseException as error:errors.append(type(error).__name__)
        self.released=all(row['stream'].closed for row in self.files)
        require(not errors and self.released,'owned_handle_release_verified')
    def release_after_worker_closed(self,worker_closed):
        require(worker_closed is True,'retain_until_exact_worker_closed')
        with self.lock:
            count=len(self.files);self._close_owned()
            return {'released_only_own_source_handles':True,'worker_closed_before_release':True,'handle_count':count}
