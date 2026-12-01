"""Small metadata/opaque file fixtures only; no real weights or model imports."""
import hashlib,json,struct,sys
from pathlib import Path
from types import ModuleType
import pytest

ROOT=Path(__file__).resolve().parents[1]
def subject():
    p=ROOT/'tools/verify-dinov3-7b-assets.py';m=ModuleType('_fixed_7B_metadata_tests');m.__file__=str(p)
    exec(compile(p.read_bytes(),str(p),'exec'),m.__dict__);return m
def header():return {'__metadata__':{'format':'pt'},'tensor':{'dtype':'F32','shape':[2,2],'data_offsets':[0,16]}}

def test_exact_header_extent_and_index():
    m=subject();v=m.tensor_inventory(header(),filename='shard',index={'tensor':'shard'},payload_bytes=16)
    assert v==[{'name':'tensor','shape':[2,2],'source_bytes':16,'offsets':[0,16]}]
    assert all(n not in sys.modules for n in ('torch','transformers','safetensors'))

@pytest.mark.parametrize('bad',['dtype','shape','size','wrong_shard','overlap','gap'])
def test_wrong_dtype_shape_extent_coverage_or_shard_rejected(bad):
    m=subject();h=header();index={'tensor':'shard'};size=16
    if bad=='dtype':h['tensor']['dtype']='BF16'
    if bad=='shape':h['tensor']['shape']=[True,4]
    if bad=='size':h['tensor']['data_offsets']=[0,15]
    if bad=='wrong_shard':index={'tensor':'other'}
    if bad in ('overlap','gap'):
        h['extra']={'dtype':'F32','shape':[1],'data_offsets':[12,16] if bad=='overlap' else [20,24]};index['extra']='shard';size=16 if bad=='overlap' else 24
    with pytest.raises(ValueError):m.tensor_inventory(h,filename='shard',index=index,payload_bytes=size)

def test_duplicate_JSON_keys_rejected():
    m=subject()
    with pytest.raises(ValueError,match='duplicate_JSON_key'):m.unique(b'{"x":1,"x":2}')

def test_header_reader_never_reads_tensor_payload(tmp_path,monkeypatch):
    m=subject();raw=json.dumps(header(),sort_keys=True,separators=(',',':')).encode();p=tmp_path/'shard';p.write_bytes(struct.pack('<Q',len(raw))+raw+b'x'*16)
    monkeypatch.setattr(m,'HEADERS',{'shard':(len(raw),hashlib.sha256(raw).hexdigest())});calls=[];real=Path.open
    class Guarded:
        def __init__(self,s):self.s=s
        def __enter__(self):self.s.__enter__();return self
        def __exit__(self,*a):return self.s.__exit__(*a)
        def read(self,size):
            assert size in (8,len(raw));calls.append(size);assert len(calls)<=2;return self.s.read(size)
        def fileno(self):return self.s.fileno()
        def tell(self):return self.s.tell()
    monkeypatch.setattr(Path,'open',lambda self,*a,**k:Guarded(real(self,*a,**k)))
    tensors,pin=m.header_file(p,filename='shard',index={'tensor':'shard'},expected_identity=m.key(p.stat()))
    assert calls==[8,len(raw)] and pin['full_tensor_payload_read'] is False and len(tensors)==1

def test_changed_identity_rejected_before_any_header_read(tmp_path,monkeypatch):
    m=subject();p=tmp_path/'shard';p.write_bytes(b'opaque');identity=m.key(p.stat());identity[1]+=1
    monkeypatch.setattr(Path,'open',lambda *a,**k:pytest.fail('changed identity was opened'))
    with pytest.raises(ValueError,match='downloaded_weight_identity_changed'):m.header_file(p,filename='shard',index={},expected_identity=identity)
