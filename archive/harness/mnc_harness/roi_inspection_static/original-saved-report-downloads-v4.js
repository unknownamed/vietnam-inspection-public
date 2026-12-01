/* One optional panel in the existing local app. Saved original reports only.
 * No new server/model, UUID entry, query/metadata POST, polling or auto retry. */
window.mountOriginalSavedReportDownloadsV1=function(container){
 'use strict';if(!container||container.dataset.savedReportsMounted)return;
 container.dataset.savedReportsMounted='1';
 const label=document.createElement('h2'),photo=document.createElement('select'),rn=document.createElement('select'),language=document.createElement('select'),reload=document.createElement('button'),download=document.createElement('button'),notice=document.createElement('p');
 for(const [value,text]of [['ko','한국어'],['vi','Tiếng Việt']]){const o=document.createElement('option');o.value=value;o.textContent=text;language.append(o);}
 language.value=document.documentElement.lang==='vi'?'vi':'ko';reload.type=download.type='button';notice.setAttribute('role','status');
 container.append(label,photo,rn,language,reload,download,notice);
 let epoch=0,busy=false,loaded=null,stopped=false;
 const words={ko:{title:'저장 보고서 PDF',reload:'저장 차수 새로고침',download:'PDF 내보내기',note:'원 검사 화면에서 저장한 보고서만 내려받습니다. 다른 창의 미저장 내용은 포함하지 않습니다.',error:'저장 보고서를 읽지 못했습니다. 원 검사 화면과 저장 차수를 확인하고 새로고침하세요.'},
 vi:{title:'PDF báo cáo đã lưu',reload:'Làm mới phiên bản đã lưu',download:'Xuất PDF',note:'Chỉ tải báo cáo đã lưu trong màn hình kiểm tra gốc. Nội dung chưa lưu ở cửa sổ khác không được đưa vào.',error:'Không đọc được báo cáo đã lưu. Kiểm tra màn hình gốc và phiên bản rồi làm mới.'}};
 function render(){const t=words[language.value];label.textContent=t.title;reload.textContent=t.reload;download.textContent=t.download;photo.disabled=rn.disabled=language.disabled=reload.disabled=busy;download.disabled=busy||!loaded||!rn.value;}
 async function read(){const own=++epoch;busy=true;loaded=null;render();try{
  const index=photo.value;if(!index)return;
  const r=await fetch('/api/local-saved-reports/'+index,{cache:'no-store'});if(!r.ok)throw Error('read');const value=await r.json();
  if(stopped||own!==epoch)return;
  if(value.blocked===true)throw Error('selected_original_scope_unavailable');
  rn.replaceChildren();for(const row of value.revisions){const o=document.createElement('option');o.value=String(row.revision);o.textContent=['R'+row.revision,row.author,row.time].filter(v=>typeof v==='string'&&v.trim()).join(' · ');rn.append(o);}
  rn.value=String(value.revisions.at(-1)?.revision||'');loaded=index;notice.textContent=words[language.value].note;
 }catch(_){notice.textContent=words[language.value].error;}finally{busy=false;render();}}
 async function start(){busy=true;render();try{
  const r=await fetch('/api/local-saved-reports/catalogue',{cache:'no-store'});if(!r.ok)throw Error('catalogue');const value=await r.json();
  photo.replaceChildren();for(const row of value.items){const o=document.createElement('option');o.value=String(row.index);o.textContent=row.name;photo.append(o);}
 }catch(_){notice.textContent=words[language.value].error;}finally{busy=false;render();}if(photo.value)await read();}
 photo.addEventListener('change',read);reload.addEventListener('click',()=>{if(busy||stopped)return;return photo.value&&photo.options.length?read():start();});language.addEventListener('change',()=>{notice.textContent=words[language.value].note;render();});
 download.addEventListener('click',async()=>{if(busy||loaded!==photo.value||!rn.value)return;const index=loaded,revision=rn.value,lang=language.value,own=epoch;busy=true;render();
  try{const r=await fetch('/api/local-saved-reports/'+index+'/'+revision+'/'+lang+'/pdf',{cache:'no-store'});if(!r.ok||r.headers.get('content-type')?.split(';')[0]!=='application/pdf')throw Error('PDF');const blob=await r.blob();if(stopped||own!==epoch)return;
   const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=photo.options[photo.selectedIndex].textContent+'-R'+revision+'-'+lang+'.pdf';a.hidden=true;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }catch(_){notice.textContent=words[lang].error;}finally{busy=false;render();}});
 window.addEventListener('pagehide',()=>{stopped=true;++epoch;},{once:true});start();
 return {destroy(){stopped=true;++epoch;container.replaceChildren();}};
};

for(const container of document.querySelectorAll('[data-original-saved-reports]'))window.mountOriginalSavedReportDownloadsV1(container);
