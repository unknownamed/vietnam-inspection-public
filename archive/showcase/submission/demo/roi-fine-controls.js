/* Native-pixel controls for Root's bounded existing-editor hooks. Network/POST/storage: none. */
(() => {
  'use strict';
  if (window.__mncROIFineControlsV1) return;
  window.__mncROIFineControlsV1 = true;
  const words = {
    ko:{title:'원본 픽셀 미세 조정',unit:'1 px',move:'이동',size:'크기',left:'왼쪽',right:'오른쪽',up:'위',down:'아래',
      x:'X 위치',y:'Y 위치',width:'너비',height:'높이',leftEdge:'왼쪽 변',rightEdge:'오른쪽 변',topEdge:'위쪽 변',bottomEdge:'아래쪽 변',
      decrease:'1 픽셀 감소',increase:'1 픽셀 증가',edgeNote:'선택한 변만 1픽셀 움직이며 반대쪽 변은 유지합니다.',
      keyboard:'사진 편집기에 초점을 둔 뒤 방향키로 1픽셀, Shift + 방향키로 10픽셀 이동합니다. 입력 중인 텍스트와 수치는 가로채지 않습니다.',
      editor:'검사 부위 사진 편집기',overlay:'선택한 검사 부위의 편집 영역',photo:'원본 검사 사진',
      noSelection:'부위를 선택하면 미세 조정할 수 있습니다.',busy:'처리 중에는 부위를 조정할 수 없습니다.',historical:'과거 차수는 편집할 수 없습니다.',
      unknown:'원 요청 상태가 확인될 때까지 편집이 잠겨 있습니다.',reportDirty:'보고서의 미저장 편집을 먼저 확인하세요.',locked:'현재 편집이 잠겨 있습니다.',
      unavailable:'이 화면의 미세 조정 연결이 준비되지 않았습니다.',ready:'원본 픽셀 좌표를 기준으로 조정합니다.',
      failed:'조정이 적용되지 않았습니다. 선택 부위와 편집 상태를 확인하세요.',applied:'조정을 적용했습니다. 저장·확정은 기존 버튼에서 진행하세요.'},
    vi:{title:'Tinh chỉnh theo pixel ảnh gốc',unit:'1 px',move:'Di chuyển',size:'Kích thước',left:'Trái',right:'Phải',up:'Lên',down:'Xuống',
      x:'Vị trí X',y:'Vị trí Y',width:'Chiều rộng',height:'Chiều cao',leftEdge:'Cạnh trái',rightEdge:'Cạnh phải',topEdge:'Cạnh trên',bottomEdge:'Cạnh dưới',
      decrease:'Giảm 1 pixel',increase:'Tăng 1 pixel',edgeNote:'Chỉ dịch cạnh được chọn 1 pixel, giữ nguyên cạnh đối diện.',
      keyboard:'Đặt tiêu điểm vào trình sửa ảnh: phím mũi tên dịch 1 pixel; Shift + mũi tên dịch 10 pixel. Không chặn phím khi nhập văn bản hoặc số.',
      editor:'Trình sửa vùng kiểm tra trên ảnh',overlay:'Vùng kiểm tra được chọn để chỉnh sửa',photo:'Ảnh kiểm tra gốc',
      noSelection:'Chọn một vùng để tinh chỉnh.',busy:'Không chỉnh vùng khi đang xử lý.',historical:'Không chỉnh sửa phiên bản cũ.',
      unknown:'Chỉnh sửa bị khóa cho đến khi xác nhận trạng thái yêu cầu gốc.',reportDirty:'Hãy kiểm tra bản sửa báo cáo chưa lưu trước.',locked:'Chỉnh sửa hiện bị khóa.',
      unavailable:'Kết nối tinh chỉnh chưa sẵn sàng trên màn hình này.',ready:'Điều chỉnh theo tọa độ pixel của ảnh gốc.',
      failed:'Không áp dụng điều chỉnh. Kiểm tra vùng đã chọn và trạng thái chỉnh sửa.',applied:'Đã áp dụng. Lưu và xác nhận bằng các nút hiện có.'},
    en:{title:'Fine adjustment in original pixels',unit:'1 px',move:'Move',size:'Size',left:'Left',right:'Right',up:'Up',down:'Down',
      x:'X position',y:'Y position',width:'Width',height:'Height',leftEdge:'Left edge',rightEdge:'Right edge',topEdge:'Top edge',bottomEdge:'Bottom edge',
      decrease:'Decrease by 1 pixel',increase:'Increase by 1 pixel',edgeNote:'Move only the selected edge by 1 pixel; the opposite edge stays fixed.',
      keyboard:'Focus the photo editor: arrow keys move 1 pixel; Shift + arrow moves 10 pixels. Text and numeric inputs keep their normal keys.',
      editor:'Inspection-region photo editor',overlay:'Selected inspection-region editing area',photo:'Original inspection photo',
      noSelection:'Select a region to fine-tune it.',busy:'Regions cannot be adjusted while processing.',historical:'Historical revisions cannot be edited.',
      unknown:'Editing is locked until the original request status is confirmed.',reportDirty:'Review unsaved report edits first.',locked:'Editing is currently locked.',
      unavailable:'Fine-adjustment integration is not ready on this screen.',ready:'Adjustments use original-image pixel coordinates.',
      failed:'The adjustment was not applied. Check the selected region and editing state.',applied:'Adjustment applied. Use the existing buttons to save and confirm.'}
  };

  function mount() {
    const overlay = document.getElementById('overlay') || document.getElementById('canvas');
    const editor = document.querySelector('[data-mnc-roi-editor]') || overlay?.closest('.overview,.roi-viewer,.canvas,.roi-workspace');
    if (!editor || document.getElementById('mncROIFineControls')) return;
    const photo = document.getElementById('photo') || editor.querySelector('img');
    const panel = document.createElement('section'); panel.id = 'mncROIFineControls'; panel.className = 'mnc-fine';
    const heading = document.createElement('h3'); heading.id = 'mncFineTitle';
    const unit = document.createElement('span'); unit.className = 'mnc-fine-unit';
    const header = document.createElement('div'); header.className = 'mnc-fine-heading'; header.append(heading,unit);
    const mode = document.createElement('div'); mode.className = 'mnc-fine-modes'; mode.setAttribute('role','group');
    const moveTab = document.createElement('button'),sizeTab = document.createElement('button');
    for(const tab of [moveTab,sizeTab]) { tab.type='button'; tab.className='mnc-fine-mode'; }
    mode.append(moveTab,sizeTab);
    const fields = document.createElement('div'); fields.className='mnc-fine-fields';
    const movePanel = document.createElement('div'); movePanel.className='mnc-fine-movement'; movePanel.id='mncFineMovePanel';
    const sizePanel = document.createElement('div'); sizePanel.className='mnc-fine-edges'; sizePanel.id='mncFineSizePanel'; sizePanel.hidden=true;
    const edgeNote = document.createElement('p'); edgeNote.className='mnc-fine-help';
    const instructions = document.createElement('p'); instructions.id='mncFineKeyboardInstructions'; instructions.className='mnc-fine-help';
    const status = document.createElement('p'); status.className='mnc-fine-status'; status.setAttribute('role','status'); status.setAttribute('aria-live','polite');
    const labels = [], buttons = [], outputs = new Map();
    const setText=(node,value)=>{if(node.textContent!==value)node.textContent=value;};
    const setAttr=(node,name,value)=>{if(node.getAttribute(name)!==value)node.setAttribute(name,value);};
    let activeMode='move', lastAction='', scheduled=false, geometrySignature='';
    const activePointers=new Set();
    const locale=()=>{const lang=document.body.dataset.mncDisplayLang||document.documentElement.dataset.mncDisplayLang||document.getElementById('lang')?.value;return ['ko','vi','en'].includes(lang)?lang:'ko';};
    const text=()=>words[locale()];
    const label=(node,key)=>{labels.push({node,key});return node;};
    const button=(symbol,request,labelKey)=>{
      const node=document.createElement('button');node.type='button';node.textContent=symbol;node.className='mnc-fine-step';
      node.addEventListener('click',()=>adjust(request));buttons.push({node,labelKey,request});return node;
    };
    for(const [field,short] of [['x','X'],['y','Y'],['width','W'],['height','H']]) {
      const row=document.createElement('div');row.className='mnc-fine-field';
      const title=document.createElement('span');title.className='mnc-fine-field-name';title.textContent=short;
      const value=document.createElement('output');value.className='mnc-fine-value';value.textContent='—';outputs.set(field,value);
      const minus=button('−',{kind:'field',field,delta:-1},'decrease'),plus=button('+',{kind:'field',field,delta:1},'increase');
      row.append(title,minus,value,plus);fields.append(row);
    }
    for(const [direction,symbol] of [['up','↑'],['left','←'],['down','↓'],['right','→']]) {
      const node=button(symbol,{kind:'move',direction,delta:1},direction);node.dataset.direction=direction;movePanel.append(node);
    }
    for(const [edge,key,negative,positive] of [['left','leftEdge','←','→'],['right','rightEdge','←','→'],['top','topEdge','↑','↓'],['bottom','bottomEdge','↑','↓']]) {
      const row=document.createElement('div');row.className='mnc-fine-edge';
      const title=label(document.createElement('span'),key);
      row.append(title,button(negative,{kind:'edge',edge,delta:-1},key),button(positive,{kind:'edge',edge,delta:1},key));sizePanel.append(row);
    }
    panel.append(header,mode,fields,movePanel,sizePanel,edgeNote,instructions,status);panel.setAttribute('aria-labelledby',heading.id);
    (editor.parentElement.querySelector('.numeric') || editor).after(panel);
    const addDescription=node=>{if(!node)return;const old=node.getAttribute('aria-describedby')||'';node.setAttribute('aria-describedby',[...new Set((old+' '+instructions.id).trim().split(/\s+/))].join(' '));};
    for(const node of [editor,overlay,photo]) {if(!node)continue;if(!node.hasAttribute('tabindex'))node.tabIndex=0;addDescription(node);}
    if(!editor.hasAttribute('role'))editor.setAttribute('role','group');
    if(overlay&&!overlay.hasAttribute('role'))overlay.setAttribute('role','img');
    if(photo&&!photo.hasAttribute('role'))photo.setAttribute('role','img');

    function read() {
      if(typeof window.mncGetSelectedROIGeometry!=='function'||typeof window.mncFineAdjustROI!=='function')return {locked:true,reason:'unavailable'};
      try {
        const value=window.mncGetSelectedROIGeometry();
        if(value===null)return {locked:true,reason:'noSelection'};
        if(!value||typeof value!=='object')return {locked:true,reason:'unavailable'};
        if(value.locked===true)return {...value,reason:value.reason||'locked'};
        const keys=['x','y','width','height','imageWidth','imageHeight'];
        if(!keys.every(k=>Number.isSafeInteger(value[k]))||value.x<0||value.y<0||value.width<1||value.height<1||
          value.x+value.width>value.imageWidth||value.y+value.height>value.imageHeight)return {locked:true,reason:'unavailable'};
        // An explicit lock boolean is required; missing protection is never treated as editable.
        if(value.locked!==false)return {locked:true,reason:'locked'};
        return value;
      } catch {return {locked:true,reason:'unavailable'};}
    }
    function choose(modeName) {activeMode=modeName;movePanel.hidden=modeName!=='move';sizePanel.hidden=modeName!=='size';edgeNote.hidden=modeName!=='size';refresh();}
    moveTab.addEventListener('click',()=>choose('move'));sizeTab.addEventListener('click',()=>choose('size'));
    function refresh() {
      const w=text(),value=read();
      setText(heading,w.title);setText(unit,w.unit);setText(moveTab,w.move);setText(sizeTab,w.size);
      setAttr(mode,'aria-label',w.title);setAttr(moveTab,'aria-pressed',String(activeMode==='move'));setAttr(sizeTab,'aria-pressed',String(activeMode==='size'));
      setAttr(moveTab,'aria-controls',movePanel.id);setAttr(sizeTab,'aria-controls',sizePanel.id);
      setText(edgeNote,w.edgeNote);edgeNote.hidden=activeMode!=='size';setText(instructions,w.keyboard);
      setAttr(editor,'aria-label',w.editor);if(overlay)setAttr(overlay,'aria-label',w.overlay);if(photo)setAttr(photo,'aria-label',w.photo);
      for(const {node,key}of labels)setText(node,w[key]);
      for(const {node,labelKey,request}of buttons) {
        node.disabled=value.locked;
        let title=w[labelKey];
        if(request.kind==='field')title=w[request.field]+' · '+title;
        else if(request.kind==='edge')title+=' · '+(request.edge==='left'||request.edge==='right'?(request.delta<0?'←':'→'):(request.delta<0?'↑':'↓'))+' 1 px';
        else title+=' 1 px';
        setAttr(node,'aria-label',title);setAttr(node,'title',title);
      }
      for(const [key,node]of outputs) {setText(node,Number.isSafeInteger(value[key])?String(value[key]):'—');setAttr(node,'aria-label',w[key]);}
      const current=JSON.stringify(['x','y','width','height'].map(k=>value[k]));
      if(geometrySignature&&geometrySignature!==current&&lastAction==='failed')lastAction='';
      geometrySignature=current;
      setText(status,value.locked?(w[value.reason]||w.locked):(lastAction?w[lastAction]:w.ready));
    }
    function schedule() {if(scheduled)return;scheduled=true;requestAnimationFrame(()=>{scheduled=false;refresh();});}
    function adjust(request) {
      if(read().locked){lastAction='';refresh();return false;}
      let applied=false;try{applied=window.mncFineAdjustROI({...request})===true;}catch{applied=false;}
      lastAction=applied?'applied':'failed';
      // The original hook owns render/list/input synchronization. Read its current result afterwards.
      refresh();schedule();return applied;
    }
    editor.addEventListener('keydown',event=>{
      if(event.defaultPrevented||event.altKey||event.ctrlKey||event.metaKey||activePointers.size>0)return;
      const target=event.target,active=document.activeElement;
      if(!(target instanceof Element)||target.closest('input,textarea,select,button,a,[contenteditable]'))return;
      if(![editor,overlay,photo].includes(active))return;
      const direction={ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down'}[event.key];
      if(!direction||read().locked)return;
      event.preventDefault();adjust({kind:'move',direction,delta:event.shiftKey?10:1});
    });
    // Track actual pointer work only in this UI key handler. Never alter app lock
    // state or steal focus from original numeric/text editing.
    editor.addEventListener('pointerdown',event=>{
      if(event.target instanceof Element&&!event.target.closest('input,textarea,select,button,a,[contenteditable]'))activePointers.add(event.pointerId);
    },{capture:true,passive:true});
    window.addEventListener('pointerup',event=>activePointers.delete(event.pointerId),{capture:true,passive:true});
    window.addEventListener('pointercancel',event=>activePointers.delete(event.pointerId),{capture:true,passive:true});
    window.addEventListener('blur',()=>activePointers.clear());
    // Narrow observers only read existing editor output; our own panel is not observed.
    const observers=[];
    for(const node of [overlay,document.getElementById('regions')])if(node){const observer=new MutationObserver(schedule);observer.observe(node,{subtree:true,childList:true,attributes:true,attributeFilter:['class','x','y','width','height','viewBox','disabled','aria-selected']});observers.push(observer);}
    for(const id of ['x','y','w','h','regionName','history','bundleVersions','lang'])for(const event of ['input','change'])document.getElementById(id)?.addEventListener(event,schedule);
    const stateObserver=new MutationObserver(schedule);stateObserver.observe(document.body,{attributes:true,attributeFilter:['data-mnc-display-lang']});observers.push(stateObserver);
    window.addEventListener('mnc-display-language-change',schedule);window.addEventListener('mnc-roi-editor-state-change',schedule);
    window.addEventListener('mnc-roi-selection-change',()=>{lastAction='';schedule();});
    window.addEventListener('pagehide',()=>{for(const observer of observers)observer.disconnect();},{once:true});
    refresh();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
