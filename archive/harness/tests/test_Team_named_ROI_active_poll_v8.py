"""One source-pinned Node fake-DOM group; Root executes in its owned CPU Job.

No browser, service, database, real transport or model is used. The fake timer
advances explicitly; its one-second period is not a model/service time limit.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "mnc_harness/roi_inspection_static/Team-named-ROI-operator-v8.js"
SOURCE_SHA = "be2adc60618cecf2c5f3c98f706f71a88d20bc47a4bbb2d587d16b70bfcfaa75"
SOURCE_BYTES = 10402
NODE = Path("C:/Program Files/nodejs/node.exe")
NODE_SHA = "3602f2bb1a10f2cbab4c36886218a33c1ab3db87290e73b033c46c77147d0237"
NODE_BYTES = 92825416


HARNESS = r'''
const assert=require('node:assert/strict'),vm=require('node:vm');
let input='';process.stdin.setEncoding('utf8');process.stdin.on('data',x=>input+=x);
process.stdin.on('end',()=>run(JSON.parse(input)).catch(e=>{console.error(e.stack);process.exitCode=1;}));
const clone=x=>JSON.parse(JSON.stringify(x));
const settle=async()=>{for(let i=0;i<24;i++)await Promise.resolve();};
function fixture(source,first,{dirty=false}={}){
 const observers=[],windowListeners={};let timerCleared=false;
 class Element{
  constructor(tag=''){this.tagName=tag;this.children=[];this.listeners={};this.dataset={};this._disabled=false;this.hidden=false;this.value='';this.isConnected=true;this.textContent='';}
  get disabled(){return this._disabled;}
  set disabled(v){const changed=this._disabled!==v;this._disabled=v;if(changed)for(const o of observers)if(o.targets.has(this))queueMicrotask(()=>{if(!o.disconnected)o.callback([{target:this,attributeName:'disabled'}]);});}
  setAttribute(k,v){this[k]=v;}append(...xs){this.children.push(...xs);}
  addEventListener(k,f){(this.listeners[k]||=[]).push(f);}
  removeEventListener(k,f){this.listeners[k]=(this.listeners[k]||[]).filter(x=>x!==f);}
  querySelector(s){return s==='nav'?nav:null;}click(){if(this.onclick)return this.onclick();}
 }
 const nav=new Element('nav'),main=new Element('main'),elements={};main.dataset.photo='00000000-0000-4000-8000-bd7662a5eeb4';
 for(const id of ['lang','save','confirm','x','y','w','h','regionName'])elements[id]=new Element();
 elements.lang.value='ko';elements.save.disabled=!dirty;elements.confirm.disabled=dirty;
 let panel;nav.after=x=>{panel=x;};const calls=[],timers=[],storage=new Map();let reloads=0;
 let state=clone(first),onState=null,onBegin=null,onCancel=null;
 const document={querySelector:s=>s==='main[data-photo]'?main:null,getElementById:id=>elements[id]||null,
  createElement:t=>new Element(t),head:new Element('head'),body:new Element('body')};
 const base='/api/Team-named-ROI-delegate-v1/'+main.dataset.photo+'/';
 const context={document,window:{addEventListener(k,f){(windowListeners[k]||=[]).push(f);},removeEventListener(k,f){windowListeners[k]=(windowListeners[k]||[]).filter(x=>x!==f);}},
  sessionStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
  location:{reload:()=>reloads++},MutationObserver:class{constructor(f){this.callback=f;this.targets=new Set();this.disconnected=false;observers.push(this);}observe(target,opt){this.targets.add(target);this.options=opt;}disconnect(){this.disconnected=true;this.targets.clear();}},queueMicrotask,
  setInterval:(f,ms)=>{assert.equal(ms,1000);timers.push(f);return timers.length;},clearInterval:id=>{assert.equal(id,1);timerCleared=true;},
  fetch:async(url,opt)=>{
   assert.ok(url.startsWith(base),'only the fixed photo delegate path is allowed');
   const action=url.slice(base.length);assert.ok(['state','begin','cancel','inspect'].includes(action));
   const body=opt.body?JSON.parse(opt.body):null;calls.push({action,method:opt.method,body});
   assert.equal(opt.cache,'no-store');assert.equal(opt.method,action==='state'?'GET':'POST');
   let value;if(action==='state')value=onState?await onState():clone(state);
   else if(action==='begin'){assert.ok(onBegin,'unexpected begin');value=await onBegin(body);}
   else if(action==='cancel'){assert.ok(onCancel,'unexpected cancel');value=await onCancel(body);}
   else throw Error('No fixture branch may invoke an actual inspection');
   return {ok:true,json:async()=>clone(value)};
  }};
 vm.runInNewContext(source,context,{filename:'Team-named-ROI-operator-v8.js',timeout:1000});
 assert.equal(timers.length,1);assert.ok(panel);assert.equal(panel.children.length,4);
 return {calls,tick:()=>{if(!timerCleared)timers[0]();},rawTick:()=>timers[0](),pagehide:()=>{for(const f of windowListeners.pagehide||[])f();},observers,timerCleared:()=>timerCleared,
  setReady:()=>{elements.save.disabled=true;elements.confirm.disabled=false;},setDirty:()=>{elements.save.disabled=false;elements.confirm.disabled=true;},
  repeatReady:()=>{for(const o of observers)if(!o.disconnected)o.callback([{target:elements.save,attributeName:'disabled'}]);},main,inspect:panel.children[0],cancel:panel.children[1],
  notice:panel.children[2],setState:x=>state=clone(x),onState:f=>onState=f,onBegin:f=>onBegin=f,onCancel:f=>onCancel=f,reloads:()=>reloads};
}
const PHOTO='00000000-0000-4000-8000-bd7662a5eeb4';
const idle=()=>({inspection_id:PHOTO,active:null,query_eligible:true,another_photo_active:false,
 begin_binding:{expected_bundle_revision:2,expected_context_sha256:'fixture-context',expected_bundle_digest:'fixture-bundle',expected_confirmation_sha256:'fixture-confirmation'}});
const control={token:'synthetic-memory-only-token',inspection_id:PHOTO,revision:2,session_id:'00000000-0000-4000-8000-b454f82c5857'};
const active=state=>({...idle(),query_eligible:false,active:{...control,state,closure_verified:false}});
async function run({source}){
 // Initial state remains required. Idle and language-rendered timers add no GET.
 const a=fixture(source,idle());await settle();assert.deepEqual(a.calls.map(x=>x.action),['state']);
 for(let i=0;i<5;i++){a.tick();await settle();}assert.equal(a.calls.length,1);
 assert.equal(a.inspect.disabled,false);

 // An unfinished bundle is idle, not query-eligible. The exact local controls
 // becoming ready trigger one state refresh; unchanged ready notifications do not.
 const ready=idle(),unfinished={...idle(),query_eligible:false};
 const local=fixture(source,unfinished,{dirty:true});await settle();assert.equal(local.inspect.disabled,true);
 for(let i=0;i<3;i++){local.tick();await settle();}assert.equal(local.calls.length,1);
 local.setState(ready);local.setReady();await settle();assert.equal(local.calls.length,2);assert.equal(local.inspect.disabled,false);
 for(let i=0;i<3;i++){local.repeatReady();local.tick();await settle();}assert.equal(local.calls.length,2);
 // Exactly one latest pending refresh survives multiple local readiness changes
 // during a state GET; this is no unbounded request producer.
 let pendingReady;local.onState(()=>new Promise(resolve=>{pendingReady=resolve;}));
 local.setDirty();await settle();local.setReady();await settle();assert.equal(local.calls.length,3);
 for(let i=0;i<3;i++){local.setDirty();await settle();local.setReady();await settle();}assert.equal(local.calls.length,3);
 local.onState(()=>ready);pendingReady(unfinished);await settle();assert.equal(local.calls.length,4);assert.equal(local.inspect.disabled,false);

 // A request for another photo remains observable until that request closes.
 const other=fixture(source,{...idle(),query_eligible:false,another_photo_active:true});await settle();
 other.tick();await settle();assert.equal(other.calls.length,2);other.setState(idle());other.tick();await settle();
 assert.equal(other.calls.length,3);other.tick();await settle();assert.equal(other.calls.length,3);


 // An active timer is single-flight and continues until a real state closes it.
 const b=fixture(source,active('running'));await settle();let release;
 b.onState(()=>new Promise(resolve=>{release=resolve;}));b.tick();await settle();
 assert.equal(b.calls.length,2);assert.equal(typeof release,'function');b.tick();b.tick();await settle();assert.equal(b.calls.length,2);
 release(active('running'));await settle();
 b.onState(()=>({...idle(),last_closed:{state:'complete_original_retained_mapping_stale'}}));b.tick();await settle();assert.equal(b.calls.length,3);
 for(let i=0;i<3;i++){b.tick();await settle();}assert.equal(b.calls.length,3);assert.equal(b.cancel.disabled,true);

 // Manual begin refreshes current CAS instead of reusing the initial idle state.
 const c=fixture(source,idle());await settle();const fresh=idle();fresh.begin_binding={...fresh.begin_binding,expected_bundle_revision:7};
 let staleRelease;c.onState(()=>new Promise(resolve=>{staleRelease=resolve;}));
 c.setDirty();await settle();c.setReady();await settle();assert.equal(c.calls.length,2);
 c.onBegin(body=>{assert.deepEqual(body,fresh.begin_binding);return {state:'reused_verified_original_mapping',mapping_id:'synthetic-existing-map'};});
 const clicked=c.inspect.onclick();await settle();assert.equal(c.calls.length,2); // old flight cannot authorize begin
 c.onState(()=>fresh);staleRelease(idle());await clicked;await settle();
 assert.deepEqual(c.calls.map(x=>x.action),['state','state','state','begin','state']);assert.equal(c.reloads(),1);
 c.tick();await settle();assert.equal(c.calls.length,5);

 // Own cancel sends the exact captured control, explicitly refreshes, then keeps
 // periodic state checks until closure; a cancel acknowledgement alone is not closure.
 const d=fixture(source,active('running'));await settle();
 d.onCancel(body=>{assert.deepEqual(body,control);d.setState(active('cancel_requested'));return {state:'cancel_requested'};});
 await d.cancel.onclick();await settle();assert.deepEqual(d.calls.map(x=>x.action),['state','cancel','state']);assert.equal(d.cancel.disabled,false);
 d.tick();await settle();assert.equal(d.calls.length,4);assert.equal(d.notice.textContent,'취소 중 · 원 요청 종료를 확인합니다.');
 d.setState({...idle(),last_closed:{state:'cancelled_discard_closed'}});d.tick();await settle();assert.equal(d.calls.length,5);assert.equal(d.cancel.disabled,true);
 assert.equal(d.notice.textContent,'취소 완료 · 결과를 사용하지 않습니다.');
 for(let i=0;i<3;i++){d.tick();await settle();}assert.equal(d.calls.length,5);
 // pagehide clears its timer and disconnects the readiness observer. Even an
 // already queued timer callback and later DOM notifications cannot fetch.
 const hidden=fixture(source,active('running'));await settle();const beforeHide=hidden.calls.length;
 hidden.pagehide();assert.equal(hidden.timerCleared(),true);assert.ok(hidden.observers.every(o=>o.disconnected));
 hidden.setDirty();await settle();hidden.setReady();hidden.rawTick();hidden.repeatReady();await settle();assert.equal(hidden.calls.length,beforeHide);
 console.log(JSON.stringify({groups:1,cases:['idle_no_periodic_fetch','active_singleflight_until_closed','manual_begin_fresh_binding','own_cancel_explicit_refresh_and_closure','local_ready_singleflight_latest_pending','other_photo_until_closed','pagehide_stops_producer'],real_network:0,model_calls:0}));
}
'''


class TeamNamedROIActivePollV8(unittest.TestCase):
    def test_idle_active_manual_begin_and_own_cancel(self):
        original = SOURCE.read_bytes()
        self.assertEqual((len(original), hashlib.sha256(original).hexdigest()),
                         (SOURCE_BYTES, SOURCE_SHA))
        self.assertTrue(NODE.is_file(), "Root must provide the reviewed fixed Node runtime")
        self.assertEqual(NODE.stat().st_size, NODE_BYTES)
        with NODE.open("rb") as stream:
            node_sha = hashlib.file_digest(stream, "sha256").hexdigest()
        self.assertEqual(node_sha, NODE_SHA)
        # -e receives only this closed fake-DOM harness; the target JS arrives as
        # stdin data. No dynamic URL/command, disk fixture or external API exists.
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
            self.assertEqual(report["groups"], 1)
            self.assertEqual(len(report["cases"]), 7)
            self.assertEqual((report["real_network"], report["model_calls"]), (0, 0))
        finally:
            self.assertEqual(SOURCE.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
