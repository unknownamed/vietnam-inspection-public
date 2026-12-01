"""Actual optional navigation source in a closed Node fake DOM; Root runs it.

No real browser, server, transport, model, storage or action handler is invoked.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "mnc_harness/roi_inspection_static/Team-product-navigation-v1.js"
SOURCE_SHA = "aad4a8f05a256ce7f3fd89d615f5a3c0670e8918d612bb9c4421a5de24e5e198"
SOURCE_BYTES = 6117
NODE = Path("C:/Program Files/nodejs/node.exe")
NODE_SHA = "3602f2bb1a10f2cbab4c36886218a33c1ab3db87290e73b033c46c77147d0237"
NODE_BYTES = 92825416


HARNESS = r'''
const assert=require('node:assert/strict'),vm=require('node:vm');
let input='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>input+=x);
process.stdin.on('end',()=>{try{run(JSON.parse(input));}catch(error){console.error(error.stack);process.exitCode=1;}});
const PHOTO='00000000-0000-4000-8000-bd7662a5eeb4';
function fixture(source,{photo=PHOTO,path='/operator-multi-roi/'+PHOTO,missing=null,noMain=false,reportOpen=false,reportDisabled=false}={}){
 let focused=null,actions=0;const scrolls=[];
 class Element{
  constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.attributes={};this.listeners={};this.dataset={};this.hidden=false;this.disabled=false;this.textContent='';this.value='';this.id='';}
  append(...items){for(const item of items){item.parent=this;this.children.push(item);}}
  prepend(item){item.parent=this;this.children.unshift(item);}
  after(item){const position=this.parent.children.indexOf(this);item.parent=this.parent;this.parent.children.splice(position+1,0,item);}
  setAttribute(key,value){this.attributes[key]=String(value);}
  getAttribute(key){return this.attributes[key]??null;}
  hasAttribute(key){return Object.hasOwn(this.attributes,key);}
  addEventListener(event,callback){(this.listeners[event]||=[]).push(callback);}
  focus(){focused=this;}
  scrollIntoView(options){scrolls.push({target:this,options});}
  querySelector(selector){return selector==='header'?this.children.find(node=>node.tagName==='HEADER')||null:null;}
  click(){actions++;if(this.onclick)this.onclick();}
 }
 const main=new Element('main'),header=new Element('header'),head=new Element('head');main.dataset.photo=photo;main.append(header);
 const elements={};for(const id of ['lang','regionName','add','report','reportPanel']){
  if(id===missing)continue;const node=new Element(id==='regionName'?'input':id==='lang'?'select':id==='reportPanel'?'section':'button');node.id=id;elements[id]=node;main.append(node);
 }
 if(elements.lang)elements.lang.value='ko';
 if(elements.regionName)elements.regionName.value='Unsaved named ROI';
 if(elements.reportPanel){elements.reportPanel.hidden=!reportOpen;const draft=new Element('textarea');draft.value='Unsaved operator opinion';elements.reportPanel.append(draft);}
 if(elements.report){elements.report.disabled=reportDisabled;elements.report.onclick=()=>{throw Error('navigation must never activate existing report transport');};}
 const descendants=root=>[root,...root.children.flatMap(descendants)];
 const find=id=>[...descendants(main),...descendants(head)].find(node=>node.id===id)||null;
 const document={head,querySelector:selector=>selector==='main[data-photo]'&&!noMain?main:null,getElementById:find,createElement:tag=>new Element(tag)};
 const denied=()=>{throw Error('navigation has no transport/storage/process authority');};
 const location=Object.freeze({pathname:path});
 const context={document,location,fetch:denied,XMLHttpRequest:denied,WebSocket:denied,
  localStorage:new Proxy({},{get:denied,set:denied}),sessionStorage:new Proxy({},{get:denied,set:denied}),
  setTimeout:denied,setInterval:denied,window:{open:denied,location}};
 const install=()=>vm.runInNewContext(source,context,{filename:'Team-product-navigation-v1.js',timeout:1000});
 install();
 return {find,elements,main,head,install,focused:()=>focused,actions:()=>actions,scrolls,
  emit:(id,event='click')=>{const node=find(id);assert.ok(node,'missing control '+id);for(const callback of node.listeners[event]||[])callback({target:node});},
  text:()=>descendants(main).map(node=>node.textContent).join('\n')};
}
function run({source}){
 const cases=[];
 const a=fixture(source);assert.ok(a.find('TeamProductNavigationV1'));
 assert.equal(a.find('TeamProductNavigationReturn').hidden,true);
 a.emit('TeamProductNavigationBack');assert.equal(a.find('TeamProductNavigationReturn').hidden,false);
 assert.equal(a.focused(),a.find('TeamProductNavigationWarning'));assert.equal(a.find('TeamProductNavigationBack').getAttribute('aria-expanded'),'true');
 const open=a.find('TeamProductNavigationOpen');assert.equal(open.href,'/photo-registration');assert.equal(open.target,'_blank');
 assert.equal(open.rel,'noopener noreferrer');assert.equal((open.listeners.click||[]).length,0);
 assert.ok(a.find('TeamProductNavigationWarning').textContent.includes('현재 사진'));
 assert.equal(a.elements.regionName.value,'Unsaved named ROI');assert.equal(a.elements.reportPanel.children[0].value,'Unsaved operator opinion');
 a.emit('TeamProductNavigationStay');assert.equal(a.find('TeamProductNavigationReturn').hidden,true);
 assert.equal(a.find('TeamProductNavigationBack').getAttribute('aria-expanded'),'false');assert.equal(a.focused(),a.find('TeamProductNavigationBack'));
 a.emit('TeamProductNavigationEdit');assert.equal(a.focused(),a.elements.regionName);assert.equal(a.actions(),0);
 a.elements.regionName.disabled=true;a.emit('TeamProductNavigationEdit');assert.equal(a.focused(),a.elements.add);assert.equal(a.actions(),0);
 a.elements.lang.value='vi';a.emit('lang','change');assert.match(open.textContent,/thẻ mới/);
 assert.equal(a.elements.regionName.value,'Unsaved named ROI');assert.equal(a.elements.reportPanel.children[0].value,'Unsaved operator opinion');
 const childCount=a.main.children.length,styles=a.head.children.length;a.install();assert.equal(a.main.children.length,childCount);assert.equal(a.head.children.length,styles);
 assert.equal(a.text().includes(PHOTO),false);cases.push('explicit_new_tab_return_preserves_drafts_language_and_duplicate_install');

 const visible=fixture(source,{reportOpen:true});visible.emit('TeamProductNavigationReport');
 assert.equal(visible.focused(),visible.elements.reportPanel);assert.equal(visible.elements.reportPanel.getAttribute('tabindex'),'-1');
 assert.equal(visible.elements.reportPanel.children[0].value,'Unsaved operator opinion');assert.equal(visible.actions(),0);
 cases.push('visible_report_focus_only_preserves_operator_text');

 const ready=fixture(source);ready.emit('TeamProductNavigationReport');assert.equal(ready.focused(),ready.elements.report);
 assert.equal(ready.actions(),0);assert.ok(ready.find('TeamProductNavigationStatus').textContent.length>0);
 cases.push('closed_report_focuses_existing_button_without_activating_it');

 const blocked=fixture(source,{reportDisabled:true});blocked.emit('TeamProductNavigationReport');
 assert.equal(blocked.focused(),blocked.find('TeamProductNavigationStatus'));assert.equal(blocked.actions(),0);
 assert.equal(blocked.elements.report.disabled,true);cases.push('unavailable_report_stays_blocked_and_explains_existing_action');

 for(const [name,options] of [['invalid_photo',{photo:'not-a-canonical-photo'}],['wrong_photo_path',{path:'/operator-multi-roi/00000000-0000-4000-8000-b454f82c5857'}],['missing_native_controls',{missing:'reportPanel'}],['other_product_or_registration_page',{noMain:true}]]){
  const inactive=fixture(source,options);assert.equal(inactive.find('TeamProductNavigationV1'),null);assert.equal(inactive.head.children.length,0);
  assert.equal(inactive.actions(),0);cases.push(name+'_is_noop');
 }
 assert.equal(cases.length,8);console.log(JSON.stringify({groups:1,fixtures:8,cases,real_network:0,model_calls:0,original_action_clicks:0}));
}
'''


class TeamProductNavigationV1(unittest.TestCase):
    def test_existing_named_photo_navigation_preserves_drafts_and_actions(self):
        original = SOURCE.read_bytes()
        self.assertEqual((len(original), hashlib.sha256(original).hexdigest()),
                         (SOURCE_BYTES, SOURCE_SHA))
        self.assertTrue(NODE.is_file(), "Root must provide the reviewed fixed Node runtime")
        self.assertEqual(NODE.stat().st_size, NODE_BYTES)
        with NODE.open("rb") as stream:
            node_sha = hashlib.file_digest(stream, "sha256").hexdigest()
        self.assertEqual(node_sha, NODE_SHA)
        try:
            completed = subprocess.run(
                [str(NODE), "-e", HARNESS],
                input=json.dumps({"source": original.decode("utf-8")}, ensure_ascii=False),
                text=True, encoding="utf-8", capture_output=True, check=False,
                cwd=ROOT, timeout=30,
                env={"SYSTEMROOT": os.environ.get("SYSTEMROOT", "C:/Windows"),
                     "PATH": str(NODE.parent), "NODE_NO_WARNINGS": "1"},
                creationflags=0x08000000 if os.name == "nt" else 0)
            self.assertEqual(completed.returncode, 0, completed.stderr[:5000])
            self.assertLessEqual(len(completed.stdout), 4096)
            report = json.loads(completed.stdout)
            self.assertEqual((report["groups"], report["fixtures"], len(report["cases"])), (1, 8, 8))
            self.assertEqual((report["real_network"], report["model_calls"], report["original_action_clicks"]), (0, 0, 0))
        finally:
            self.assertEqual(SOURCE.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
