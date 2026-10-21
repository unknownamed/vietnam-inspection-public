"""Narrow renderer wording changes on top of the frozen v2 presentation."""
from __future__ import annotations

import re
from starlette.responses import Response
from .company_branding_v2 import brand_html as frozen_brand_html

MARKER='data-mnc-report-wording="v3"'
TEXT={
    'ko':{
        'old_title':'부품 불량 분석 보고서','title':'부품 검사 보고서','brand':'품질검사',
        'other_row':'<div><dt>제품 분류</dt><dd>기타</dd></div>',
        'evidence_title':'판정 근거','evidence_prefix':'정상 참조 32장 · 정상 보정 64장. 이상 점수 ',
        'scope':'Casting 공개 개발 사진 · 원본 512×512 · 전체 화면 ROI.',
        'tails':(' 불량 유형 분류·원인 추정·공장 성능은 미검증입니다.',
                 ' 불량 유형·원인·현장 성능은 검증하지 않았습니다.'),
    },
    'vi':{
        'old_title':'Báo cáo phân tích lỗi chi tiết','title':'Báo cáo kiểm tra chi tiết','brand':'KIỂM TRA CHẤT LƯỢNG',
        'other_row':'<div><dt>Nhóm sản phẩm</dt><dd>Khác</dd></div>',
        'evidence_title':'Căn cứ đánh giá','evidence_prefix':'32 ảnh tham chiếu bình thường · 64 ảnh hiệu chuẩn bình thường. Điểm bất thường ',
        'scope':'Ảnh phát triển công khai Casting · ảnh gốc 512×512 · ROI toàn ảnh.',
        'tails':(' Chưa xác minh phân loại lỗi, nguyên nhân và hiệu năng tại nhà máy.',),
    },
}


def brand_html(html:str)->str:
    """Change only fixed report header, metadata row and diagnostic paragraph.

    Free-input observations/review notes and the factual validation-scope row
    remain unchanged. JSON, records, source reports and model policy are unused.
    """
    if MARKER in html:return html
    html=frozen_brand_html(html)
    language=re.search(r'<html\s+lang=["\'](ko|vi)["\']',html)
    if language and '<header class="document-header">' in html and '<dl class="meta">' in html:
        t=TEXT[language.group(1)]
        def heading(match):
            value=match.group(0)
            value=value.replace('<h1>'+t['old_title']+'</h1>','<h1>'+t['title']+'</h1>',1)
            return value.replace('<span class="brand">M&amp;C · QUALITY INSPECTION</span>',
                '<span class="brand">M&amp;C · '+t['brand']+'</span>',1)
        html=re.sub(r'<header class="document-header">.*?</header>',heading,html,count=1,flags=re.DOTALL)
        html=re.sub(r'<head\b[^>]*>.*?</head>',
            lambda match:match.group(0).replace('<title>'+t['old_title']+' · MNC-',
                '<title>'+t['title']+' · MNC-',1),html,count=1,flags=re.DOTALL)
        html=re.sub(r'<dl class="meta">.*?</dl>',
            lambda match:match.group(0).replace(t['other_row'],'',1),html,count=1,flags=re.DOTALL)
        pattern=(r'<section><h2>'+re.escape(t['evidence_title'])+r'</h2><p>'
                 +re.escape(t['evidence_prefix'])+r'.*?</section>')
        def diagnostic(match):
            value=match.group(0)
            for tail in t['tails']:
                value=value.replace('<p>'+t['scope']+tail+'</p>','<p>'+t['scope']+'</p>',1)
            return value
        html=re.sub(pattern,diagnostic,html,count=1,flags=re.DOTALL)
    return html.replace('</head>','<meta '+MARKER+' name="mnc-display-version" content="v7"></head>',1)


def install_report_wording(app,*,validate_presentation=None):
    if getattr(app.state,'company_report_wording_v3',False):return app

    @app.middleware('http')
    async def report_wording(request,call_next):
        response=await call_next(request)
        path=request.url.path
        selected=path=='/' or (path.startswith('/api/inspections/') and path.endswith('/report'))
        if (not selected or request.method!='GET' or response.status_code!=200
                or 'text/html' not in response.headers.get('content-type','')
                or response.headers.get('content-encoding')):return response
        if validate_presentation is not None:validate_presentation()
        chunks=[chunk async for chunk in response.body_iterator]
        body=b''.join(chunk if isinstance(chunk,bytes) else chunk.encode('utf-8') for chunk in chunks)
        value=brand_html(body.decode('utf-8')).encode('utf-8')
        headers=dict(response.headers)
        for name in ('content-length','etag','content-md5'):headers.pop(name,None)
        return Response(value,status_code=response.status_code,headers=headers,background=response.background)

    app.state.company_report_wording_v3=True
    return app
