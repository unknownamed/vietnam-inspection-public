// Reuse the existing journal/reference mutation handlers, never auto-save/confirm.
const porManualListeners=[],porManualRender=render;
render=function(){porManualRender();for(const f of porManualListeners)f();};
const porManual=productOperatorROI({svg:$('canvas'),stage:$('canvas'),viewer:document.querySelector('.roi-viewer'),language:()=>lang,
 size:()=>state?[state.inspection.image_width,state.inspection.image_height]:[1,1],ready:()=>!!state,locked:()=>!!drag||typeof rrBusy!=='undefined'&&rrBusy,owns:()=>mode!=='defect',tool:k=>setMode(k==='draw'?'roi':'select'),
 box:()=>selection?.kind==='roi'&&current()?[current().x,current().y,current().x+current().width,current().y+current().height]:null,
 set:(b,fresh)=>{if(fresh||selection?.kind!=='roi'){if(regions.length>=32)return;const r={id:crypto.randomUUID(),label:'',x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1]};regions.push(r);selection={kind:'roi',id:r.id};activeROI=r.id;}else Object.assign(current(),{x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1]});markROI();},
 remove:()=>{$('delete').click();},selectAt:p=>{const r=[...regions].reverse().find(b=>p[0]>=b.x&&p[0]<=b.x+b.width&&p[1]>=b.y&&p[1]<=b.y+b.height);if(r){select('roi',r.id);return true;}return false;},repaint:()=>render(),subscribe:f=>porManualListeners.push(f),fullframe:true});
// ROI controls use the new capture handler; original defect tools remain intact.
// Existing manual listeners are suppressed only while an ROI gesture is owned.
$('drawROI').onclick=()=>{setMode('roi');document.querySelector('.por-tools button').click();};
$('selectTool').onclick=()=>{setMode('select');document.querySelectorAll('.por-tools button')[1].click();};
