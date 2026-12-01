"""이 작업의 16MiB 읽기 경계 전용 I/O 양보. 모델·프로세스 제어 없음."""
from pathlib import Path
import hashlib,math,os,stat,time

MIB=1024**2
IO_FULL_WARNING_PERCENT=1.0
MAX_CONTINUOUS_WARNING_SECONDS=30.0
YIELD_POLL_SECONDS=.2

def require(value,code):
    if value is not True:raise ValueError('surface_head_eval864_'+code)

def pressure(text):
    result={}
    for line in text.splitlines():
        fields=line.split()
        if fields and fields[0] in ('some','full'):
            row=dict(x.split('=',1) for x in fields[1:]);avg=float(row['avg10']);total=int(row['total'])
            require(math.isfinite(avg) and avg>=0 and total>=0,'finite_IO_PSI')
            result[fields[0]]={'avg10':avg,'total_us':total}
    require(set(result)=={'some','full'},'complete_IO_PSI');return result

def io_stat(text):
    result=[]
    for line in text.splitlines():
        fields=line.split()
        if not fields:continue
        require(len(result)<64,'bounded_own_IO_devices')
        values={k:int(v) for k,v in (x.split('=',1) for x in fields[1:])}
        require(all(v>=0 for v in values.values()),'finite_own_IO_stat')
        result.append({'device':fields[0],**{k:values.get(k,0) for k in ('rbytes','wbytes','rios','wios')}})
    return result

class EvalReadGate:
    """한 worker의 필수 read만 양보. 다른 작업 신호/재개/예약 없음."""
    def __init__(self,cgroup,*,boundary,clock=time.monotonic,sleeper=time.sleep,reader=None):
        self.cgroup=Path(cgroup);self.boundary=boundary;self.clock=clock;self.sleep=sleeper
        self.reader=reader or self._read;self.samples=[];self.first=None;self.last=None
        self.warning_windows=0;self.yield_seconds=0.;self.read_bytes=0;self.sample_count=0
    @staticmethod
    def _read(path):
        with Path(path).open('r',encoding='ascii') as f:raw=f.read(16385)
        require(len(raw)<=16384,'bounded_IO_procfs');return raw
    def snapshot(self):
        try:
            own_stat=io_stat(self.reader(self.cgroup/'io.stat'));stat_provenance='own_cgroup_io.stat_available'
        except FileNotFoundError:
            own_stat=None;stat_provenance='own_cgroup_io.stat_FileNotFound_optional_unavailable_not_zero'
        process_io={}
        for line in self.reader(Path('/proc/self/io')).splitlines():
            name,value=line.split(':',1);value=int(value.strip())
            require(value>=0,'finite_own_process_IO')
            if name in ('rchar','wchar','syscr','syscw','read_bytes','write_bytes','cancelled_write_bytes'):process_io[name]=value
        require(all(k in process_io for k in ('rchar','read_bytes','write_bytes')),'own_process_IO_required')
        row={'observed_monotonic':self.clock(),
            'global_IO':pressure(self.reader(Path('/proc/pressure/io'))),
            'own_IO':pressure(self.reader(self.cgroup/'io.pressure')),
            'own_io_stat':own_stat,'own_io_stat_provenance':stat_provenance,
            'own_process_io':process_io,'own_process_io_provenance':'/proc/self/io_current_owned_worker_not_other_processes',
            'worker_feature_bytes_read':self.read_bytes}
        self.sample_count+=1
        if self.first is None:self.first=row
        self.last=row
        if len(self.samples)<128:self.samples.append(row)
        return row
    def before_read(self):
        self.boundary();row=self.snapshot();started=None
        while row['global_IO']['full']['avg10']>IO_FULL_WARNING_PERCENT:
            now=self.clock()
            if started is None:started=now;self.warning_windows+=1
            require(now-started<MAX_CONTINUOUS_WARNING_SECONDS,'IO_warning_sustained_ours_stop')
            self.boundary();before=self.clock();self.sleep(YIELD_POLL_SECONDS)
            self.yield_seconds+=max(0.,self.clock()-before);row=self.snapshot()
        return row
    def evidence(self):
        return {'purpose':'task_specific_eval864_16MiB_read_backpressure_v1','IO_full_warning_percent':IO_FULL_WARNING_PERCENT,
            'maximum_continuous_warning_seconds':MAX_CONTINUOUS_WARNING_SECONDS,'warning_windows':self.warning_windows,
            'yield_seconds':self.yield_seconds,'feature_payload_bytes_read':self.read_bytes,
            'samples_count':self.sample_count,'first':self.first,'last':self.last,'bounded_samples':self.samples,
            'global_pressure_not_attributed_to_other_users':True,'other_process_control':False}

def key(s):return [s.st_dev,s.st_ino,s.st_uid,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def read_feature(pin,*,allowed,gate):
    """기존 64MiB 특징 하나를 읽으며 16MiB마다 자체 읽기만 양보한다."""
    p=Path(pin['path']);require(str(p) in allowed and allowed[str(p)]==pin,'exact_feature_allowlist')
    a=p.lstat();require(stat.S_ISREG(a.st_mode) and not p.is_symlink() and a.st_uid==1015
        and a.st_nlink==1 and stat.S_IMODE(a.st_mode)==0o600 and a.st_size==pin['bytes']==64*MIB,'private64MiB_feature')
    if 'stat_key' in pin:require(key(a)==pin['stat_key'],'original_feature_identity')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK);blocks=[];h=hashlib.sha256();total=0
    try:
        require(key(a)==key(os.fstat(fd)),'feature_open_identity')
        while total<pin['bytes']:
            if total%(16*MIB)==0:gate.before_read()
            value=os.read(fd,min(MIB,pin['bytes']-total));require(bool(value),'complete_feature_read')
            h.update(value);blocks.append(value);total+=len(value);gate.read_bytes+=len(value)
        require(key(a)==key(os.fstat(fd))==key(p.lstat()) and total==pin['bytes'] and h.hexdigest()==pin['sha256'],'necessary_feature_SHA_and_identity')
        if hasattr(os,'posix_fadvise'):os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED)
    finally:os.close(fd)
    return b''.join(blocks)


def read_retained_map(pin,expected_stat,*,allowed,boundary):
    """고정 원438 map만 read-only FD/SHA 확인. feature/head 평가 없음."""
    p=Path(pin['path']);require(str(p) in allowed and allowed[str(p)]==pin,'exact_original_map_allowlist')
    a=p.lstat();require(stat.S_ISREG(a.st_mode) and not p.is_symlink() and a.st_uid==1015
        and a.st_nlink==1 and stat.S_IMODE(a.st_mode)==0o600 and 0<a.st_size==pin['bytes']<=256*1024
        and key(a)==expected_stat,'retained_map_identity')
    boundary();fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        require(key(a)==key(os.fstat(fd)),'retained_map_open_identity')
        blocks=[];h=hashlib.sha256();total=0
        while True:
            value=os.read(fd,65536)
            if not value:break
            h.update(value);blocks.append(value);total+=len(value);require(total<=pin['bytes'],'bounded_retained_map')
        require(total==pin['bytes'] and h.hexdigest()==pin['sha256'] and key(a)==key(os.fstat(fd))==key(p.lstat()),'retained_map_SHA_after_identity')
    finally:os.close(fd)
    return b''.join(blocks)
