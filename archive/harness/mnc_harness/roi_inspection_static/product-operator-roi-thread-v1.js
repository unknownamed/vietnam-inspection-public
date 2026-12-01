// Inserted inside the exact frozen Thread v3 closure, after its initialization.
const porBaseRender=render;
const porListeners=[];
render=function(){porBaseRender();for(const id of ['x','y','w','h']){if(!draft)$(id).value='';$(id).disabled=!state||busy;}for(const f of porListeners)f();};
for(const id of ['x','y','w','h']){
  $(id).oninput=()=>{if(!state||busy)return;generation++;dirty=true;clearResult();$('inspect').disabled=true;$('confirm').disabled=true;$('save').disabled=true;$('status').textContent=text('draft');};
  $(id).onchange=()=>{if(!state||busy)return;const x=Number($('x').value),y=Number($('y').value),w=Number($('w').value),h=Number($('h').value),b=[x,y,x+w,y+h];if(['x','y','w','h'].some(k=>$(k).value.trim()==='')||!productOperatorValid(b,[2448,2048])){$('error').textContent=$('lang').value==='vi'?'Nhập tọa độ nguyên trong ảnh và kích thước dương.':'이미지 안의 정수 좌표와 양수 크기를 입력하세요.';return;}draft=b;$('error').textContent='';invalidate();};
}
const porThread=productOperatorROI({svg:$('overlay'),stage:document.querySelector('.canvas'),viewer:(()=>{const v=document.createElement('div'),c=document.querySelector('.canvas');c.parentNode.insertBefore(v,c);v.append(c);return v;})(),
  language:()=>$('lang').value,size:()=>[2448,2048],ready:()=>!!state,locked:()=>busy,
  box:()=>draft,set:b=>{draft=b;invalidate();},remove:()=>safe(async()=>{
    if(!state||busy)return;const id=state.inspection_id;generation++;busy=true;clearResult();render();
    try{const value=await request(base()+'/operator-roi','DELETE',{expected_revision:state.revision,actor:$('actor').value});if(state?.inspection_id===id){state=value;draft=null;dirty=false;clearResult();render();await history();await loadRecent();}}
    finally{busy=false;render();}
  })(),selectAt:()=>false,repaint:()=>render(),subscribe:f=>porListeners.push(f),fullframe:false});
// Capture intercepts the frozen property handlers before they can mutate twice.
for(const name of ['onpointerdown','onpointermove','onpointerup','onpointercancel'])$('overlay')[name]=null;
for(const id of ['x','y','w','h'])$(id).setAttribute('aria-label',id.toUpperCase()+' · px');
