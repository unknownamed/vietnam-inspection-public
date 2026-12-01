"""Existing KO/VI ROI frontend, three fixed candidates. Default inert/423.

Only a fixed catalog SHA and candidate ID are operator options. No HTTP input
can choose a path, executable, library or source. Model engines are trusted code.
"""
import argparse,hashlib,json,sys
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:sys.path.insert(0,str(PROJECT))

# Runs after the existing KO/VI provider UI in its same lexical scope. This
# selector changes the trusted backend; it never loads a model or starts a job.
CANDIDATE_UI=r'''
Object.assign(words.ko,{candidate:'분석 모델',candidateWaiting:'실행 검증 대기',candidateScope:'개발 후보 · 작업자 검토 필요'});
Object.assign(words.vi,{candidate:'Mô hình phân tích',candidateWaiting:'Chờ xác minh thực thi',candidateScope:'Ứng viên phát triển · Cần người vận hành xem xét'});
const candidatePanel=document.createElement('label'),candidateLabel=document.createElement('span'),candidateSelect=document.createElement('select');
candidatePanel.className='roi-candidate-selector';candidatePanel.style.cssText='display:grid;gap:5px;margin:8px 0';
candidateSelect.id='roiCandidate';candidatePanel.append(candidateLabel,candidateSelect);providerHeading.after(candidatePanel);
let candidateRows=[],candidateChanging=false;
function renderCandidates(){
 candidateLabel.textContent=t('candidate');candidateSelect.setAttribute('aria-label',t('candidate'));
 const selected=candidateRows.find(r=>r.selected)?.candidate_id||'';candidateSelect.replaceChildren();
 if(!selected){const option=document.createElement('option');option.value='';option.textContent=t('candidateWaiting');option.disabled=true;candidateSelect.append(option)}
 for(const row of candidateRows){const option=document.createElement('option');option.value=row.candidate_id;
  option.textContent=row.label[lang]+(row.state==='registered_native_engine'?'':' · '+t('candidateWaiting'));
  option.disabled=row.state!=='registered_native_engine';candidateSelect.append(option)}
 candidateSelect.value=selected;candidateSelect.disabled=candidateChanging||providerBusy||dirty;
}
const renderBeforeCandidate=render;render=function(){renderBeforeCandidate();renderCandidates()};
candidateSelect.onchange=async()=>{candidateChanging=true;renderCandidates();try{
 await api('/api/roi-candidates/select',{method:'POST',body:JSON.stringify({candidate_id:candidateSelect.value})});
 candidateRows=(await api('/api/roi-candidates')).candidates;
 if(state)adoptSaved(await api(`/api/inspections/${state.inspection.id}/roi`));
 }catch{}finally{candidateChanging=false;renderCandidates()}};
api('/api/roi-candidates').then(value=>{candidateRows=value.candidates;renderCandidates()}).catch(()=>{});
'''

def create_application(data_dir=None,*,catalog_sha256=None,candidate_id=None,verified_engines=(),allow_test_fixtures=False):
    from mnc_harness.roi_inspection_api import create_app
    from mnc_harness.roi_inspection_provider import RegisteredROICropAdapter,ROIProviderUnavailable
    from mnc_harness.storage import Store
    from mnc_harness import roi_candidate_bundle as bundle
    catalog=bundle.source_catalog()
    if catalog_sha256 is not None:
        bundle.require(bundle.sha(catalog_sha256),'catalog_sha_required')
        raw=bundle.CATALOG.read_bytes();bundle.require(len(raw)<=1024**2 and hashlib.sha256(raw).hexdigest()==catalog_sha256,'fixed_catalog_changed')
        catalog=json.loads(raw)
    # Explicit native verifiers are supplied by trusted application code only.
    # Existing D-FINE is connected concretely; DINO runtime registration remains
    # closed until its separate owned engine has actual native receipts.
    registered=list(verified_engines)
    if not registered and catalog_sha256 is not None:
        for value in catalog['candidates']:
            if value.get('candidate_id')==bundle.IDS[0] and value.get('native_verification') is not None:
                try:registered.append(bundle.verified_dfine_engine(value))
                except (ValueError,OSError,ROIProviderUnavailable):pass
    selector=bundle.CandidateSelectionEngine(catalog,registered,allow_test_fixtures=allow_test_fixtures)
    if candidate_id is not None:
        try:selector.select(candidate_id)
        except ROIProviderUnavailable:pass
    app=create_app(data_dir,backend=RegisteredROICropAdapter(selector,Store(data_dir).image_path),allow_test_fixtures=allow_test_fixtures)
    app.state.roi_candidates=selector
    original_script=next(row.endpoint for row in app.routes if getattr(row,'path',None)=='/roi-provider-ui.js')
    app.router.routes[:]=[row for row in app.routes if getattr(row,'path',None)!='/roi-provider-ui.js']
    @app.get('/roi-provider-ui.js')
    def script():
        from fastapi.responses import Response
        return Response(original_script().body.decode('utf-8')+'\n'+CANDIDATE_UI,media_type='text/javascript')
    @app.get('/api/roi-candidates')
    def candidates():return {'candidates':selector.public_catalog(),'model_execution_started':False}
    @app.post('/api/roi-candidates/select')
    def select(value:dict):
        from mnc_harness.roi_inspection_provider import admission_document
        from mnc_harness.manual_roi import ROIError
        bundle.require(type(value) is dict and set(value)=={'candidate_id'},'candidate_id_only')
        journal=app.state.roi_provider
        if not journal.lock.acquire(False):raise ROIError('roi_execution_in_progress')
        try:
            with journal.store._connection() as connection:
                row=connection.execute('SELECT token FROM roi_provider_owner WHERE id=1').fetchone()
                if row[0] is not None:raise ROIError('roi_prior_execution_cleanup_unknown')
            admission=selector.select(value['candidate_id'])
            return {'selected':value['candidate_id'],'admission':admission_document(admission),'model_execution_started':False}
        finally:journal.lock.release()
    return app

def main(argv=None):
    from mnc_harness.roi_candidate_bundle import IDS
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--serve',action='store_true')
    parser.add_argument('--candidate',choices=IDS);parser.add_argument('--catalog-sha256');parser.add_argument('--data-dir',type=Path);args=parser.parse_args(argv)
    if not args.serve:print(json.dumps({'state':'not_executed','server_started':False,'model_imported':False}));return 0
    import uvicorn
    uvicorn.run(create_application(args.data_dir,catalog_sha256=args.catalog_sha256,candidate_id=args.candidate),host='127.0.0.1',port=8000)
    return 0

if __name__=='__main__':raise SystemExit(main())
