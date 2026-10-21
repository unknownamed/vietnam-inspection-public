# ARCHIVAL TEMPLATE: host values redacted in package copy; not an executable installation. Original pinned source remains unchanged.
"""Local presentation work copy; fixed existing backends, no model lifecycle.

Only the browser-facing HTML/JS and design assets differ. API bodies, results,
saved revisions and PDF bytes travel once to the existing guarded application.
"""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import hashlib, http.client, json, os, re, threading, time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAIRS = {8912: 8908, 8913: 8901, 8914: 8801}
ORIGINS = {f'http://127.0.0.1:{v}': f'http://127.0.0.1:{k}' for k, v in PAIRS.items()}
HOP = {'connection','keep-alive','proxy-authenticate','proxy-authorization','te',
       'trailer','transfer-encoding','upgrade','forwarded','x-forwarded-for',
       'x-forwarded-host','x-forwarded-proto'}
MAX_BODY = 40 * 1024**2 + 128 * 1024
LOG = ROOT / 'qa-output/local-operator-redesign-v1/requests.jsonl'
LOG.parent.mkdir(parents=True, exist_ok=True)
LOG_LOCK = threading.Lock()
ENGLISH_LOCK = threading.Lock()
ENGLISH_ADAPTERS = {}
START_SOURCE_SHA = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
# Filled only from the reviewed, inactive successor files before activation.
ENGLISH_MODULE_PINS = {
    'english_named_pdf.py': 'b558a4b04549a6080df57e1df51b208b9626cec5661b45e093aec8b59ae0bb8b',
    'english_host_identity.py': 'ac1a1329a29993ab0462a98bfa007a49f72210b79583e7cd2d28de3daf3eb5a2',
}
ORIGINAL_POINTER_RAW = (ROOT/'mnc_harness/roi_inspection_static/product-operator-roi-v1.js').read_bytes()
assert hashlib.sha256(ORIGINAL_POINTER_RAW).hexdigest() == '23d4b6e22b40b8504da6cd366c249fc5f83786ceaf9dd26c221d1ee9242bb823'
ORIGINAL_POINTER_PREFIX = ORIGINAL_POINTER_RAW.decode('utf-8')+'\n'
FINE_HOOK_SHA = '3dcbdeee6de0ffe592785f979276159d3a5ac6462b707cb0e44c04767b8fa2df'
FINE_HOOK_RAW = (HERE/'roi-fine-hook-v1.js').read_bytes()
assert hashlib.sha256(FINE_HOOK_RAW).hexdigest() == FINE_HOOK_SHA
FINE_HOOK = FINE_HOOK_RAW.decode('utf-8')
EXAMPLE_HOOK = r'''
// UI work-copy only. Prepared geometry is explicitly a demonstration, not model output.
window.mncApplyPreparedROI = function(count){
 if(!state||busy||dirty||historical||reuseUnknown||baselineUnknown||reportDirty||$('add').disabled)return false;
 if(!Number.isSafeInteger(count)||count<1||count>32)return false;
 const [w,h]=size();if(w<4||h<4)return false;
 // These are review examples on the licensed demonstration fixture, never detections.
 const prepared=[[.185,.420,.095,.105],[.635,.225,.080,.095],[.175,.755,.105,.120]];
 const used=Array.from({length:count},(_,i)=>prepared[i]||[.16+(i%6)*.12,.18+Math.floor(i/6)*.13,.085,.085]);
 regions=used.map((b,i)=>({id:crypto.randomUUID(),label:'ROI '+String(i+1).padStart(2,'0'),
  x:Math.round(w*b[0]),y:Math.round(h*b[1]),width:Math.max(1,Math.round(w*b[2])),height:Math.max(1,Math.round(h*b[3]))}));
 selected=regions[0].id;reuseSource=null;invalidate();render();return true;
};
'''


def record(value):
    with LOG_LOCK, LOG.open('a', encoding='utf-8') as f:
        f.write(json.dumps(value, ensure_ascii=False, separators=(',', ':'))+'\n')


def build():
    v = json.loads((HERE/'current-build.json').read_text(encoding='utf-8'))
    assert re.fullmatch(r'[0-9]{3}', v['build'])
    return v


def english_pdf(photo, mapping, revision):
    """Explicit selected-Rn export, entirely separate from model lifecycle."""
    from types import ModuleType
    number=build()['build']
    manifest_path=HERE/'builds'/number/'manifest.json'
    manifest_raw=manifest_path.read_bytes(); manifest=json.loads(manifest_raw)
    dictionary_path=HERE/'builds'/number/'report.js'
    dictionary_sha=manifest['assets']['report.js']['sha256']
    with ENGLISH_LOCK:
        adapter=ENGLISH_ADAPTERS.get(number)
        if adapter is None:
            loaded={}
            extra={str(Path(__file__)):START_SOURCE_SHA,
                   str(manifest_path):hashlib.sha256(manifest_raw).hexdigest(),
                   str(dictionary_path):dictionary_sha, str(HERE/'roi-fine-hook-v1.js'):FINE_HOOK_SHA}
            for name,pin in ENGLISH_MODULE_PINS.items():
                raw=(HERE/name).read_bytes()
                assert hashlib.sha256(raw).hexdigest()==pin
                module=ModuleType('_MNC_UI_'+Path(name).stem);module.__file__=str(HERE/name)
                exec(compile(raw,module.__file__,'exec'),module.__dict__)
                loaded[name]=module;extra[str(HERE/name)]=pin
            verify=loaded['english_host_identity.py'].verifier(extra)
            adapter=loaded['english_named_pdf.py'].EnglishNamedPDF(
                verify_host=verify,dictionary_sha256=dictionary_sha,dictionary_file=dictionary_path)
            ENGLISH_ADAPTERS[number]=adapter
    return adapter.export(photo,mapping,revision)


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'MNC-Local-UI/1'

    def log_message(self, *args):
        pass

    def fail(self, status, code):
        # A rejected body must never be interpreted as a second request.
        self.close_connection = True
        body = json.dumps({'detail': code}).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(body)

    def safe_request(self):
        port = self.server.server_port
        for name in ('Host','Origin','Content-Length','Content-Type','Transfer-Encoding'):
            if len(self.headers.get_all(name, [])) > 1:
                return False
        if self.client_address[0] != '127.0.0.1' or self.headers.get('Host') != f'127.0.0.1:{port}':
            return False
        origin = self.headers.get('Origin')
        if origin is not None and origin != f'http://127.0.0.1:{port}':
            return False
        top_level_read = (self.command == 'GET' and origin is None and
            self.headers.get('Sec-Fetch-Site') == 'cross-site' and
            self.headers.get('Sec-Fetch-Mode') == 'navigate' and
            self.headers.get('Sec-Fetch-Dest') == 'document' and
            self.headers.get('Content-Length', '0') == '0')
        if self.headers.get('Sec-Fetch-Site') not in (None,'none','same-origin') and not top_level_read:
            return False
        parsed = urlsplit(self.path)
        if parsed.scheme or parsed.netloc or '#' in self.path or '\\' in self.path or len(self.path) > 8192:
            return False
        # Existing product paths are literal ASCII names/UUIDs. Preserve the
        # query string, but do not forward path aliases that Uvicorn decodes.
        if (not parsed.path.startswith('/') or parsed.path.startswith('//') or
            '%' in parsed.path or any(ord(c)<33 or ord(c)>126 for c in parsed.path) or
            any(c in ('.','..') for c in parsed.path.split('/'))):
            return False
        # No service ownership, drain, preload, shutdown or host management.
        resident_status = (port == 8913 and self.command == 'GET' and self.path ==
            '/_SurfaceResidentSession/<HOST_EXECUTION_ID>/status'
            and self.headers.get('Content-Length', '0') == '0')
        if parsed.path.startswith('/_') and not parsed.path.startswith('/__mnc_design/') and not resident_status:
            return False
        if any(word in parsed.path.lower() for word in ('/shutdown','/preload','/retire','/drain','/restart')):
            return False
        if self.headers.get('Transfer-Encoding') is not None:
            return False
        return True

    def local_asset(self):
        match = re.fullmatch(r'/__mnc_design/([0-9]{3})/(operator\.(?:css|js)|report\.(?:css|js)|logo\.png|roi-fine-controls\.(?:css|js)|roi-pointer-v2\.(?:css|js)|demo\.(?:html|css|js)|demo-(?:sample|pdf|pdf-v2)\.js)', self.path)
        if not match:
            self.fail(404, 'design_asset_not_found'); return
        number, name = match.groups()
        manifest = json.loads((HERE/'builds'/number/'manifest.json').read_text(encoding='utf-8'))
        ref = manifest['assets'][name]
        data = (HERE/'builds'/number/name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == ref['sha256'] and len(data) == ref['bytes']
        mime = 'text/html; charset=utf-8' if name.endswith('.html') else 'text/css; charset=utf-8' if name.endswith('.css') else 'text/javascript; charset=utf-8' if name.endswith('.js') else 'image/png'
        self.send_response(200); self.send_header('Content-Type', mime)
        if name == 'demo.html':
            self.send_header('Content-Security-Policy', "default-src 'self' data: blob:; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'none'; object-src blob:; frame-src blob:; form-action 'none'; base-uri 'none'")
        self.send_header('Content-Length', str(len(data))); self.send_header('Cache-Control','no-store')
        self.end_headers(); self.wfile.write(data)

    def dispatch(self):
        if not self.safe_request():
            self.fail(403,'local_UI_origin_or_route_denied'); return
        if self.command not in ('GET','POST','PUT'):
            self.fail(405,'method_not_supported'); return
        if self.path in ('/demo','/product-operator-roi-v1.js','/product-operator-roi-v1.css') and self.server.server_port == 8912:
            if self.command != 'GET' or self.headers.get('Content-Length','0') != '0':
                self.fail(405,'presentation_static_read_only');return
            if self.path == '/demo':
                self.send_response(303);self.send_header('Location','/__mnc_design/'+build()['build']+'/demo.html')
                self.send_header('Content-Length','0');self.send_header('Cache-Control','no-store');self.end_headers();return
            name = {'/product-operator-roi-v1.js':'roi-pointer-v2.js','/product-operator-roi-v1.css':'roi-pointer-v2.css'}[self.path]
            self.path='/__mnc_design/'+build()['build']+'/'+name
            self.local_asset();return
        if self.path.startswith('/operator-english-pdf/'):
            match=re.fullmatch(r'/operator-english-pdf/([0-9a-f-]{36})/([0-9a-f-]{36})/([1-9][0-9]{0,6})',self.path)
            if (not match or self.server.server_port!=8912 or self.command!='GET' or
                self.headers.get('Sec-Fetch-Site') not in (None,'none','same-origin') or
                self.headers.get('Content-Length','0')!='0'):
                self.fail(403,'English_export_local_selected_saved_report_only');return
            english_sent=False
            try:
                pdf=english_pdf(match[1],match[2],int(match[3]))
                self.send_response(200);self.send_header('Content-Type','application/pdf')
                self.send_header('Content-Disposition','attachment; filename="MNC-report-R'+match[3]+'-en.pdf"')
                self.send_header('Content-Length',str(len(pdf)));self.send_header('Cache-Control','no-store')
                self.end_headers();english_sent=True;self.wfile.write(pdf)
                record({'UTC':time.time(),'method':'GET','path':self.path,'status':200,'bytes':len(pdf),
                        'language':'en','model_queries':0,'report_writes':0})
            except Exception as error:
                record({'UTC':time.time(),'method':'GET','path':self.path,'English_export_failure':type(error).__name__,
                        'automatic_retry':False,'model_queries':0})
                if not english_sent:
                    try:self.fail(409,'English_export_unqualified_saved_report_preserved')
                    except OSError:pass
                else:self.close_connection=True
            return
        if self.path.startswith('/__mnc_design/'):
            if self.command != 'GET': self.fail(405,'asset_read_only')
            else: self.local_asset()
            return
        length = self.headers.get('Content-Length', '0')
        if not length.isascii() or not length.isdecimal() or not 0 <= int(length) <= MAX_BODY:
            self.fail(413,'bounded_product_request'); return
        data = self.rfile.read(int(length)) if int(length) else None
        if data is not None and len(data) != int(length):
            self.fail(400,'incomplete_request_body'); return
        local_port = self.server.server_port; upstream = PAIRS[local_port]
        route = '/product-start' if local_port == 8912 and self.path == '/' else self.path
        headers = {k:v for k,v in self.headers.items() if k.lower() not in HOP | {'host','origin','accept-encoding','content-length'}}
        headers['Host'] = f'127.0.0.1:{upstream}'
        headers['Accept-Encoding'] = 'identity'
        if self.headers.get('Origin') is not None:
            headers['Origin'] = f'http://127.0.0.1:{upstream}'
        referer = headers.get('Referer')
        if referer and referer.startswith(f'http://127.0.0.1:{local_port}/'):
            headers['Referer'] = referer.replace(f'http://127.0.0.1:{local_port}',f'http://127.0.0.1:{upstream}',1)
        if data is not None: headers['Content-Length'] = str(len(data))
        connection = http.client.HTTPConnection('127.0.0.1', upstream, timeout=20)
        started = time.monotonic(); sent = False
        try:
            connection.connect()
            # Connect wait is separate from original computation. No total or
            # idle inference wall, abort forwarding, redirect following or retry.
            connection.sock.settimeout(None)
            connection.request(self.command, route, body=data, headers=headers)
            response = connection.getresponse()
            response_headers = response.getheaders()
            mime = response.getheader('Content-Type', '').lower()
            content = response.read()
            original_sha = hashlib.sha256(content).hexdigest()
            transformed = False
            if response.status == 200 and ('text/html' in mime or 'javascript' in mime) and response.getheader('Content-Encoding') in (None,'identity'):
                text = content.decode('utf-8')
                for old, new in ORIGINS.items(): text = text.replace(old, new)
                if 'javascript' in mime and route.split('?')[0] == '/operator-multi-roi/team-multi-roi-v1.js':
                    assert text.startswith(ORIGINAL_POINTER_PREFIX)
                    number=build()['build']; manifest=json.loads((HERE/'builds'/number/'manifest.json').read_bytes())
                    pointer_ref=manifest['assets']['roi-pointer-v2.js']; pointer_raw=(HERE/'builds'/number/'roi-pointer-v2.js').read_bytes()
                    assert hashlib.sha256(pointer_raw).hexdigest()==pointer_ref['sha256'] and len(pointer_raw)==pointer_ref['bytes']
                    text=pointer_raw.decode('utf-8')+'\n'+text[len(ORIGINAL_POINTER_PREFIX):]
                    marker = '// REUSE_GEOMETRY_V1_END'
                    if text.count(marker) == 1:
                        text = text.replace(marker, marker+'\n'+EXAMPLE_HOOK+'\n'+FINE_HOOK,1)
                        old_lock='locked:()=>busy||historical||reuseUnknown,fullframe:false'
                        assert text.count(old_lock)==1
                        text=text.replace(old_lock,"locked:()=>busy||historical||reuseUnknown||baselineUnknown||reportDirty,fullframe:false",1)
                        old_set='set:(b,fresh)=>{if(historical||reuseUnknown)return;'
                        assert text.count(old_set)==1
                        text=text.replace(old_set,'set:(b,fresh)=>{if(busy||historical||reuseUnknown||baselineUnknown||reportDirty)return;',1)
                        old_box=' box:()=>current()?box(current()):null,'
                        assert text.count(old_box)==1
                        text=text.replace(old_box,' selectionKey:()=>current()?.id??null,'+old_box,1)
                native_preview = bool(re.fullmatch(r'/api/product-profile-reports/(?:thread|surface|team-followup)/[0-9a-f-]{36}/native(?:\?.*)?', route))
                if 'text/html' in mime and not native_preview and ('<!doctype' in text[:200].lower() or '<html' in text[:200].lower()):
                    number = build()['build']; prefix = f'/__mnc_design/{number}/'
                    css = ''.join(f'<link rel="stylesheet" href="{prefix}{n}">' for n in ('operator.css','report.css','roi-pointer-v2.css','roi-fine-controls.css'))
                    js = ''.join(f'<script defer src="{prefix}{n}"></script>' for n in ('operator.js','report.js','roi-fine-controls.js'))
                    text = text.replace('</head>', css+'</head>',1) if '</head>' in text else css+text
                    text = text.replace('</body>',js+'</body>',1) if '</body>' in text else text+js
                    text = text.replace('<body',f'<body data-mnc-build="{number}" data-mnc-logo="{prefix}logo.png"',1)
                content = text.encode('utf-8'); transformed = True
            self.send_response(response.status)
            for key, value in response_headers:
                if key.lower() in HOP | {'content-length'}: continue
                if key.lower() == 'content-encoding' and transformed: continue
                if key.lower() == 'content-security-policy' and re.fullmatch(r'/api/product-profile-reports/(?:thread|surface|team-followup)/[0-9a-f-]{36}/native(?:\?.*)?', route):
                    value = value.replace('frame-ancestors http://127.0.0.1:8908','frame-ancestors http://127.0.0.1:8912')
                if key.lower() == 'location':
                    for old, new in ORIGINS.items(): value = value.replace(old,new)
                self.send_header(key, value)
            self.send_header('Content-Length',str(len(content)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-MNC-Presentation','local-redesign-v1')
            self.end_headers(); sent = True
            try: self.wfile.write(content)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError): pass
            record({'UTC':time.time(),'method':self.command,'path':self.path,'upstream':upstream,
                    'status':response.status,'seconds':round(time.monotonic()-started,3),
                    'bytes':len(content),'presentation_transform':transformed,
                    'PDF_unchanged': ('application/pdf' in mime and original_sha==hashlib.sha256(content).hexdigest())})
        except Exception as error:
            record({'UTC':time.time(),'method':self.command,'path':self.path,'upstream':upstream,
                    'failure':type(error).__name__,'automatic_retry':False})
            if not sent:
                try: self.fail(502,'original_request_unknown_check_existing_status_no_retry')
                except OSError: pass
        finally:
            connection.close()

    do_GET = do_POST = do_PUT = dispatch


if __name__ == '__main__':
    assert os.name == 'nt' and os.environ.get('CUDA_VISIBLE_DEVICES') == ''
    from ctypes import WinDLL, byref, c_int, c_void_p
    k = WinDLL('kernel32', use_last_error=True)
    k.GetCurrentProcess.restype = c_void_p
    k.IsProcessInJob.argtypes = (c_void_p,c_void_p,__import__('ctypes').POINTER(c_int))
    member=c_int(); assert k.IsProcessInJob(k.GetCurrentProcess(),None,byref(member)) and member.value
    servers = [ThreadingHTTPServer(('127.0.0.1',port),Handler) for port in PAIRS]
    for server in servers:
        server.daemon_threads = False
        threading.Thread(target=server.serve_forever,daemon=True).start()
    record({'state':'local_presentation_listeners_started','ports':PAIRS,'model_loads':0,'automatic_queries':0})
    threading.Event().wait()
