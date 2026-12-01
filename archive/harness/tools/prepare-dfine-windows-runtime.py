"""Fixed Windows CP312 D-FINE wheel metadata plan. Inert unless --metadata.

Only publisher JSON/index text is fetched. This tool never downloads wheels,
installs packages, imports ML, starts a child, or alters an environment.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

PROJECT=Path(__file__).resolve().parents[1]
LAB=PROJECT/'requirements/model-runtime-lab.lock.json'
LOCAL=PROJECT/'runtime/environments/patchcore-cuda-cp312-v1'
OUTPUT=PROJECT/'requirements/dfine-windows-cp312.lock.json'
TEXT=PROJECT/'requirements/dfine-windows-cp312.lock.txt'
QA=PROJECT/'qa-output/dfine-windows-runtime-metadata-v1'
ROOTS=('torch','torchvision','numpy','pillow','scipy','pyyaml','tensorboard','faster-coco-eval','calflops','setuptools','transformers','loguru')
TARGET={'os_name':'nt','sys_platform':'win32','platform_system':'Windows','platform_machine':'AMD64',
 'implementation_name':'cpython','platform_python_implementation':'CPython','python_version':'3.12',
 'python_full_version':'3.12.14','implementation_version':'3.12.14','extra':'','platform_release':'','platform_version':''}


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(path,value):
    raw=canonical(value);path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() and path.read_bytes()!=raw:raise ValueError('dfine_windows_metadata_existing_bytes_differ')
    if not path.exists():
        with path.open('xb') as stream:stream.write(raw)
    return raw


def fetch(url,limit=8*1024**2):
    parsed=urlparse(url)
    if parsed.scheme!='https' or parsed.hostname not in ('pypi.org','download.pytorch.org') or parsed.query:
        raise ValueError('dfine_windows_publisher_metadata_origin_required')
    with urlopen(Request(url,headers={'User-Agent':'MNC-fixed-runtime-metadata/1'}),timeout=20) as response:
        if urlparse(response.url).hostname!=parsed.hostname:raise ValueError('dfine_windows_metadata_redirect_rejected')
        raw=response.read(limit+1)
    if len(raw)>limit:raise ValueError('dfine_windows_metadata_limit')
    return raw


def select_wheel(document,*,tags,python_version='3.12.14'):
    from packaging.utils import parse_wheel_filename
    from packaging.specifiers import SpecifierSet
    rank={tag:index for index,tag in enumerate(tags)};choices=[]
    for row in document['urls']:
        if row.get('packagetype')!='bdist_wheel' or row.get('yanked'):continue
        filename=row['filename']
        try:_,_,_,wheel_tags=parse_wheel_filename(filename)
        except Exception:continue
        compatible=wheel_tags&rank.keys()
        if not compatible or row.get('requires_python') and python_version not in SpecifierSet(row['requires_python']):continue
        if (urlparse(row['url']).scheme!='https' or urlparse(row['url']).hostname!='files.pythonhosted.org'
                or urlparse(row['url']).query or not re.fullmatch('[0-9a-f]{64}',row['digests']['sha256'])):
            raise ValueError('dfine_windows_wheel_publisher_digest_required')
        choices.append((min(rank[tag] for tag in compatible),filename,row))
    if not choices:raise ValueError('dfine_windows_exact_version_has_no_cp312_windows_wheel')
    return min(choices,key=lambda x:(x[0],x[1]))[2]


def effective_requirements(values,environment=TARGET):
    from packaging.requirements import Requirement
    result=[]
    for text in values or []:
        requirement=Requirement(text)
        if requirement.url:raise ValueError('dfine_windows_dependency_direct_url_forbidden')
        if not requirement.marker or requirement.marker.evaluate(environment=environment):result.append(requirement)
    return result


def resolve():
    from packaging.tags import cpython_tags,compatible_tags
    from packaging.utils import canonicalize_name
    from packaging.version import Version
    from email.parser import BytesParser
    lab_raw=LAB.read_bytes();lab=json.loads(lab_raw)
    versions={canonicalize_name(row['name']):row['version'] for row in lab['packages']}
    local=json.loads((LOCAL/'installed-runtime-manifest.json').read_bytes())
    tags=list(cpython_tags((3,12),platforms=['win_amd64']))+list(compatible_tags((3,12),interpreter='cp312',platforms=['win_amd64']))
    selected={};pending=set(ROOTS);metadata={};edges=[]
    def one(name):
        version=versions.get(name)
        if version is None:raise ValueError('dfine_windows_dependency_version_not_in_frozen_lab_lock:'+name)
        if name in ('torch','torchvision'):
            proof=local['wheel_proofs'][name];filename=proof['filename']
            index='https://download.pytorch.org/whl/cu128/'+name+'/'
            raw=fetch(index);links=re.findall(r'href="([^"]+)"',raw.decode())
            matches=[link for link in links if unquote(urlparse(link).path.rsplit('/',1)[-1])==filename]
            if len(matches)!=1 or urlparse(matches[0]).fragment!='sha256='+proof['sha256']:
                raise ValueError('dfine_windows_official_torch_index_digest_changed')
            url=matches[0].split('#',1)[0]
            if url.startswith('/'):url='https://download.pytorch.org'+url
            if urlparse(url).hostname not in ('download.pytorch.org','download-r2.pytorch.org'):
                raise ValueError('dfine_windows_torch_wheel_origin_changed')
            dist=next((LOCAL/'Lib/site-packages').glob(name+'-*.dist-info/METADATA'))
            message=BytesParser().parsebytes(dist.read_bytes());requires=message.get_all('Requires-Dist',[])
            row={'name':name,'version':version,**proof,'url':url,'publisher_metadata':index,
                'publisher_metadata_sha256':sha(raw),'requires_python':message.get('Requires-Python'),'requires_dist':requires,
                'dependency_metadata_origin':'existing_exact_version_dist_info','dependency_metadata_sha256':sha(dist.read_bytes())}
            receipt={'url':index,'raw_sha256':sha(raw),'selected_filename':filename,'selected_sha256':proof['sha256']}
        else:
            url='https://pypi.org/pypi/'+name+'/'+version+'/json';raw=fetch(url);document=json.loads(raw)
            if Version(document['info']['version'])!=Version(version):raise ValueError('dfine_windows_publisher_version_changed')
            wheel=select_wheel(document,tags=tags)
            row={'name':name,'version':version,'filename':wheel['filename'],'bytes':wheel['size'],
                'sha256':wheel['digests']['sha256'],'url':wheel['url'],'publisher_metadata':url,
                'publisher_metadata_sha256':sha(raw),'requires_python':wheel.get('requires_python'),
                'requires_dist':document['info'].get('requires_dist') or [],'dependency_metadata_origin':'publisher_version_json'}
            receipt={'url':url,'raw_sha256':sha(raw),'selected':wheel,'requires_dist':row['requires_dist']}
        return name,row,receipt
    while pending:
        batch=sorted(pending);pending=set()
        with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(one,batch))
        for name,row,receipt in results:selected[name]=row;metadata[name]=receipt
        for name in batch:
            for requirement in effective_requirements(selected[name]['requires_dist']):
                target=canonicalize_name(requirement.name);version=versions.get(target)
                if version is None or Version(version) not in requirement.specifier:
                    raise ValueError('dfine_windows_frozen_dependency_constraint_unsatisfied:'+target)
                if requirement.extras:raise ValueError('dfine_windows_unreviewed_dependency_extra')
                edges.append({'from':name,'to':target,'requirement':str(requirement)})
                if target not in selected:pending.add(target)
    packages=[selected[n] for n in sorted(selected)]
    result={'schema_version':1,'purpose':'dfine_windows_cp312_exact_eager_dependency_closure_v1','state':'publisher_metadata_verified_wheels_not_downloaded',
        'target_environment':TARGET,'target_directory':'runtime/environments/dfine-cuda-cp312-v1',
        'lab_lock_sha256':sha(lab_raw),'source_environment_modified':False,'model_imported':False,'packages_installed':False,
        'root_packages':list(ROOTS),'packages':packages,'dependency_edges':sorted(edges,key=lambda r:(r['from'],r['to'],r['requirement'])),
        'additional_source_import_roots':{'transformers':'calflops/flops_counter_hf.py imports AutoTokenizer but calflops METADATA omits transformers',
            'loguru':'official D-FINE requirements and solver import'},
        'package_count':len(packages),'requires_distribution_metadata_recheck_after_wheel_download':True,
        'lab_versions_retained_except_windows_platform_dependency_set':True,'runtime_manifest_sha256':None}
    for name,receipt in metadata.items():save(QA/(name+'.json'),receipt)
    save(OUTPUT,result)
    text='# Fixed Windows CP312 D-FINE eager closure. No environment has been installed.\n'
    text+='\n'.join(row['name']+'=='+row['version']+' --hash=sha256:'+row['sha256'] for row in packages)+'\n'
    if TEXT.exists() and TEXT.read_bytes()!=text.encode():raise ValueError('dfine_windows_existing_text_lock_changed')
    if not TEXT.exists():TEXT.write_bytes(text.encode())
    return {'state':result['state'],'package_count':len(packages),'lock_path':str(OUTPUT),'lock_sha256':sha(OUTPUT.read_bytes()),
        'wheel_bytes_downloaded':0,'model_imported':False,'packages_installed':False}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--metadata',action='store_true');args=p.parse_args(argv)
    if not args.metadata:print(json.dumps({'state':'not_executed','network_used':False,'packages_installed':False}));return 0
    print(json.dumps(resolve()));return 0


if __name__=='__main__':raise SystemExit(main())
