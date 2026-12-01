/* Prepared fake DOM only. Root must run with the reviewed fixed Node in its Job. */
'use strict';
const assert = require('node:assert/strict'), vm = require('node:vm');
const clone = x => JSON.parse(JSON.stringify(x));
const settle = async () => { for (let n = 0; n < 40; n++) await Promise.resolve(); };
const PHOTO = '00000000-0000-4000-8000-bd7662a5eeb4', MAP = '00000000-0000-4000-8000-b454f82c5857';
const REGION = '00000000-0000-4000-8000-f1d11edf5c5c';
function record() { return {actor: '작업자 / Người vận hành', approved_procedure_reference: '기능 검증용 절차명',
  physical_check: 'not_performed', observation: 'color_difference_mark', recorded_UTC: '2026-10-19T00:00:00+00:00'}; }
function data(revision = 1, entries = {}) { return {mapping: {mapping_id: MAP, photo_id: PHOTO, bundle_revision: 2,
  regions: [{region_id: REGION, number: 1, name: '검토 부위'}]}, operator_report: {revision, mapping_id: MAP, regions: {[REGION]: {observations: '원 의견'}}},
  operator_report_history: [revision], latest_report_revision: revision, current: true, context_sha256: 'a'.repeat(64), bundle_revision: 2,
  evidence: Object.keys(entries).length ? {mapping_id: MAP, report_revision: revision, entries} : null,
  evidence_digest: Object.keys(entries).length ? 'b'.repeat(64) : null, r02: null, r02_digest: null, r02_eligible_components: {[REGION]:[1]}, html: '<p>saved-only-' + revision + '</p>'}; }

function fixture(source, initial) {
  const observers = [], windowListeners = {}, all = [], calls = [];
  class Element {
    constructor(tag = '') { this.tagName = tag; this.children = []; this.listeners = {}; this.parentNode = null;
      this.dataset = {}; this.disabled = false; this.hidden = false; this.value = ''; this.textContent = ''; this.innerHTML = ''; all.push(this); }
    append(...values) { for (const x of values) { this.children.push(x); if (typeof x === 'object') x.parentNode = this; } }
    after(...values) { const at = this.parentNode.children.indexOf(this); this.parentNode.children.splice(at + 1, 0, ...values);
      for (const x of values) x.parentNode = this.parentNode; }
    replaceChildren(...values) { this.children = []; this.append(...values); }
    setAttribute(key, value) { this[key] = value; }
    addEventListener(type, handler, capture = false) { (this.listeners[type] ||= []).push({handler, capture}); }
    contains(target) { for (let x = target; x; x = x.parentNode) if (x === this) return true; return false; }
    descendants() { return this.children.filter(x => typeof x === 'object').flatMap(x => [x, ...x.descendants()]); }
    querySelectorAll(selector) { return selector === 'textarea[data-region][data-field]' ?
      this.descendants().filter(x => x.tagName === 'textarea' && x.dataset.region && x.dataset.field) : []; }
    querySelector(selector) { return selector === 'textarea[disabled]' ? this.descendants().find(x => x.tagName === 'textarea' && x.disabled) || null : null; }
    async emit(type) {
      let stop = false;
      const event = {preventDefault() {}, stopImmediatePropagation() { stop = true; }};
      if (type === 'click' && this.disabled) return;
      for (const x of this.listeners[type] || []) if (x.capture) { await x.handler(event); if (stop) return; }
      if (typeof this['on' + type] === 'function') await this['on' + type](event);
      for (const x of this.listeners[type] || []) if (!x.capture) { await x.handler(event); if (stop) return; }
    }
  }
  const main = new Element('main'); main.dataset.photo = PHOTO;
  const elements = {};
  for (const id of ['reportPanel', 'reportNotes', 'saveReport', 'report', 'print', 'lang', 'history', 'reportVersions',
    'reportScope', 'bundleVersions', 'regions', 'overlay', 'x', 'y', 'w', 'h', 'regionName']) { elements[id] = new Element(); elements[id].id = id; }
  elements.reportPanel.append(elements.reportNotes, elements.reportScope, elements.saveReport, elements.print);
  elements.lang.value = 'ko'; elements.history.value = MAP; elements.reportVersions.value = String(initial.operator_report.revision);
  elements.bundleVersions.value = '2'; elements.reportScope.textContent = '현재 차수 · ROI v2 · R' + initial.operator_report.revision + ' · 전체사진';
  const note = new Element('textarea'); note.dataset = {region: REGION, field: 'observations'}; note.value = '원 의견'; elements.reportNotes.append(note);
  let server = clone(initial), puts = null, reads = null, reportReloads = 0, oldWrites = 0, timers = 0, swallowReload = false;
  elements.saveReport.onclick = () => { oldWrites++; throw Error('original note PUT must not be used'); };
  const notify = target => { for (const o of observers) if (!o.disconnected) o.callback([{target}]); };
  elements.report.onclick = async () => {
    reportReloads++; if (swallowReload) return; // Real original act() swallows read failures.
    elements.reportVersions.value = String(server.operator_report.revision);
    note.value = server.operator_report.regions[REGION]?.observations || '';
    elements.reportScope.textContent = '현재 차수 · ROI v2 · R' + server.operator_report.revision + ' · 전체사진';
    notify(elements.reportScope);
  };
  const document = {querySelector: s => s === 'main[data-photo]' ? main : null,
    getElementById: id => elements[id] || all.find(x => x.id === id) || null,
    createElement: tag => new Element(tag), head: new Element('head')};
  const context = {document, window: {addEventListener(type, handler) { (windowListeners[type] ||= []).push(handler); }},
    queueMicrotask, URLSearchParams, MutationObserver: class {constructor(f) { this.callback = f; observers.push(this); }
      observe() {} disconnect() { this.disconnected = true; }},
    setInterval() { timers++; throw Error('no periodic producer'); },
    fetch: async (path, options) => {
      const prefix = '/api/operator-multi-roi/' + PHOTO;
      assert.ok(path.startsWith(prefix + '/r01-report/' + MAP) || path === prefix + '/report/' + MAP, 'fixed report endpoints only');
      assert.equal(options.cache, 'no-store');
      const method = options.method || 'GET'; assert.ok(['GET', 'PUT'].includes(method));
      calls.push({method, path, body: options.body ? JSON.parse(options.body) : null});
      if (method === 'PUT') { assert.ok(path === prefix + '/r01-report/' + MAP); assert.ok(puts, 'unexpected automatic save'); const value = await puts(JSON.parse(options.body));
        return {ok: true, json: async () => clone(value)}; }
      const value = reads ? await reads(path) : clone(server); return {ok: true, json: async () => clone(value)};
    }};
  vm.runInNewContext(source, context, {filename: 'operator-r01-r02-report-v2.js', timeout: 1000});
  const editor = () => document.getElementById('operatorR01EditorV1');
  const controls = () => { const nodes = editor().descendants(); return {include: nodes.find(x => x.tagName === 'input' && x.type === 'checkbox'),
    role: nodes.find(x => x.tagName === 'select'), status: nodes.filter(x => x.tagName === 'select')[1],
    procedure: nodes.find(x => x.tagName === 'input' && x.maxLength === 240),
    actor: nodes.find(x => x.tagName === 'input' && x.maxLength === 80)}; };
  return {elements, calls, observers, notify, editor, controls, all, timers: () => timers, oldWrites: () => oldWrites,
    saved: () => document.getElementById('operatorR01SavedV1'), setServer: x => { server = clone(x); }, onRead: f => { reads = f; },
    onPut: f => { puts = f; }, reportReloads: () => reportReloads, swallowReload: value => { swallowReload = value; },
    note, status: () => document.getElementById('operatorR01StatusV1').textContent,
    reloadButton: () => document.getElementById('operatorR01StatusV1').parentNode.children.find(x => x.tagName === 'button'),
    pagehide: () => { for (const f of windowListeners.pagehide || []) f(); }};
}


function r02Controls(f) {
  const field=f.editor().descendants().filter(n=>n.tagName==='fieldset')[1];
  const n=field.descendants(),checks=n.filter(x=>x.tagName==='input'&&x.type==='checkbox');
  return {field,include:checks[0],candidate:checks[1],known:checks[2],
    role:n.find(x=>x.tagName==='select'),observation:n.find(x=>x.tagName==='textarea'),
    actor:n.find(x=>x.tagName==='input'&&x.maxLength===80),contact:n.find(x=>x.tagName==='input'&&x.maxLength===160)};
}
async function author(f) {
  let c=r02Controls(f);c.include.checked=true;await c.include.emit('change');c=r02Controls(f);
  c.role.value='operator_observation';await c.role.emit('change');
  c.observation.value='같은 검출 부위의 선 모양 자국';await c.observation.emit('input');
  c.actor.value='작업자 / Người vận hành';await c.actor.emit('input');
  c.candidate.checked=true;await c.candidate.emit('change');
}
function saved(revision=2) {
  const v=data(revision);v.r02_digest='c'.repeat(64);v.r02={mapping_id:MAP,report_revision:revision,
    entries:{[REGION+':1']:{region_id:REGION,context_role:'operator_observation',origin_report_revision:revision,
      included_in_report_revision:revision,record:{observation:'같은 검출 부위의 선 모양 자국',
        actor:'작업자 / Người vận hành',observation_kind:'scratch_or_abrasion_surface_mark',include_literature_candidate:true,
        actual_contact_object_identified:false,contact_object:null,qualified_component:{component_number:1}}}}};
  return v;
}
async function run({source}) {
  const entry=fixture(source,data());entry.onRead(async()=>{throw Error('initial fake read denied');});
  await settle();assert.equal(entry.calls.length,1);assert.ok(entry.reloadButton().textContent.trim());
  assert.equal(entry.reloadButton().disabled,false);assert.equal(entry.elements.saveReport.disabled,true);
  entry.onRead(async()=>data());await entry.reloadButton().emit('click');await settle();
  assert.equal(entry.calls.length,2);assert.equal(entry.calls.filter(c=>c.method==='PUT').length,0);
  assert.equal(entry.elements.saveReport.disabled,false);assert.equal(entry.elements.print.disabled,false);
  const a=fixture(source,data());await settle();assert.equal(a.calls.length,1);assert.equal(a.timers(),0);
  for(let n=0;n<8;n++)a.notify(a.editor());await settle();assert.equal(a.calls.length,1);
  assert.equal(a.reloadButton().disabled,false);
  await author(a);assert.equal(a.elements.print.disabled,true);assert.equal(a.oldWrites(),0);
  a.elements.lang.value='vi';await a.elements.lang.emit('change');await settle();
  assert.equal(r02Controls(a).observation.value,'같은 검출 부위의 선 모양 자국');
  assert.equal(r02Controls(a).actor.value,'작업자 / Người vận hành');
  assert.equal(a.calls.filter(c=>c.method==='PUT').length,0);
  let body;
  a.onPut(async v=>{body=v;const next=saved();a.setServer(next);return next;});
  await a.elements.saveReport.emit('click');await settle();
  assert.equal(a.calls.filter(c=>c.method==='PUT').length,1);
  assert.equal(body.expected_r02_digest,null);assert.equal(body.expected_report_revision,1);
  assert.equal(body.r02_updates[REGION][0].declaration.component_number,1);
  assert.equal(body.r02_updates[REGION][0].declaration.include_literature_candidate,true);
  assert.equal(body.r02_updates[REGION][0].declaration.contact_object,null);
  assert.equal(Object.keys(body.r01_updates).length,0);assert.equal(a.oldWrites(),0);
  assert.equal(a.elements.reportVersions.value,'2');assert.equal(a.elements.print.disabled,false);
  const b=fixture(source,data());await settle();await author(b);
  b.onPut(async()=>{throw Error('unknown fake PUT');});
  await b.elements.saveReport.emit('click');await settle();assert.equal(b.reloadButton().disabled,false);
  b.onRead(async()=>{throw Error('failed fake read');});
  await b.reloadButton().emit('click');await settle();
  assert.equal(r02Controls(b).observation.value,'같은 검출 부위의 선 모양 자국');
  assert.equal(r02Controls(b).actor.value,'작업자 / Người vận hành');
  assert.equal(b.elements.print.disabled,true);assert.equal(b.elements.saveReport.disabled,true);
  assert.equal(b.calls.filter(c=>c.method==='PUT').length,1);
  b.setServer(data());b.onRead(async()=>data());await b.reloadButton().emit('click');await settle();
  assert.equal(b.elements.print.disabled,true);assert.equal(b.elements.saveReport.disabled,true);
  assert.equal(r02Controls(b).observation.value,'같은 검출 부위의 선 모양 자국');
  b.setServer(saved());b.onRead(async()=>saved());await b.reloadButton().emit('click');await settle();
  assert.equal(b.elements.reportVersions.value,'2');assert.equal(b.elements.print.disabled,false);
  assert.equal(b.calls.filter(c=>c.method==='PUT').length,1);
  const prior=saved(1);prior.operator_report_history=[2,1];prior.latest_report_revision=2;
  const h=fixture(source,prior);await settle();assert.equal(r02Controls(h).field.disabled,true);
  assert.equal(h.elements.saveReport.disabled,true);assert.equal(h.calls.filter(c=>c.method==='PUT').length,0);
  const before=h.calls.length;h.pagehide();h.notify(h.elements.reportScope);await settle();assert.equal(h.calls.length,before);
  return {groups:1,cases:['initial_failed_GET_explicit_labelled_GET_only_recovery','initial_single_read_no_timer','authored_draft_language_print_guard',
    'atomic_one_PUT_no_old_write','unknown_failed_read_preserves_R02','verified_same_Rn_recovery_only','old_Rn_read_does_not_unlock_unknown',
    'historical_Rn_readonly','pagehide_no_producer'],real_network:0,model_calls:0,product_server:0};
}
module.exports=run;
