// Optional operator display; all save/confirm/query authority remains in the app.
function productOperatorROI(a) {
  const svg=a.svg, ns='http://www.w3.org/2000/svg';
  const lex={ko:{draw:'영역 추가',move:'선택 · 이동',remove:'선택 영역 삭제',pixels:'원본 픽셀 · X / Y / 너비 / 높이',zoom:'확대',fit:'화면 맞춤',pending:'영역 수정 중 · 저장 후 다시 확정하세요.',invalid:'이미지 안의 정수 좌표와 양수 크기를 입력하세요.',full:'모델 검사는 원본 전체 영역 1개만 지원합니다. 편집한 부분 영역은 검사할 수 없습니다.'},vi:{draw:'Thêm vùng',move:'Chọn · Di chuyển',remove:'Xóa vùng đã chọn',pixels:'Pixel ảnh gốc · X / Y / Rộng / Cao',zoom:'Thu phóng',fit:'Vừa màn hình',pending:'Đang sửa vùng · Lưu và xác nhận lại.',invalid:'Nhập tọa độ nguyên trong ảnh và kích thước dương.',full:'Mô hình chỉ hỗ trợ một vùng toàn ảnh gốc. Không thể kiểm tra vùng con đã chỉnh sửa.'}};
  lex.en={draw:'Add region',move:'Select · Move',remove:'Delete selected region',pixels:'Original pixels · X / Y / Width / Height',zoom:'Zoom',fit:'Fit to screen',pending:'Editing regions · Save and confirm again.',invalid:'Enter integer coordinates and a positive size inside the image.',full:'This model supports one full original-image region only. Edited subregions cannot be inspected.'};
  const tr=k=>(lex[a.language()]||lex.ko)[k];
  let tool='move', gesture=null, zoom=1;
  const bar=document.createElement('div');bar.className='por-tools';bar.setAttribute('role','toolbar');
  function button(key,fn){const b=document.createElement('button');b.type='button';b.onclick=fn;bar.append(b);return b;}
  const draw=button('draw',()=>{tool='draw';if(a.tool)a.tool('draw');refresh();});
  const move=button('move',()=>{tool='move';if(a.tool)a.tool('move');refresh();});
  const remove=button('remove',()=>{if(!a.locked()&&a.box()){a.remove();refresh();}});
  const label=document.createElement('label'),slider=document.createElement('input');slider.type='range';slider.min='100';slider.max='300';slider.step='25';slider.value='100';label.append(slider);bar.append(label);
  const fit=button('fit',()=>{slider.value='100';applyZoom();});
  const note=document.createElement('p');note.className='por-note';note.setAttribute('role','status');
  const viewer=a.viewer;viewer.classList.add('por-viewer');viewer.parentNode.insertBefore(bar,viewer);viewer.insertAdjacentElement('afterend',note);
  const stage=a.stage;stage.classList.add('por-stage');
  function applyZoom(){zoom=Number(slider.value)/100;stage.style.width=(zoom*100)+'%';stage.style.maxWidth='none';refresh();}
  slider.oninput=applyZoom;
  const handles=document.createElementNS(ns,'g');handles.setAttribute('class','por-handles');svg.append(handles);
  function local(e){const p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;const matrix=svg.getScreenCTM();if(!matrix)return null;const v=p.matrixTransform(matrix.inverse()),s=a.size();return [Math.round(Math.max(0,Math.min(s[0],v.x))),Math.round(Math.max(0,Math.min(s[1],v.y)))];}
  function refresh(){
    draw.textContent=tr('draw');move.textContent=tr('move');remove.textContent=tr('remove');fit.textContent=tr('fit');slider.setAttribute('aria-label',tr('zoom'));label.setAttribute('aria-label',tr('zoom'));
    draw.setAttribute('aria-pressed',String(tool==='draw'));move.setAttribute('aria-pressed',String(tool==='move'));
    for(const b of [draw,move,remove])b.disabled=a.locked()||!a.ready();remove.disabled=remove.disabled||!a.box();
    note.textContent=a.fullframe?tr('full'):'';note.hidden=!a.fullframe;
    handles.replaceChildren();const b=a.box();if(!b||!a.ready())return;
    const matrix=svg.getScreenCTM(),unit=matrix?1/Math.max(.001,Math.hypot(matrix.a,matrix.b)):1;
    for(const [name,x,y] of [['nw',b[0],b[1]],['ne',b[2],b[1]],['sw',b[0],b[3]],['se',b[2],b[3]],['w',b[0],(b[1]+b[3])/2],['e',b[2],(b[1]+b[3])/2],['n',(b[0]+b[2])/2,b[1]],['s',(b[0]+b[2])/2,b[3]]]){
      const h=document.createElementNS(ns,'rect');for(const[k,v]of Object.entries({x:x-14*unit,y:y-14*unit,width:28*unit,height:28*unit,'data-por-corner':name,rx:3*unit}))h.setAttribute(k,v);handles.append(h);
    }
  }
  function eat(e){e.preventDefault();e.stopImmediatePropagation();}
  svg.addEventListener('pointerdown',e=>{
    if(!a.ready()||a.owns&&!a.owns()||e.isPrimary===false||e.button!==0||gesture)return;
    if(a.locked()){eat(e);return;}
    const p=local(e);if(!p)return;const corner=e.target.getAttribute('data-por-corner'),old=a.box();
    const hit=old&&p[0]>=old[0]&&p[0]<=old[2]&&p[1]>=old[1]&&p[1]<=old[3];
    if(tool==='move'&&!corner&&!hit){if(a.selectAt(p)){refresh();}eat(e);return;}
    gesture={id:e.pointerId,start:p,old:old?old.slice():null,kind:corner||(tool==='draw'?'draw':'move'),selectionKey:a.selectionKey?a.selectionKey():null,changed:false};
    svg.setPointerCapture(e.pointerId);eat(e);
  },true);
  svg.addEventListener('pointermove',e=>{
    if(!gesture||gesture.id!==e.pointerId)return;
    if(!a.ready()||a.locked()||(a.selectionKey&&a.selectionKey()!==gesture.selectionKey)){
      const id=gesture.id;gesture=null;if(svg.hasPointerCapture(id))svg.releasePointerCapture(id);eat(e);a.repaint();refresh();return;
    }
    eat(e);const p=local(e);if(!p)return;
    const g=gesture,s=a.size(),next=productOperatorGeometry(g,p,s);
    if(next&&(!a.box()||next.some((n,i)=>n!==a.box()[i]))){
      const fresh=g.kind==='draw'&&!g.changed,beforeKey=a.selectionKey?a.selectionKey():null;
      a.set(next,fresh);
      const applied=a.box(),afterKey=a.selectionKey?a.selectionKey():null;
      const accepted=applied&&applied.every((n,i)=>n===next[i])&&(!a.selectionKey||(fresh?afterKey!==null&&afterKey!==beforeKey:afterKey===beforeKey));
      if(!accepted){const id=g.id;gesture=null;if(svg.hasPointerCapture(id))svg.releasePointerCapture(id);a.repaint();refresh();return;}
      if(fresh&&a.selectionKey)g.selectionKey=afterKey;
      g.changed=true;refresh();
    }
  },true);
  function finish(e){if(!gesture||gesture.id!==e.pointerId)return;gesture=null;if(svg.hasPointerCapture(e.pointerId))svg.releasePointerCapture(e.pointerId);eat(e);a.repaint();refresh();}
  svg.addEventListener('pointerup',finish,true);svg.addEventListener('pointercancel',finish,true);svg.addEventListener('lostpointercapture',e=>{if(gesture?.id===e.pointerId){gesture=null;a.repaint();refresh();}});
  window.addEventListener('resize',refresh);a.subscribe(refresh);refresh();
  return {refresh,local};
}
function productOperatorGeometry(g,p,size){
  const [W,H]=size,[sx,sy]=g.start,o=g.old;
  if(g.kind==='draw'){const b=[Math.min(sx,p[0]),Math.min(sy,p[1]),Math.max(sx,p[0]),Math.max(sy,p[1])];return b[2]>b[0]&&b[3]>b[1]?b:null;}
  if(!o)return null;
  if(g.kind==='move'){const w=o[2]-o[0],h=o[3]-o[1],x=Math.max(0,Math.min(W-w,o[0]+p[0]-sx)),y=Math.max(0,Math.min(H-h,o[1]+p[1]-sy));return[x,y,x+w,y+h];}
  const b=o.slice();if(g.kind.includes('w'))b[0]=Math.min(o[2]-1,Math.max(0,p[0]));if(g.kind.includes('e'))b[2]=Math.max(o[0]+1,Math.min(W,p[0]));if(g.kind.includes('n'))b[1]=Math.min(o[3]-1,Math.max(0,p[1]));if(g.kind.includes('s'))b[3]=Math.max(o[1]+1,Math.min(H,p[1]));return b;
}
function productOperatorValid(b,s){return Array.isArray(b)&&b.length===4&&b.every(Number.isSafeInteger)&&b[0]>=0&&b[1]>=0&&b[2]>b[0]&&b[3]>b[1]&&b[2]<=s[0]&&b[3]<=s[1];}
