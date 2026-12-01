/* Exact display labels only; no network, saved text changes, generation or export calls. */
(() => {
  'use strict';
  if (window.__mncReportEnglishV1) return;
  window.__mncReportEnglishV1 = true;
  const labels = {
    title:'Original inspection and report',read:'Read report',generate:'Generate report text',
    status:'Check generation status',cancel:'Cancel new text',save:'Save edited text',
    authorLabel:'Operator',versionLabel:'Report revision',saved:'Read saved revision',
    originalLink:'Original inspection screen'
  };
  const originals = new WeakMap();
  const root = document.getElementById('profileReport');
  if (!root) return;
  const notice = document.createElement('p');
  notice.id = 'mncReportEnglishNotice';
  notice.className = 'mnc-report-caption';
  notice.hidden = true;
  notice.textContent = 'English interface. Saved descriptions and operator-written text remain in their original language. The existing PDF download keeps its original language.';
  root.insertBefore(notice,document.getElementById('originalSummary') || root.firstChild);
  const english = () => document.body.dataset.mncDisplayLang === 'en' || document.documentElement.dataset.mncDisplayLang === 'en';
  let applying = false;
  function update() {
    if (applying) return;
    applying = true;
    const en = english();
    for (const [id,text] of Object.entries(labels)) {
      const node = document.getElementById(id);
      if (!node) continue;
      if (en) {
        if (node.textContent !== text) { originals.set(node,node.textContent); node.textContent = text; }
      } else if (originals.has(node)) {
        node.textContent = originals.get(node); originals.delete(node);
      }
    }
    notice.hidden = !en;
    applying = false;
  }
  let scheduled = false;
  const schedule = () => { if (!scheduled) { scheduled = true; queueMicrotask(() => { scheduled = false; update(); }); } };
  new MutationObserver(schedule).observe(root,{subtree:true,childList:true,characterData:true});
  new MutationObserver(schedule).observe(document.body,{attributes:true,attributeFilter:['data-mnc-display-lang']});
  new MutationObserver(schedule).observe(document.documentElement,{attributes:true,attributeFilter:['data-mnc-display-lang']});
  window.addEventListener('mnc-display-language-change',schedule);
  update();
})();
