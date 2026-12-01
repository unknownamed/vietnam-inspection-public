/* English named-report PDF only. Existing KO/VI handlers and saved data stay intact. */
(()=>{'use strict';
 const main=document.querySelector('main[data-photo]'),panel=document.getElementById('reportPanel');
 const button=document.getElementById('savedRnPDFV1'),status=document.getElementById('savedRnPDFStatusV1');
 if(!main||!panel||!button||!status)return;
 const uuid=/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
 let busy=false,ended=false,viewEpoch=0;
 main.addEventListener('input',()=>{++viewEpoch;},true);
 main.addEventListener('change',()=>{++viewEpoch;},true);
 window.addEventListener('mnc-display-language-change',()=>{++viewEpoch;});
 const selected=()=>{
  const photo=main.dataset.photo,mapping=document.getElementById('history')?.value;
  const revision=document.getElementById('reportVersions')?.value;
  const editable=document.getElementById('print');
  if(!uuid.test(photo||'')||!uuid.test(mapping||'')||!/^\d{1,7}$/.test(revision||'')||
     Number(revision)<1||Number(revision)>1000000||panel.hidden||!editable||editable.disabled)return null;
  return {photo,mapping,revision:Number(revision),scope:document.getElementById('reportScope')?.textContent||''};
 };
 const key=b=>b?JSON.stringify(b):'';
 button.addEventListener('click',async event=>{
  if(busy){event.preventDefault();event.stopImmediatePropagation();return;}
  if(document.documentElement.dataset.mncDisplayLang!=='en')return;
  event.preventDefault();event.stopImmediatePropagation();
  if(busy||ended)return;
  const binding=selected();if(!binding)return;const startedEpoch=viewEpoch;
  busy=true;button.setAttribute('aria-busy','true');
  status.textContent='Preparing the English PDF of the selected saved revision…';
  try{
   const response=await fetch('/operator-english-pdf/'+binding.photo+'/'+binding.mapping+'/'+binding.revision,{cache:'no-store'});
   if(!response.ok||response.headers.get('Content-Type')?.split(';')[0]!=='application/pdf')throw Error('English_PDF_unavailable');
   const blob=await response.blob();
   if(ended||viewEpoch!==startedEpoch||document.documentElement.dataset.mncDisplayLang!=='en'||key(selected())!==key(binding)){
    status.textContent='The view changed. This PDF was not downloaded; select the saved revision again.';return;
   }
   const url=URL.createObjectURL(blob),link=document.createElement('a');
   link.href=url;link.download='MNC-report-R'+binding.revision+'-en.pdf';link.hidden=true;
   document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
   status.textContent='English PDF downloaded. Original operator-written text is preserved.';
  }catch(_){if(!ended)status.textContent='English PDF could not be verified. The saved report is unchanged; no automatic retry was made.';}
  finally{busy=false;button.removeAttribute('aria-busy');}
 },true);
 window.addEventListener('pagehide',()=>{ended=true;},{once:true});
})();
