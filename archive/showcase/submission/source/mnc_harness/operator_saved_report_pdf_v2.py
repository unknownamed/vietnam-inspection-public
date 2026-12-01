"""Saved-Rn PDF on the existing local app. No model, report write or browser attach.

The application supplies qualified snapshot/fragment functions over its original
journal. Only a new, private Chrome Job renders a self-contained document.
Nothing executes or starts at import time.
"""
import base64
import ctypes
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import stat
import struct
from threading import Lock
import time
from uuid import UUID, uuid4

from fastapi import Request
from fastapi.responses import Response

CHROME = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
CHROME_SHA = '9ca2beaa7a9fd1109f01e562788c22e045a01cec0f6015ade689325af7f8a521'
CHROME_BYTES = 4586648
MAX_IMAGE = 64 * 1024**2
MAX_PDF = 64 * 1024**2
SELF = 'mnc_harness/operator_saved_report_pdf_v2.py'
JS = 'mnc_harness/roi_inspection_static/operator-saved-report-pdf-v1.js'
STYLE = 'mnc_harness/roi_inspection_static/product-multi-roi-v2.css'
POINTER_STYLE = 'mnc_harness/roi_inspection_static/product-operator-roi-v1.css'


def require(value, code):
    if value is not True:
        raise ValueError('saved_PDF_' + code)


def stable_bytes(filename, expected=None, limit=MAX_IMAGE):
    """Same-FD SHA, regular single-link file and lexical ancestor checks."""
    p = Path(filename).absolute()
    for q in (p, *p.parents):
        s = q.lstat()
        require(not stat.S_ISLNK(s.st_mode) and not getattr(s, 'st_file_attributes', 0) & 0x400, 'plain_path')
    before = p.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= limit, 'bounded_file')
    def same(s):
        return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
                getattr(s, 'st_file_attributes', 0))
    def join(s):
        return (s.st_dev, s.st_ino, stat.S_IFMT(s.st_mode), s.st_nlink, s.st_size, s.st_mtime_ns,
                getattr(s, 'st_file_attributes', 0))
    with p.open('rb') as f:
        first = os.fstat(f.fileno()); raw = f.read(limit + 1); last = os.fstat(f.fileno())
    after = p.lstat()
    require(same(before) == same(after) and same(first) == same(last)
            and join(before) == join(first) and len(raw) == before.st_size, 'stable_FD')
    if expected is not None:
        require(hashlib.sha256(raw).hexdigest() == expected, 'SHA')
    return raw


def png_uri(raw, width, height):
    require(type(raw) is bytes and 24 <= len(raw) <= MAX_IMAGE and raw[:8] == b'\x89PNG\r\n\x1a\n'
            and raw[12:16] == b'IHDR' and struct.unpack('>II', raw[16:24]) == (width, height), 'native_PNG')
    return 'data:image/png;base64,' + base64.b64encode(raw).decode('ascii')


class Fragment(HTMLParser):
    """Allow only server-rendered text/source markup, never executable resources."""
    tags = {'section','div','h2','h3','h4','h5','p','ul','ol','li','strong','em','b','span','a','br','small','footer'}
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts = []; self.stack = []
    def handle_starttag(self, tag, attrs):
        require(tag in self.tags, 'fragment_tag')
        clean = []
        for k, v in attrs:
            require(k in ('class','href','target','rel','aria-label'), 'fragment_attribute')
            if k == 'href': require(type(v) is str and v.startswith('https://') and '\\' not in v, 'source_link')
            if k == 'target': require(v == '_blank', 'source_target')
            if k == 'rel': require(set(v.split()) <= {'noopener','noreferrer'}, 'source_rel')
            clean.append(' ' + k + '="' + escape(v, quote=True) + '"')
        self.parts.append('<' + tag + ''.join(clean) + '>')
        if tag != 'br': self.stack.append(tag)
    def handle_endtag(self, tag):
        require(self.stack and self.stack[-1] == tag, 'fragment_nesting')
        self.stack.pop(); self.parts.append('</' + tag + '>')
    def handle_data(self, data): self.parts.append(escape(data))
    def handle_comment(self, data): pass
    def handle_decl(self, data): require(False, 'fragment_declaration')
    def finish(self, html):
        require(type(html) is str and len(html.encode('utf-8')) <= 2*1024**2, 'fragment_size')
        self.feed(html); self.close(); require(not self.stack, 'fragment_closed')
        return ''.join(self.parts)


def static_document(snapshot, *, language, css, photo_png, semantic_png, logo_png, fragment):
    """Same report IDs/table/overview/print notes and original A4 CSS as UI34."""
    require(language in ('ko','vi'), 'language')
    mapping = snapshot['mapping']; report = snapshot['operator_report']
    require(type(report['revision']) is int and report['revision'] >= 1, 'saved_Rn_only')
    width, height = mapping['image']['width'], mapping['image']['height']
    require(type(width) is int and type(height) is int and 0 < width <= 8192 and 0 < height <= 8192, 'geometry')
    image = png_uri(photo_png, width, height)
    semantic = png_uri(semantic_png, width, height) if semantic_png is not None else None
    require(type(css) is str and '@import' not in css.lower() and 'url(' not in css.lower()
            and '</style' not in css.lower(), 'inline_fixed_CSS')
    ko = language == 'ko'; e = lambda x: escape(str(x), quote=True)
    def svg(box=None, labels=False):
        vb = [0,0,width,height] if box is None else [box[0],box[1],box[2]-box[0],box[3]-box[1]]
        require(all(type(v) is int for v in vb) and vb[2] > 0 and vb[3] > 0, 'native_viewbox')
        items = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+' '.join(map(str,vb))+'" preserveAspectRatio="xMidYMid meet">',
                 '<use href="#PDF-native-photo"/>']
        if semantic: items.append('<use href="#PDF-native-semantic"/>')
        for finding in mapping['findings']:
            b = finding.get('native_bbox')
            if b: items.append('<rect class="source-location" x="%s" y="%s" width="%s" height="%s"/>' % (b[0],b[1],b[2]-b[0],b[3]-b[1]))
        if labels:
            for row in mapping['regions']:
                b=row['native_bbox']; items.append('<rect class="region" x="%s" y="%s" width="%s" height="%s"/>' % (b[0],b[1],b[2]-b[0],b[3]-b[1]))
                items.append('<text x="%s" y="%s" font-size="22">%s</text>' % (b[0]+4,b[1]+22,row['number']))
        return ''.join(items)+'</svg>'
    labels = ({'observations':'관찰','cause_review':'원인','actions':'조치','responsible':'담당','remarks':'비고'} if ko else
              {'observations':'Quan sát','cause_review':'Nguyên nhân','actions':'Biện pháp','responsible':'Phụ trách','remarks':'Ghi chú'})
    rows=[]; notes=[]
    for row in mapping['regions']:
        n = sum(v['semantic_positive_pixels'] for v in row['finding_refs']) if mapping['source_kind']=='semantic_mask' else len(row['finding_refs'])
        observation = ('표시 영역(픽셀): ' if ko else 'Vùng hiển thị (pixel): ') if mapping['source_kind']=='semantic_mask' else ('검출 위치 수: ' if ko else 'Số vị trí: ')
        title=str(row['number'])+'. '+row['name']
        rows.append('<tr><td>'+e(title)+'</td><td>'+observation+str(n)+'</td><td>'+svg(row['native_bbox'])+'</td></tr>')
        filled=[]
        for field,label in labels.items():
            text=report['regions'].get(row['region_id'],{}).get(field,'')
            if text.strip(): filled.append('<p>'+e(label)+': '+e(text)+'</p>')
        if filled: notes.append('<section class="print-notes"><h3>'+e(title)+'</h3>'+''.join(filled)+'</section>')
    scope = ('현재 차수' if ko else 'Phiên bản hiện tại') if snapshot['current'] else ('과거 차수 · 현재 검사 아님' if ko else 'Phiên bản cũ · không phải kiểm tra hiện tại')
    title='부위 보고서' if ko else 'Báo cáo theo vùng'
    logo='data:image/png;base64,'+base64.b64encode(logo_png).decode('ascii')
    # A static document has one combined authored fragment and no standalone
    # operatorR01SavedV1 duplicate. This is UI34's proven print-once outcome.
    definitions='<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0" style="position:absolute" aria-hidden="true"><defs><image id="PDF-native-photo" href="'+image+'" x="0" y="0" width="'+str(width)+'" height="'+str(height)+'"/>'
    if semantic:definitions+='<image id="PDF-native-semantic" href="'+semantic+'" x="0" y="0" width="'+str(width)+'" height="'+str(height)+'"/>'
    definitions+='</defs></svg>'
    return ('<!doctype html><html lang="'+language+'"><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; font-src \'none\'; base-uri \'none\'; form-action \'none\'">'
        '<title>M&amp;C · R'+str(report['revision'])+'</title><style>'+css+
        '\n@media print{#reportNotes>.print-notes:last-child,#reportNotes>.print-notes:last-child>p:last-child{margin-bottom:0}}'
        '</style></head><body>'+definitions+'<main><header><img class="logo" alt="M&amp;C" src="'+logo+'"><h1>'+title+'</h1></header>'
        '<section id="reportPanel"><h2 id="reportTitle">'+title+'</h2><p id="reportScope">'+scope+' · ROI v'+str(mapping['bundle_revision'])+' · R'+str(report['revision'])+'</p>'
        '<div id="reportOverview">'+svg(labels=True)+'</div><div id="operatorReportSummaryV1">'+Fragment().finish(fragment)+'</div>'
        '<table><tbody id="reportRows">'+''.join(rows)+'</tbody></table><div id="reportNotes">'+''.join(notes)+'</div></section></main></body></html>').encode('utf-8')


class Renderer:
    """Fixed installed Google Chrome, private profile/Job, no existing browser."""
    def __init__(self, root, *, job_type, bind_cpu, verify):
        self.root=Path(root); self.job_type=job_type; self.bind_cpu=bind_cpu; self.verify=verify
        self.lock=Lock(); self.last_receipt=None
    def __call__(self, html):
        require(self.lock.acquire(blocking=False), 'export_busy')
        try:return self.run(html)
        finally:self.lock.release()
    def run(self, html):
        require(os.name=='nt' and type(html)is bytes and 0<len(html)<=128*1024**2, 'closed_static_document')
        self.verify(); require(len(stable_bytes(CHROME,CHROME_SHA,16*1024**2))==CHROME_BYTES,'installed_browser_pin')
        self.root.mkdir(parents=True,exist_ok=True)
        for parent in (self.root,*self.root.parents):
            info=parent.lstat()
            require(stat.S_ISDIR(info.st_mode)and not getattr(info,'st_file_attributes',0)&0x400,'plain_export_root')
        run=self.root/str(uuid4());run.mkdir(exist_ok=False)
        profile=run/'profile';profile.mkdir();document=run/'report.html';pdf=run/'report.pdf'
        document.write_bytes(html);expected=hashlib.sha256(html).hexdigest()
        receipt={'state':'failed','renderer':'fixed_Chrome_private_Job','model_loads':0,'model_queries':0,
                 'report_writes':0,'memory_limit_MiB':8192,'CPU_processors':2,'document_sha256':expected}
        job=self.job_type();started=time.monotonic();data=None
        try:
            args=[str(CHROME),'--headless','--disable-gpu','--disable-background-networking','--disable-component-update',
                  '--disable-default-apps','--disable-sync','--no-first-run','--no-default-browser-check',
                  '--host-resolver-rules=MAP * ~NOTFOUND','--disable-extensions','--disable-features=MediaRouter,OptimizationHints',
                  '--no-pdf-header-footer','--user-data-dir='+str(profile),'--print-to-pdf='+str(pdf),document.as_uri()]
            env={k:v for k,v in os.environ.items()if k.upper()in {'SYSTEMROOT','WINDIR'}}
            env.update(TEMP=str(run),TMP=str(run),CUDA_VISIBLE_DEVICES='')
            job.start(args,env,run,8192);self.bind_cpu(job)
            require(job.evidence['CPU_logical_processors']==2 and job.evidence['job_assigned_before_resume']is True,'owned_CPU2')
            limits=job.api.ExtendedLimits()
            job.api.checked(job.api.kernel.QueryInformationJobObject(job.job,9,ctypes.byref(limits),ctypes.sizeof(limits),None))
            require(limits.ProcessMemoryLimit==limits.JobMemoryLimit==8192*1024**2,'memory_readback')
            receipt['private_Job']=dict(job.evidence);job.resume()
            while job.poll()is None:
                if time.monotonic()-started>60:raise TimeoutError('saved_PDF_IO_wait_not_service_wall')
                time.sleep(.05)
            require(job.poll()==0,'browser_exit')
            data=stable_bytes(pdf,limit=MAX_PDF);require(data.startswith(b'%PDF-')and b'%%EOF'in data[-4096:],'PDF_output')
            require(stable_bytes(document,expected,128*1024**2)==html,'document_unchanged')
            self.verify();stable_bytes(CHROME,CHROME_SHA,16*1024**2)
            usage=job.api.ExtendedLimits();account=job.api.Accounting()
            job.api.checked(job.api.kernel.QueryInformationJobObject(job.job,9,ctypes.byref(usage),ctypes.sizeof(usage),None))
            job.api.checked(job.api.kernel.QueryInformationJobObject(job.job,1,ctypes.byref(account),ctypes.sizeof(account),None))
            receipt.update(peak_job_bytes=int(usage.PeakJobMemoryUsed),CPU_user_100ns=int(account.TotalUserTime),
                           CPU_kernel_100ns=int(account.TotalKernelTime),PDF_sha256=hashlib.sha256(data).hexdigest(),state='complete')
        except BaseException as error:
            receipt['error_type']=type(error).__name__
            raise
        finally:
            try:
                receipt['cleanup']=job.cleanup()
            except BaseException as error:
                receipt['cleanup']={'cleanup_verified':False,'remaining_processes':None,'error_type':type(error).__name__}
            cleanup=receipt['cleanup']
            exact_cleanup=(type(cleanup)is dict and set(cleanup)=={'cleanup_verified','remaining_processes'}
                and cleanup['cleanup_verified']is True and type(cleanup['remaining_processes'])is int
                and cleanup['remaining_processes']==0)
            if not exact_cleanup:
                receipt['state']='failed_preserved_cleanup_unverified'
                data=None
            receipt['elapsed_seconds']=time.monotonic()-started;self.last_receipt=receipt
            (run/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
            # Cleanup uncertainty cannot qualify or publish a PDF. Preserve the
            # payload/receipt for exact-owner investigation; never broaden kill.
            require(run.parent==self.root and str(UUID(run.name))==run.name and not run.is_symlink(),'owned_payload')
            if exact_cleanup:
                import shutil
                for child in (document,pdf,profile):
                    if child.exists():
                        require(child.parent==run and not child.is_symlink(),'own_payload_child')
                        if child.is_dir():shutil.rmtree(child)
                        else:child.unlink()
            require(exact_cleanup,'exact_private_Job0_before_PDF_success')
        return data


class PDFAdmission:
    def __init__(self,outer):
        self.outer=outer;self.original=outer.cached.original
        require(outer.gate is self.original.gate and outer.tasks is self.original.tasks,'shared_drain')
    def __getattr__(self,name):return getattr(self.outer,name)
    async def __call__(self,scope,receive,send):
        route=scope.get('path','');prefix='/api/operator-report-pdf/'
        if scope['type']=='http' and route.startswith(prefix):
            parts=route[len(prefix):].split('/')
            try:valid=len(parts)==4 and all(str(UUID(v))==v for v in parts[:2])and 1<=len(parts[2])<=7 and parts[2].isascii()and parts[2].isdigit()and str(int(parts[2]))==parts[2]and 1<=int(parts[2])<=1000000 and parts[3]in('ko','vi')
            except (ValueError,TypeError):valid=False
            h={k.lower():v for k,v in scope.get('headers',[])}
            if not(valid and scope.get('method')=='GET'and not scope.get('query_string')
                and scope.get('client',('',0))[0]in('127.0.0.1','::1')and h.get(b'host')==b'127.0.0.1:8908'
                and h.get(b'origin')in(None,b'http://127.0.0.1:8908')and h.get(b'sec-fetch-site')in(None,b'none',b'same-origin')):
                return await self.outer.reply(send,403,{'code':'saved_PDF_local_request_only'})
            try:self.outer.verify()
            except BaseException:return await self.outer.reply(send,503,{'code':'saved_PDF_source_unqualified'})
            return await self.original._shield_team(scope,receive,send)
        return await self.outer(scope,receive,send)


def install(app, *, outer, renderer, snapshot, build, verify):
    """No schema construction; supplied callbacks read the same original store."""
    require(not hasattr(app.state,'saved_Rn_PDF_v1'),'one_installer')
    @app.get('/api/operator-report-pdf/{photo}/{mapping}/{revision}/{language}')
    def export(photo:str,mapping:str,revision:int,language:str):
        try:
            require(str(UUID(photo))==photo and str(UUID(mapping))==mapping and 1<=revision<=1000000 and language in('ko','vi'),'request')
            verify();before=snapshot(photo,mapping,revision,language)
            require(before['operator_report']['revision']==revision,'exact_Rn')
            html=build(before,language);pdf=renderer(html)
            verify();after=snapshot(photo,mapping,revision,language)
            require(before==after,'final_snapshot_CAS')
            return Response(pdf,media_type='application/pdf',headers={'Cache-Control':'no-store',
                'Content-Disposition':'attachment; filename="MNC-report-R'+str(revision)+'-'+language+'.pdf"'})
        except Exception:
            return Response(status_code=409,headers={'Cache-Control':'no-store'})
    app.state.saved_Rn_PDF_v1={'renderer':renderer}
    return PDFAdmission(outer)
