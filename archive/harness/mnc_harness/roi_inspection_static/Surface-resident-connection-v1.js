// Optional display only. Original server/CAS/controller remain the execution gate.
function mncSurfaceResidentConnection(owner) {
  const inspect=document.getElementById('inspectWhole'),lang=document.getElementById('lang');
  if(!inspect||!lang||inspect.dataset.residentConnectionInstalled)return;
  inspect.dataset.residentConnectionInstalled='true';
  const original=inspect.onclick,area=document.createElement('div'),notice=document.createElement('p'),check=document.createElement('button');
  notice.setAttribute('role','status');check.type='button';area.append(notice,check);
  const message=document.getElementById('message');(message||inspect).insertAdjacentElement('afterend',area);
  const lex={ko:{closed:'검사 연결을 사용할 수 없습니다. 연결을 확인한 뒤 화면을 새로고침하세요.',waiting:'검사 연결을 준비 중입니다. 연결을 확인한 뒤 화면을 새로고침하세요.',error:'검사 연결을 확인할 수 없습니다. 연결을 확인한 뒤 화면을 새로고침하세요.',ready:'검사 연결을 확인했습니다. 화면을 새로고침하세요.',check:'연결 확인'},vi:{closed:'Không thể sử dụng kết nối kiểm tra. Kiểm tra kết nối rồi tải lại trang.',waiting:'Đang chuẩn bị kết nối kiểm tra. Kiểm tra kết nối rồi tải lại trang.',error:'Không thể xác nhận kết nối kiểm tra. Kiểm tra kết nối rồi tải lại trang.',ready:'Đã xác nhận kết nối kiểm tra. Hãy tải lại trang.',check:'Kiểm tra kết nối'}};
  let locked=false,key='',checking=false;
  const text=()=>lex[lang.value]||lex.ko;
  function render(){notice.textContent=key?text()[key]:'';area.hidden=!key;check.textContent=text().check;check.disabled=checking;if(locked)inspect.disabled=true;}
  const observer=new MutationObserver(()=>{if(locked&&!inspect.disabled)inspect.disabled=true;});
  observer.observe(inspect,{attributes:true,attributeFilter:['disabled']});
  async function state(){
    const response=await fetch('/_SurfaceResidentSession/'+owner+'/status',{method:'GET',cache:'no-store',credentials:'same-origin',redirect:'error'});
    if(!response.ok)throw Error('resident_status_unavailable');
    const value=await response.json();
    if(value.owner_session_id!==owner||typeof value.phase!=='string')throw Error('resident_status_identity');
    return value;
  }
  function unavailable(value){locked=true;key=value&&['closed','blocked_unverified_closure'].includes(value.phase)?'closed':'waiting';render();}
  async function refresh(manual){
    if(checking)return;checking=true;render();
    try{const value=await state();
      if(value.phase==='resident_idle'){
        if(locked){key='ready';if(manual)window.location.reload();}
        else key='';
      }else unavailable(value);
    }catch(_){locked=true;key='error';}
    finally{checking=false;render();}
  }
  inspect.onclick=async function(event){
    if(locked||checking){event.preventDefault();return;}
    checking=true;inspect.disabled=true;
    try{const value=await state();if(value.phase!=='resident_idle'){unavailable(value);return;}
      // One explicit click invokes the original handler once; never synthesize a click.
      if(typeof original==='function')return await original.call(this,event);
    }catch(_){locked=true;key='error';}
    finally{checking=false;render();}
  };
  check.onclick=()=>refresh(true);lang.addEventListener('change',render);
  // Failure is sticky until explicit page reload; no automatic model restart/query.
  render();refresh(false);
}
