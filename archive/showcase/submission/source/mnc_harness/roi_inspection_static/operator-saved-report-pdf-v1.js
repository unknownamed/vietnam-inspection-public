/* Saved server Rn only. No PUT, query, print(), browser attach or auto retry. */
(() => {
 'use strict';
 const main=document.querySelector('main[data-photo]'),photo=main?.dataset.photo;
 const old=document.getElementById('print'),panel=document.getElementById('reportPanel');
 if(!main||!photo||!old||!panel||document.getElementById('savedRnPDFV1'))return;
 const button=document.createElement('button'),status=document.createElement('p');
 button.id='savedRnPDFV1';button.type='button';button.disabled=true;
 status.id='savedRnPDFStatusV1';status.setAttribute('role','status');
 old.before(button,status);
 const style=document.createElement('style');style.textContent='@media print{#savedRnPDFV1,#savedRnPDFStatusV1{display:none!important}}';document.head.append(style);
 let binding=null,epoch=0,busy=false,stopped=false;
 const $=id=>document.getElementById(id),lang=()=>$('lang')?.value==='vi'?'vi':'ko';
 const words={ko:{button:'PDF 내보내기',busy:'PDF를 만들고 있습니다.',error:'PDF를 내려받지 못했습니다. 저장 차수를 확인한 뒤 다시 요청하세요.',saved:'저장본 PDF를 내려받았습니다.'},
 vi:{button:'Xuất PDF',busy:'Đang tạo PDF.',error:'Không tải được PDF. Kiểm tra phiên bản đã lưu rồi yêu cầu lại.',saved:'Đã tải PDF của bản lưu.'}};
 function same(b){return b&&b.photo===photo&&b.revision>=1&&!panel.hidden&&!old.disabled&&
  $('history')?.value===b.mapping&&$('reportVersions')?.value===String(b.revision)&&
  ($('reportScope')?.textContent||'').includes('ROI v'+b.bundle+' · R'+b.revision+' ·');}
 function render(){const text=words[lang()].button,disabled=busy||stopped||!same(binding);if(button.textContent!==text)button.textContent=text;if(button.disabled!==disabled)button.disabled=disabled;}
 const previous=window.fetch;
 window.fetch=async function(...args){
  const u=new URL(typeof args[0]==='string'||args[0]instanceof URL?args[0]:args[0].url,location.href);
  const method=String(args[1]?.method||args[0]?.method||'GET').toUpperCase();
  const report=u.origin===location.origin&&u.pathname.match(/^\/api\/operator-multi-roi\/([a-f0-9-]{36})\/(?:report|r01-report)\/([a-f0-9-]{36})$/);
  const mine=report&&report[1]===photo;let own=epoch;
  if(mine){own=++epoch;binding=null;render();}
  const response=await previous.apply(this,args);
  if(mine&&response.ok&&['GET','PUT'].includes(method))try{
   const value=await response.clone().json(),rn=value.operator_report?.revision;
   if(own===epoch&&value.mapping?.photo_id===photo&&value.mapping.mapping_id===report[2]&&Number.isSafeInteger(rn)&&rn>=1){
    binding={photo,mapping:report[2],revision:rn,bundle:value.mapping.bundle_revision};queueMicrotask(render);
   }
  }catch(_){}return response;
 };
 button.addEventListener('click',async()=>{
  const b=binding,language=lang();if(busy||!same(b))return;
  const own=epoch;busy=true;status.textContent=words[language].busy;render();
  try{
   const r=await previous('/api/operator-report-pdf/'+photo+'/'+b.mapping+'/'+b.revision+'/'+language,{cache:'no-store'});
   if(!r.ok||r.headers.get('content-type')?.split(';')[0]!=='application/pdf')throw Error('PDF');
   const blob=await r.blob();if(stopped||epoch!==own||binding!==b||!same(b)||lang()!==language)return;
   const url=URL.createObjectURL(blob),a=document.createElement('a');
   a.href=url;a.download='MNC-report-R'+b.revision+'-'+language+'.pdf';a.hidden=true;document.body.append(a);a.click();a.remove();
   setTimeout(()=>URL.revokeObjectURL(url),1000);status.textContent=words[language].saved;
  }catch(_){status.textContent=words[language].error;}finally{busy=false;render();}
 });
 const observer=new MutationObserver(render);observer.observe(panel,{subtree:true,childList:true,attributes:true,attributeFilter:['disabled','hidden']});
 for(const id of ['lang','history','reportVersions','bundleVersions'])$(id)?.addEventListener('change',()=>{status.textContent='';render();});
 window.addEventListener('pagehide',()=>{stopped=true;++epoch;observer.disconnect();render();},{once:true});render();
})();
