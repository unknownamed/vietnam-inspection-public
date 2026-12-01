"""Three-page visual proposal using real KSDD2 training photographs and annotations.

Photos are scientific dataset figures, not generated defects or model predictions.
Run with the bundled document Python after acquiring the samples listed in sources.json.
"""
from pathlib import Path
import base64
import hashlib
import html
import importlib.util
import json
from PIL import Image, ImageOps, ImageDraw
import numpy as np
from docx import Document
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent.parent
DATA=PROJECT/'data/document_examples/ksdd2'
FIGURES=HERE/'figures'
TITLE='주제 1 사진 기반 외관 검사 기획서'
STEM='주제1_사진중심_핵심기획서_20261008'
SAMPLES={'normal':'11009','defect_one':'12071','defect_two':'11612'}

# Reuse only formatting and code-native diagram helpers; the long document is untouched.
spec=importlib.util.spec_from_file_location('diagram_helpers',HERE.parent/'build_plan.py')
helpers=importlib.util.module_from_spec(spec);spec.loader.exec_module(helpers)
helpers.FIGURES=FIGURES
Canvas=helpers.Canvas
BLUE='#225c84';INK='#15232f';ORANGE='#dd6426'


CONTENT=[
    {'title':'1 데이터와 사진','lead':'KSDD2 실제 산업 사진으로 먼저 검증한다.','blocks':[
        {'kind':'figure','name':'actual_photos','caption':'박스는 데이터 제공자의 불량 위치 정답이다. AI 탐지 결과는 검증 전이다.'},
        {'kind':'table','headers':['전체 사진','정상','불량'],'rows':[['3,335장','2,979장','356장']],'widths':[5.65,5.65,5.7]},
        {'kind':'p','text':'사진과 불량 위치 정답을 함께 사용한다. M&C 자체 제품 사진은 확보 후 추가한다.'},
        {'kind':'h','text':'사진을 정리하는 순서'},
        {'kind':'figure','name':'cleaning','caption':'사진별로 ID와 출처 및 정상 여부와 용도를 기록한다.'},
        {'kind':'source','text':'사진: Kolektor Group · ViCoS Lab / KSDD2 / CC BY-NC-SA 4.0','url':'https://www.vicos.si/resources/kolektorsdd2/'},
    ]},
    {'title':'2 처리와 탐지 원리','lead':'DINOv3가 읽은 모양과 질감의 특징을 정상 제품과 비교한다.','blocks':[
        {'kind':'figure','name':'preprocessing','caption':'불량사진 12071의 원본과 실제 크기 맞춤 처리 및 확대 보기'},
        {'kind':'p','text':'사진 비율을 유지해 448 × 448 크기로 맞추고 색상 값을 같은 기준으로 정리한다.'},
        {'kind':'figure','name':'principle','caption':'정상 사진의 특징을 저장해 두고 검사 사진의 특징과 비교한다.'},
        {'kind':'list','items':['정상 사진 → DINOv3 특징 추출 → 정상 기준 저장','새 사진 → 같은 특징 추출 → 정상과 다른 부위 표시','검수자 → 원본과 표시를 비교 → 유형과 상태 확인']},
        {'kind':'h','text':'현재 PC에서 시작한다'},
        {'kind':'p','text':'DINOv3 Small을 고정해 사용한다. 모델 전체 재학습 없이 정상 특징을 모은다. 개발 기준은 RTX 4070 Ti 12GB다.'},
        {'kind':'source','text':'DINOv3 공식 모델과 사용 안내','url':'https://github.com/facebookresearch/dinov3'},
    ]},
    {'title':'3 검수와 보고서','lead':'의심 부위는 AI가 제안하고 최종 확인은 검수자가 한다.','blocks':[
        {'kind':'figure','name':'inspection_screen','caption':'목표 화면 구성안  주황색 표시는 데이터 정답을 사용한 설명 예시다.'},
        {'kind':'p','text':'보고서에는 사진과 표시 부위, 확인한 유형, 메모, 확인자와 시점을 저장한다. 원인은 근거가 있을 때 후보로 제시한다.'},
        {'kind':'h','text':'개발 순서'},
        {'kind':'figure','name':'build_flow','caption':'각 단계의 결과와 선택 이유 및 실패 사례를 기록한다.'},
        {'kind':'list','items':['화면은 한국어·영어·베트남어를 지원한다. 번역은 언어·업무 검수와 현지 확인을 거친다.','발표는 실제 사진·검사 결과·보고서를 보여준다. 서버 접속이나 현지 노트북 실행은 사전에 확인한다.']},
        {'kind':'p','text':'현재는 하네스와 UI 시작 코드가 준비돼 있다. 실제 탐지 성능과 현지 용어 검수는 다음 단계다.'},
    ]},
]


def sample(key):
    identifier=SAMPLES[key]
    picture=Image.open(DATA/(identifier+'.png')).convert('RGB')
    mask=Image.open(DATA/(identifier+'_GT.png')).convert('L')
    if picture.size!=mask.size:raise ValueError('Image-mask mismatch')
    truth=np.asarray(mask)>0
    if key=='normal' and truth.any():raise ValueError('Reference must be normal')
    if key!='normal' and not truth.any():raise ValueError('Defect example must have annotation')
    yy,xx=np.where(truth)
    bounds=None if not truth.any() else [int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]
    return picture,bounds


def put_photo(canvas,picture,area,bounds=None):
    x,y,w,h=area
    fitted=ImageOps.contain(picture,(int(w),int(h)),Image.Resampling.LANCZOS)
    ox,oy=int(x+(w-fitted.width)/2),int(y+(h-fitted.height)/2)
    canvas.image.paste(fitted,(ox,oy))
    if bounds:
        sx,sy=fitted.width/picture.width,fitted.height/picture.height
        box=(ox+bounds[0]*sx,oy+bounds[1]*sy,ox+bounds[2]*sx,oy+bounds[3]*sy)
        canvas.draw.rectangle(box,outline=ORANGE,width=4)
    return ox,oy,fitted.width,fitted.height


def make_figures():
    FIGURES.mkdir(parents=True,exist_ok=True)
    normal,_=sample('normal');one,b1=sample('defect_one');two,b2=sample('defect_two')
    c=Canvas(width=1500,height=780)
    for x,title,picture,bounds,label in [(30,'정상 사진',normal,None,'11009'),(530,'불량 사진 1',one,b1,'12071'),(1030,'불량 사진 2',two,b2,'11612')]:
        c.text((x+220,32),title,38,bold=True,anchor='mm')
        put_photo(c,picture,(x+25,78,390,620),bounds)
        c.text((x+220,732),label,27,anchor='mm')
    c.save('actual_photos')
    helpers.chain('cleaning', [('원본 보존','사진과 정답'),('오류와 중복 검사','깨진 파일 확인'),('크기와 색상 맞춤','동일한 처리 적용'),('용도별 분리','정상 기준과 평가')], '정답 위치는 성능 평가에 사용한다')
    c=Canvas(width=1500,height=605)
    c.text((175,34),'원본 사진',36,bold=True,anchor='mm')
    put_photo(c,one,(70,83,215,420))
    c.arrow([(330,293),(410,293)])
    c.text((665,34),'크기 맞춤',35,bold=True,anchor='mm')
    letter=Image.new('RGB',(448,448),(124,116,104))
    fit=ImageOps.contain(one,(448,448),Image.Resampling.BILINEAR)
    letter.paste(fit,((448-fit.width)//2,(448-fit.height)//2))
    put_photo(c,letter,(440,81,450,450))
    c.draw.rectangle((440,81,890,531),outline='#bdcbd5',width=2)
    c.text((1240,34),'원본 일부 확대',35,bold=True,anchor='mm')
    roi=one.crop((8,10,min(221,one.width),min(315,one.height)))
    put_photo(c,roi,(1040,85,410,445))
    c.text((750,570),'입력은 448 × 448로 맞춘다. 오른쪽 확대는 설명용 보기다.',27,anchor='mm')
    c.save('preprocessing')
    c=Canvas(width=1500,height=445)
    c.text((25,35),'준비',30,bold=True)
    c.text((25,246),'검사',30,bold=True)
    put_photo(c,normal,(145,20,72,161))
    put_photo(c,one,(145,235,72,161))
    c.arrow([(236,100),(305,100)])
    c.arrow([(236,312),(305,312)])
    c.box(320,20,405,161,'DINOv3','정상 사진의 특징 읽기',title_size=36,body_size=31)
    c.box(320,235,405,161,'같은 DINOv3','검사 사진의 특징 읽기',title_size=36,body_size=31)
    c.arrow([(735,100),(833,100)])
    c.arrow([(735,312),(833,312)])
    c.box(845,20,610,161,'정상 특징 저장','비교할 정상 기준',fill='#eaf3ee',title_size=35,body_size=30)
    c.box(845,235,610,161,'정상 특징과 비교','차이가 큰 부위를 의심 영역으로 표시',title_size=34,body_size=29)
    c.arrow([(1150,192),(1150,223)])
    c.save('principle')
    c=Canvas(width=1500,height=790)
    c.draw.rounded_rectangle((16,12,1484,773),radius=12,outline='#acbcc9',width=3,fill='#fafbfd')
    c.text((46,38),'검사',36,bold=True)
    c.text((815,40),'한국어',27)
    c.text((960,40),'English',27,font_path=r'C:\Windows\Fonts\segoeui.ttf')
    c.text((1130,40),'Tiếng Việt',27,font_path=r'C:\Windows\Fonts\segoeui.ttf')
    c.text((325,103),'원본',34,bold=True,anchor='mm')
    c.text((785,103),'불량 위치 정답 예시',31,bold=True,anchor='mm')
    c.text((1260,103),'정상 참고',34,bold=True,anchor='mm')
    put_photo(c,one,(76,146,468,420))
    put_photo(c,one,(551,146,468,420),b1)
    put_photo(c,normal,(1026,146,435,420))
    c.draw.line((55,589,1445,589),fill='#d9e2e9',width=2)
    c.text((58,615),'유형 선택     메모     원인 미확정',30)
    c.text((58,679),'검수자가 확인한 내용과 시점을 저장',29)
    c.draw.rounded_rectangle((1025,662,1438,734),radius=8,fill=BLUE)
    c.text((1231,698),'확인 후 보고서 저장',29,fill='white',bold=True,anchor='mm')
    c.save('inspection_screen')
    helpers.chain('build_flow',[('데이터 정리','정상과 평가 분리'),('정상 기준 생성','DINOv3 특징 저장'),('성능 확인','실제 정상과 불량'),('검수와 보고서','사람의 확인 저장'),('발표','실제 결과와 근거')], '실제 결과를 확인한 뒤 최종 구성을 선택한다')


def build_docx():
    doc=Document()
    doc.core_properties.title=TITLE;doc.core_properties.subject='실제 불량사진과 데이터 처리 및 DINOv3 원리'
    doc.core_properties.author='Project team'
    sec=doc.sections[0]
    sec.page_width,sec.page_height=Inches(8.5),Inches(11)
    sec.left_margin=sec.right_margin=Cm(2)
    sec.top_margin=Cm(1.5);sec.bottom_margin=Cm(1.55)
    for name in ['Normal','Title','Heading 1','Heading 2','Caption','List Bullet']:
        style=doc.styles[name];style.font.name='Malgun Gothic';style.font.color.rgb=RGBColor(0,0,0)
        style._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'맑은 고딕')
    for style in doc.styles:
        pp=style._element.find(qn('w:pPr'))
        if pp is not None:
            for border in list(pp.findall(qn('w:pBdr'))):pp.remove(border)
    normal=doc.styles['Normal'];normal.font.size=Pt(11.6)
    normal.paragraph_format.line_spacing=1.13;normal.paragraph_format.space_after=Pt(6)
    doc.styles['Title'].font.size=Pt(22);doc.styles['Title'].paragraph_format.space_after=Pt(9)
    doc.styles['Heading 1'].font.size=Pt(18);doc.styles['Heading 1'].paragraph_format.space_before=Pt(0);doc.styles['Heading 1'].paragraph_format.space_after=Pt(9)
    doc.styles['Heading 2'].font.size=Pt(12);doc.styles['Heading 2'].paragraph_format.space_before=Pt(10);doc.styles['Heading 2'].paragraph_format.space_after=Pt(5)
    doc.styles['Caption'].font.size=Pt(8.8);doc.styles['Caption'].paragraph_format.space_after=Pt(6)
    doc.styles['Caption'].font.bold=False
    doc.styles['List Bullet'].paragraph_format.space_after=Pt(6)
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    helpers.word_font(footer.add_run('사진 중심 기획   2026 10 08   '),8)
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    for i,section in enumerate(CONTENT):
        if i==0:
            doc.add_paragraph(TITLE,'Title')
        heading=doc.add_paragraph(section['title'],'Heading 1')
        if i:heading.paragraph_format.page_break_before=True
        para=doc.add_paragraph(section['lead'])
        for run in para.runs:helpers.word_font(run,bold=True)
        for b in section['blocks']:
            if b['kind']=='p':doc.add_paragraph(b['text'])
            elif b['kind']=='h':doc.add_paragraph(b['text'],'Heading 2')
            elif b['kind']=='list':
                for value in b['items']:doc.add_paragraph(value,'List Bullet')
            elif b['kind']=='table':
                helpers.add_table(doc,b)
                for row in doc.tables[-1].rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:para.alignment=WD_ALIGN_PARAGRAPH.CENTER
            elif b['kind']=='source':
                para=doc.add_paragraph(style='Caption');para.paragraph_format.space_after=Pt(4)
                helpers.hyperlink(para,b['text'],b['url'])
                for run in para.runs:helpers.word_font(run,8.5)
            elif b['kind']=='figure':
                para=doc.add_paragraph();para.paragraph_format.keep_with_next=True;para.paragraph_format.space_after=Pt(3)
                run=para.add_run();run.add_picture(str(FIGURES/(b['name']+'.png')),width=Cm(17))
                for pr in run._element.xpath('.//wp:docPr'):pr.set('descr',b['caption'])
                doc.add_paragraph(b['caption'],'Caption')
    output=HERE/(STEM+'.docx');doc.save(output)
    return output


STYLE='''
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:24px}
body{margin:0;background:#f5f7fa;color:#15232f;font:18px/1.7 'Malgun Gothic',system-ui,sans-serif}
main{max-width:1060px;margin:32px auto;padding:0 20px}header,section{background:white;padding:28px 36px;margin-bottom:24px;border:1px solid #d9e2e9;border-radius:8px}
h1,h2,h3{color:black;line-height:1.4;word-break:keep-all}h1{font-size:31px;margin:0 0 10px}h2{font-size:27px;margin:0 0 10px}h3{font-size:20px;margin:22px 0 10px}
p{margin:12px 0}.lead{font-weight:700}.meta,figcaption,.source{font-size:13px;color:#526171}figure{margin:18px 0}figure img{width:100%;height:auto;display:block;cursor:zoom-in}figcaption{margin-top:7px}
nav{display:flex;gap:12px;flex-wrap:wrap;margin-top:20px}a{color:#205c83}nav a{padding:7px 14px;border:1px solid #cad9e5;background:#edf3f8;border-radius:5px;text-decoration:none;font-size:15px}
table{width:100%;border-collapse:collapse;font-size:17px;table-layout:fixed;margin:17px 0}th,td{padding:11px;border:1px solid #d9d9d9;text-align:center;vertical-align:middle}th{background:#e8edf2}li{margin:8px 0}ul{padding-left:24px}
dialog{max-width:96vw;max-height:96vh;padding:12px;border:1px solid #cad9e5;border-radius:6px}dialog::backdrop{background:rgba(0,0,0,.55)}dialog img{display:block;max-width:90vw;max-height:82vh;object-fit:contain}dialog button{font:inherit;margin-bottom:9px;padding:5px 14px;cursor:pointer}
@media(max-width:600px){main{padding:0 10px;margin:15px auto}header,section{padding:20px 17px}h1{font-size:25px}h2{font-size:23px}body{font-size:16px}nav{gap:8px}nav a{font-size:14px;padding:6px 10px}table{font-size:15px}figure img{min-width:0}}
@media print{body{background:white;font-size:11pt}main{margin:0;max-width:none;padding:0}header,section{border:0;border-radius:0;padding:0;margin:0}section{break-before:page}section:first-of-type{break-before:auto}nav,dialog{display:none}figure{break-inside:avoid}h1{font-size:21pt}h2{font-size:18pt}}
'''


def build_html():
    e=html.escape
    parts=[f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(TITLE)}</title><style>{STYLE}</style></head><body><main><header><h1>{e(TITLE)}</h1><p>정상과 다른 부위를 찾고 검수자가 확인한다</p><p class="meta">2026년 10월 8일 · 사진을 누르면 크게 볼 수 있습니다</p><nav><a href="#s1">데이터와 사진</a><a href="#s2">처리와 원리</a><a href="#s3">검수와 보고서</a><a href="{STEM}.docx">Word 기획서</a></nav></header>']
    for i,section in enumerate(CONTENT):
        parts.append(f'<section id="s{i+1}"><h2>{e(section["title"])}</h2><p class="lead">{e(section["lead"])}</p>')
        for b in section['blocks']:
            if b['kind']=='p':parts.append('<p>'+e(b['text'])+'</p>')
            elif b['kind']=='h':parts.append('<h3>'+e(b['text'])+'</h3>')
            elif b['kind']=='list':parts.append('<ul>'+''.join('<li>'+e(v)+'</li>' for v in b['items'])+'</ul>')
            elif b['kind']=='source':parts.append(f'<p class="source"><a href="{e(b["url"],quote=True)}">{e(b["text"])}</a></p>')
            elif b['kind']=='table':parts.append('<table><thead><tr>'+''.join('<th scope="col">'+e(v)+'</th>' for v in b['headers'])+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(v)+'</td>' for v in r)+'</tr>' for r in b['rows'])+'</tbody></table>')
            elif b['kind']=='figure':
                data=base64.b64encode((FIGURES/(b['name']+'.png')).read_bytes()).decode()
                parts.append(f'<figure><img src="data:image/png;base64,{data}" alt="{e(b["caption"],quote=True)}" tabindex="0" role="button" aria-label="{e(b["caption"],quote=True)} 크게 보기"><figcaption>{e(b["caption"])}</figcaption></figure>')
        parts.append('</section>')
    parts.append('<p class="source">사진과 사진의 가공본은 CC BY-NC-SA 4.0 조건으로 사용합니다. 크기 조정, 확대와 정답 박스를 적용했습니다. <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">사용 조건</a></p></main><dialog aria-label="사진 확대"><button type="button">닫기</button><img alt=""></dialog>')
    parts.append("<script>const dialog=document.querySelector('dialog');const large=dialog.querySelector('img');const close=dialog.querySelector('button');for(const image of document.querySelectorAll('figure img')){const open=()=>{large.src=image.src;large.alt=image.alt;dialog.showModal()};image.addEventListener('click',open);image.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open()}})}close.addEventListener('click',()=>dialog.close());dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});</script></body></html>")
    output=HERE/(STEM+'.html');output.write_text(''.join(parts),encoding='utf-8',newline='\n')
    return output


def write_sources():
    acquisition=json.loads((DATA/'manifest.json').read_text(encoding='utf-8'))
    records=[e for e in acquisition['examples'] if e['sample_id'] in SAMPLES.values()]
    source={'dataset':'KSDD2','source_page':acquisition['source_page'],'dataset_zip':acquisition['dataset_zip'],'split':'train',
            'attribution':'Kolektor Group d.o.o.; ViCoS Lab; Bozic, Tabernik and Skocaj 2021 Mixed supervision for surface-defect detection',
            'license':'CC BY-NC-SA 4.0','license_url':acquisition['license_url'],'examples':records,
            'transformations':['Display scaling','Aspect-preserving letterbox example','Zoom crop','Bounding box from supplied ground-truth mask'],
            'annotation_scope':'Supplied dataset annotation, not DINOv3 prediction','actual_model_results':False,
            'bytes_retrieved':acquisition['bytes_read'],'archive_bytes':acquisition['whole_zip_bytes']}
    (HERE/'sources.json').write_text(json.dumps(source,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')


if __name__=='__main__':
    make_figures();outputs=[build_docx(),build_html()];write_sources()
    (HERE/'brief_content.json').write_text(json.dumps(CONTENT,ensure_ascii=False,indent=2),encoding='utf-8',newline='\n')
    prose=''.join(s['lead']+''.join(b.get('text','')+b.get('caption','')+''.join(b.get('items',[])) for b in s['blocks']) for s in CONTENT)
    print(json.dumps({'outputs':[str(p) for p in outputs],'sections':len(CONTENT),'figures':len(list(FIGURES.glob('*.png'))),'prose_characters':len(prose)},ensure_ascii=False))
