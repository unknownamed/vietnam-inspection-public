/* Local Team named-ROI typed delegate only. No generic proxy, upload, preload or retry. */
(()=>{'use strict';
const main=document.querySelector('main[data-photo]');if(!main)return;
const photo=main.dataset.photo,base='/api/Team-named-ROI-delegate-v1/'+encodeURIComponent(photo),$=x=>document.getElementById(x);
const panel=document.createElement('section');panel.id='TeamNamedROILocal';panel.setAttribute('aria-live','polite');
const inspect=document.createElement('button'),cancel=document.createElement('button'),notice=document.createElement('p'),setup=document.createElement('a');
inspect.type=cancel.type='button';setup.href='http://127.0.0.1:8903/';setup.target='_blank';setup.rel='noopener';panel.append(inspect,cancel,notice,setup);
const nav=main.querySelector('nav');if(!nav)return;nav.after(panel);
const style=document.createElement('style');style.textContent='#TeamNamedROILocal{border:1px solid #b94014;padding:12px;margin:12px 0}#TeamNamedROILocal button{margin:4px;padding:10px}body[data-Team-named-busy="true"] .layout,body[data-Team-named-busy="true"] main>nav{pointer-events:none;opacity:.7}@media print{#TeamNamedROILocal{display:none}}';document.head.append(style);
const words={ko:{inspect:'확정 부위 검사',cancel:'검사 취소 요청',setup:'사진 등록·원 기준 확정 화면',ready:'두 부위 이상을 저장·확정한 뒤 원 전체사진 검사를 한 번 실행하거나 검증된 원 분석을 재사용합니다.',draft:'수정 중인 부위를 먼저 저장하고 명시 확정하세요.',running:'처리 중 · 원 모델과 소유 보호가 유지됩니다.',reserved:'검사 입장 확인 중',cancel_requested:'취소 중 · 원 요청 종료를 확인합니다.',cancelled_before_model_closed:'모델 호출 전 취소 완료',cancelled_discard_closed:'취소 완료 · 결과를 사용하지 않습니다.',complete_mapped_current:'전체사진 원 분석을 부위에 연결했습니다.',complete_original_retained_mapping_stale:'원 분석은 보존됐습니다. 부위가 바뀌어 현재 보고서로 표시하지 않습니다.',reused_verified_original_mapping:'검증된 현재 원 분석을 재사용했습니다. 새 추론은 없습니다.',failed_preserved_closed:'요청 실패를 보존했습니다. 자동 재검사하지 않습니다.',unknown:'확인 필요 · 자동 재시도하지 않습니다. 원 결과·비용을 보존합니다.',other:'다른 사진의 요청이 처리 중입니다.',closed_original_retained_unqualified:'원 분석은 보존됐지만 이 요청의 현재 결과로 표시하지 않습니다.'},
vi:{inspect:'Kiểm tra vùng đã xác nhận',cancel:'Yêu cầu hủy kiểm tra',setup:'Đăng ký ảnh và xác nhận tham chiếu gốc',ready:'Lưu và xác nhận ít nhất hai vùng; kiểm tra toàn ảnh một lần hoặc dùng lại phân tích gốc đã xác minh.',draft:'Lưu và xác nhận rõ ràng các vùng đang chỉnh sửa trước.',running:'Đang xử lý · bảo vệ mô hình và chủ sở hữu vẫn được duy trì.',reserved:'Đang xác nhận quyền thực hiện',cancel_requested:'Đang hủy · chờ xác minh kết thúc yêu cầu gốc.',cancelled_before_model_closed:'Đã hủy trước khi gọi mô hình',cancelled_discard_closed:'Đã hủy · không sử dụng kết quả.',complete_mapped_current:'Đã liên kết phân tích toàn ảnh gốc vào các vùng.',complete_original_retained_mapping_stale:'Phân tích gốc được giữ lại; vùng đã đổi nên không hiển thị là báo cáo hiện tại.',reused_verified_original_mapping:'Dùng lại phân tích gốc hiện tại đã xác minh; không suy luận mới.',failed_preserved_closed:'Đã giữ bằng chứng thất bại; không tự kiểm tra lại.',unknown:'Cần xác minh; không tự thử lại. Giữ kết quả gốc và chi phí.',other:'Yêu cầu cho ảnh khác đang được xử lý.',closed_original_retained_unqualified:'Phân tích gốc được giữ lại nhưng không hiển thị là kết quả hiện tại của yêu cầu này.'}};
let current=null,control=null,busy=false,message='ready',polling=false;
let refreshFlight=null,readyPending=false,stopped=false;
const lang=()=>($('lang')?.value==='vi'?'vi':'ko'),tr=k=>words[lang()][k]||words[lang()].unknown;
const dirtyOrBusy=()=>!$('save')?.disabled||!!$('confirm')?.disabled;
function render(){inspect.textContent=tr('inspect');cancel.textContent=tr('cancel');setup.textContent=tr('setup');
 const active=!!current?.active;inspect.disabled=busy||active||!!current?.another_photo_active||!current?.query_eligible||dirtyOrBusy();
 cancel.disabled=busy&&!active||!control||!active||!!current?.active?.closure_verified;
 // Exact-case attribute used by the scoped stylesheet (dataset name casing is not inferred).
 document.body.setAttribute('data-Team-named-busy',active?'true':'false');
 const code=current?.another_photo_active?'other':!active&&dirtyOrBusy()?'draft':active?current.active.state:message;
 notice.textContent=tr(code);}
async function api(action,body){const r=await fetch(base+'/'+action,{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined,cache:'no-store'});const v=await r.json();if(!r.ok)throw Error('Team_named_ROI_request_not_qualified');return v;}
function exactControl(v){return{token:v.token,inspection_id:v.inspection_id,revision:v.revision,session_id:v.session_id};}
function refresh(){
 if(stopped)return Promise.reject(Error('Team_named_ROI_page_closed'));
 if(refreshFlight)return refreshFlight;
 readyPending=false;
 const flight=api('state').then(v=>{if(v.inspection_id!==photo)throw Error('Team_named_ROI_photo_mismatch');
  if(stopped)throw Error('Team_named_ROI_page_closed');
  current=v;control=v.active?exactControl(v.active):null;if(!v.active&&v.last_closed)message=v.last_closed.state;render();return v;});
 refreshFlight=flight;
 const settled=()=>{if(refreshFlight===flight)refreshFlight=null;
  if(readyPending&&!stopped)queueMicrotask(()=>{if(readyPending&&!stopped)refreshForReady();});};
 flight.then(settled,settled);return flight;
}
function refreshForReady(){if(stopped)return;if(refreshFlight){readyPending=true;return;}
 refresh().catch(()=>{if(!stopped){message='unknown';render();}});}
// Explicit begin/cancel/finally checks need a response requested after that
// action, even if an older initial/periodic state GET was already in flight.
async function freshRefresh(){if(refreshFlight){try{await refreshFlight;}catch(_){}}
 return refresh();}
let cancelPendingReport=null;
function openSavedReport(mapping){
 if(cancelPendingReport)cancelPendingReport();
 const key='TeamNamedROIReport:'+photo;let stopped=false,scheduled=false;
 const stop=()=>{if(stopped)return;stopped=true;observer.disconnect();
  window.removeEventListener('pagehide',stop);
  main.removeEventListener('input',edited,true);main.removeEventListener('change',edited,true);main.removeEventListener('click',manual,true);
  if(sessionStorage.getItem(key)===mapping)sessionStorage.removeItem(key);
  if(cancelPendingReport===stop)cancelPendingReport=null;};
 const edited=event=>{if(event.target?.id!=='lang')stop();};
 const manual=event=>{if(['report','save','confirm','add','remove','map','bundleVersions'].includes(event.target?.id))stop();};
 const attempt=()=>{scheduled=false;if(stopped)return;
  if(!main.isConnected||document.querySelector('main[data-photo]')!==main||main.dataset.photo!==photo){stop();return;}
  const history=$('history'),report=$('report');
  if(dirtyOrBusy()||!history||!report||report.disabled||report.hidden||![...history.options].some(o=>o.value===mapping))return;
  history.value=mapping;stop();report.click();};
 const observer=new MutationObserver(()=>{if(!stopped&&!scheduled){scheduled=true;queueMicrotask(attempt);}});
 cancelPendingReport=stop;
 observer.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['disabled','hidden','data-photo']});
 window.addEventListener('pagehide',stop,{once:true});
 main.addEventListener('input',edited,true);main.addEventListener('change',edited,true);main.addEventListener('click',manual,true);
 attempt();
}
inspect.onclick=async()=>{if(busy||!current?.query_eligible||dirtyOrBusy())return;busy=true;render();
 try{const fresh=await freshRefresh();if(!fresh.query_eligible||dirtyOrBusy())throw Error('Team_named_ROI_not_current');
  message='reserved';const q=await api('begin',fresh.begin_binding);
  if(q.state==='reused_verified_original_mapping'){message=q.state;sessionStorage.setItem('TeamNamedROIReport:'+photo,q.mapping_id);location.reload();return;}
  control=exactControl(q);current.active=q;render();
  const result=await api('inspect',control);message=result.state;
  if(result.mapping_current===true&&result.mapping_id){sessionStorage.setItem('TeamNamedROIReport:'+photo,result.mapping_id);location.reload();return;}
 }catch(_){message='unknown';}finally{busy=false;try{await freshRefresh();}catch(_){message='unknown';render();}}};
cancel.onclick=async()=>{if(!control||!current?.active)return;const exact={...control};message='cancel_requested';render();
 try{const v=await api('cancel',exact);message=v.state;await freshRefresh();}catch(_){message='unknown';render();}};
$('lang')?.addEventListener('change',render);for(const id of['save','confirm','x','y','w','h','regionName'])$(id)?.addEventListener('input',render);
let wasReady=!dirtyOrBusy();
const readyObserver=new MutationObserver(()=>{const ready=!dirtyOrBusy();
 if(!wasReady&&ready)refreshForReady();wasReady=ready;});
for(const id of ['save','confirm']){const button=$(id);if(button)readyObserver.observe(button,{attributes:true,attributeFilter:['disabled']});}
const refreshTimer=setInterval(()=>{render();if(stopped||polling||!(current?.active||current?.another_photo_active))return;
 polling=true;refresh().catch(()=>{if(!stopped){message='unknown';render();}}).finally(()=>polling=false);},1000);
window.addEventListener('pagehide',()=>{stopped=true;readyPending=false;clearInterval(refreshTimer);readyObserver.disconnect();},{once:true});
refresh().then(()=>{const key='TeamNamedROIReport:'+photo,mapping=sessionStorage.getItem(key);if(mapping)openSavedReport(mapping);}).catch(()=>{message='unknown';render();});
})();
