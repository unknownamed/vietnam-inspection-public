"""Read a few real training examples from the public dataset ZIP using HTTP ranges."""
from pathlib import Path
from urllib.request import Request, urlopen
from io import BytesIO
import io
import json
import zipfile
import hashlib
from PIL import Image
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
DEST=ROOT/'data/document_examples/ksdd2'
URL='https://data.vicos.si/datasets/KSDD/KolektorSDD2.zip'
SOURCE='https://www.vicos.si/resources/kolektorsdd2/'

class RemoteZip(io.RawIOBase):
    def __init__(self):
        with urlopen(Request(URL,method='HEAD'),timeout=25) as response:
            self.length=int(response.headers['Content-Length'])
        self.position=0
        self.downloaded=0
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        self.position=offset if whence==0 else self.position+offset if whence==1 else self.length+offset
        if self.position<0:raise ValueError('Negative seek')
        return self.position
    def read(self,n=-1):
        if n<0:n=self.length-self.position
        n=min(n,self.length-self.position)
        if n==0:return b''
        if n>8_000_000:raise ValueError('Only small ZIP member reads are allowed')
        end=self.position+n-1
        request=Request(URL,headers={'Range':f'bytes={self.position}-{end}'})
        with urlopen(request,timeout=25) as response:
            if response.status!=206:raise RuntimeError('Server did not honor byte range')
            if not response.headers.get('Content-Range','').startswith(f'bytes {self.position}-{end}/'):
                raise RuntimeError('Unexpected range response')
            data=response.read(n+1)
        if len(data)!=n:raise RuntimeError('Incomplete range read')
        self.position+=n;self.downloaded+=n
        return data

def load_pair(archive,name):
    original_name=name[:-7]+'.png'
    mask_bytes=archive.read(name)
    image_bytes=archive.read(original_name)
    mask=np.asarray(Image.open(BytesIO(mask_bytes)).convert('L'))>0
    positive=bool(mask.any())
    bounds=None
    if positive:
        yy,xx=np.where(mask)
        bounds=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]
    identifier=Path(original_name).stem
    (DEST/(identifier+'.png')).write_bytes(image_bytes)
    (DEST/(identifier+'_GT.png')).write_bytes(mask_bytes)
    return {'sample_id':identifier,'zip_image_member':original_name,'zip_mask_member':name,
            'image_file':identifier+'.png','mask_file':identifier+'_GT.png','is_defect':positive,
            'dimensions':list(Image.open(BytesIO(image_bytes)).size),'bbox':bounds,
            'image_sha256':hashlib.sha256(image_bytes).hexdigest(),'mask_sha256':hashlib.sha256(mask_bytes).hexdigest()}

def main():
    DEST.mkdir(parents=True,exist_ok=True)
    stream=RemoteZip()
    selected=[]
    with zipfile.ZipFile(stream) as archive:
        names=archive.namelist()
        masks=[i for i in archive.infolist() if '/train/' in '/'+i.filename and i.filename.endswith('_GT.png')]
        print(json.dumps({'zip_bytes':stream.length,'members':len(names),'train_masks':len(masks),'example_names':names[:8]}),flush=True)
        if not masks:raise RuntimeError('No training mask members found')
        low=sorted(masks,key=lambda i:(i.compress_size,i.filename))[:3]
        high=sorted(masks,key=lambda i:(-i.compress_size,i.filename))[:5]
        for info in low+high:
            value=load_pair(archive,info.filename)
            selected.append(value)
            print(json.dumps({'sample':value['sample_id'],'defect':value['is_defect'],'bbox':value['bbox']}),flush=True)
    manifest={'source_page':SOURCE,'dataset_zip':URL,'license':'CC BY-NC-SA 4.0','license_url':'https://creativecommons.org/licenses/by-nc-sa/4.0/',
              'provider':'Kolektor Group d.o.o.; ViCoS Lab','purpose':'Training-split illustration for planning document, not a model evaluation',
              'retrieved_on':'2026-10-08','whole_zip_bytes':stream.length,'bytes_read':stream.downloaded,'examples':selected}
    (DEST/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
    print(json.dumps({'destination':str(DEST),'examples':len(selected),'bytes_read':stream.downloaded},ensure_ascii=False))

if __name__=='__main__':main()
