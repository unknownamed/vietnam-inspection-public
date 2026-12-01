"""HEAD-only official pinned DINO assets with the user's existing Hub login.

No token, account identity, response body or signed redirect URL is recorded.
"""
import datetime,hashlib,json,logging,sys,time,urllib.request,urllib.error
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'runtime/environments/dfine-cuda-cp312-v1/Lib/site-packages'))
logging.disable(logging.CRITICAL)
from huggingface_hub import get_token

ASSETS=(('DINOv3-L','facebook/dinov3-vitl16-pretrain-lvd1689m','ea8dc2863c51be0a264bab82070e3e8836b02d51','model.safetensors'),
        ('DINOv3-7B','facebook/dinov3-vit7b16-pretrain-lvd1689m','b80367753773648a6793235ab9c65cdbb029506f','model-00001-of-00006.safetensors'))
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def main():
    started=time.monotonic();token=get_token();rows=[]
    if token is None:
        print(json.dumps({'state':'standard_HF_authentication_absent','token_printed':False}));return 2
    opener=urllib.request.build_opener(NoRedirect())
    try:
        for label,repo,revision,filename in ASSETS:
            url='https://huggingface.co/'+repo+'/resolve/'+revision+'/'+filename
            request=urllib.request.Request(url,headers={'Authorization':'Bearer '+token},method='HEAD')
            try:response=opener.open(request,timeout=15)
            except urllib.error.HTTPError as error:response=error
            with response:
                status=response.code;commit=response.headers.get('X-Repo-Commit')
                rows.append({'candidate':label,'repository':repo,'revision':revision,'filename':filename,'http_status':status,
                    'repo_commit_matches':commit==revision if commit is not None else None,
                    'authorized_asset_response':status in (200,302,303,307,308) and (commit is None or commit==revision),
                    'response_body_read':False,'signed_redirect_followed_or_saved':False})
    finally:token=None
    result={'schema_version':1,'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'purpose':'official_DINO_pinned_weight_authenticated_HEAD_only','source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'standard_user_HF_authentication_used':True,'credentials_printed_or_saved_to_project':False,'account_identity_recorded':False,
        'candidates':rows,'all_candidates_accessible':len(rows)==2 and all(r['authorized_asset_response'] for r in rows),
        'weights_downloaded':False,'model_or_GPU_used':False,'elapsed_wall_seconds':time.monotonic()-started}
    out=PROJECT/'qa-output'/('dinov3-authenticated-access-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.json')
    with out.open('x',encoding='utf-8') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({'receipt':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
        'statuses':{r['candidate']:r['http_status'] for r in rows},'all_candidates_accessible':result['all_candidates_accessible']}))
    return 0 if result['all_candidates_accessible'] else 1

if __name__=='__main__':raise SystemExit(main())
