// Thread request()/safe() live in a frozen closure. Intercept transport only.
(() => {
  const anchor = document.getElementById('error'), language = document.getElementById('lang');
  if (!anchor || !language || typeof globalThis.fetch !== 'function') throw new Error('Thread_recovery_contract');
  const words = {
    ko: {failed:'서버 연결 또는 응답을 확인하지 못했습니다. 저장 상태를 확인하십시오.',
      check:'연결 확인', checking:'연결 확인 중', restored:'서버 연결을 확인했습니다. 목록을 새로고침하여 저장 상태를 확인하십시오.'},
    vi: {failed:'Không xác minh được kết nối hoặc phản hồi máy chủ. Hãy kiểm tra trạng thái lưu.',
      check:'Kiểm tra kết nối', checking:'Đang kiểm tra kết nối', restored:'Đã xác minh kết nối máy chủ. Làm mới danh sách để kiểm tra trạng thái lưu.'}
  };
  const panel = document.createElement('section'); panel.id='threadConnectionRecoveryV2'; panel.hidden=true;
  panel.setAttribute('role','alert'); panel.setAttribute('aria-live','polite');
  const notice=document.createElement('p'), button=document.createElement('button');
  button.type='button'; button.className='button secondary'; panel.append(notice,button);
  anchor.insertAdjacentElement('beforebegin',panel);
  let status='failed', checking=false, generation=0;
  const text=()=>words[language.value==='vi'?'vi':'ko'];
  function render(){notice.textContent=text()[status];button.textContent=text()[checking?'checking':'check'];button.disabled=checking;}
  function failure(){generation++;status='failed';panel.hidden=false;render();return new Error(text().failed);}
  const previousFetch=globalThis.fetch.bind(globalThis);
  globalThis.fetch=async function(input,...rest){
    // Exact frozen Thread relative API requests only; unrelated URLs pass through.
    if(typeof input!=='string'||!input.startsWith('/api/thread/'))return previousFetch(input,...rest);
    let response;
    try{response=await previousFetch(input,...rest);}
    catch(error){if(error?.name==='AbortError')throw error;throw failure();}
    const json=response.json.bind(response);
    response.json=async function(...args){
      try{return await json(...args);}
      catch(error){if(error?.name==='AbortError')throw error;throw failure();}
    };
    // The exact native Response, status, headers, HTTP body and other methods survive.
    return response;
  };
  button.onclick=async()=>{
    if(checking)return;checking=true;const attempt=++generation;render();
    try{
      const response=await previousFetch('/api/thread/inspections',{method:'GET',cache:'no-store'});
      if(!response.ok)throw new Error('Thread_connection_check_failed');
      const value=await response.json();
      if(!value||!Array.isArray(value.inspections))throw new Error('Thread_connection_check_invalid');
      if(attempt===generation)status='restored';
    }catch{if(attempt===generation)status='failed';}
    finally{checking=false;render();}
  };
  language.addEventListener('change',render);render();
})();
