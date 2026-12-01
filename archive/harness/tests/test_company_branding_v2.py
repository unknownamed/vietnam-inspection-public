"""Focused CPU presentation checks; no model, SSH, credentials or GPU calls."""
from pathlib import Path
import hashlib,json,tempfile,unittest

from fastapi import FastAPI
from fastapi.responses import HTMLResponse,Response
from fastapi.testclient import TestClient

from mnc_harness.company_branding_v2 import brand_html,install_company_branding,STYLE,MARKER
from mnc_harness.company_branding_v1 import LOGO,LOGO_SHA256
from mnc_harness.dino7b_branded_reference_api_v6 import validate_registration,MODEL_FREEZE_SHA,ROOT

HEADER='<html><head></head><body><header class="document-header"><div><h1>검사 보고서 · Báo cáo kiểm tra</h1></div></header>'
FOOTER='</body></html>'


class CompanyPresentationTests(unittest.TestCase):
    def test_original_company_logo_identity(self):
        self.assertEqual(hashlib.sha256(LOGO.read_bytes()).hexdigest(),LOGO_SHA256)
        self.assertEqual(len(LOGO.read_bytes()),3911)

    def test_home_and_report_add_exact_logo_once(self):
        for header in [HEADER,'<html><head></head><body><span class="brand-name">M&amp;C</span>']:
            html=brand_html(header+FOOTER)
            self.assertIn(MARKER,html)
            self.assertEqual(html.count('alt="M&amp;C Electronics"'),1)
            self.assertEqual(brand_html(html),html)

    def test_brand_colors_do_not_override_roi_meaning(self):
        for color in ['#E35929','#231F20','#B94014']:
            self.assertIn(color,STYLE)
        self.assertNotIn('.inspection-roi{',STYLE)
        self.assertNotIn('.defect-suspect{',STYLE)
        svg='<svg><rect class="inspection-roi" stroke="#1976ad" stroke-dasharray="7 4"/><rect class="defect-suspect" stroke="#bd3f3f"/></svg>'
        self.assertIn(svg,brand_html(HEADER+svg+FOOTER))

    def test_empty_or_placeholder_sections_hidden_required_scope_retained(self):
        body=('<section><h3>원인 후보</h3><p>근거 없음</p></section>'
              '<section><h3>조치 권고</h3><ul></ul></section>'
              '<section><h3>Nguyên nhân</h3><p>Chưa xác định</p></section>'
              '<p>공장 성능 미검증 · 작업자 확정 필요</p>'
              '<p>Chưa kiểm chứng tại nhà máy · Cần người vận hành xác nhận</p>'
              '<section><h3>관찰 내용</h3><p>기준 초과 패치가 없습니다.</p></section>')
        html=brand_html(HEADER+body+FOOTER)
        for text in ['원인 후보','조치 권고','Nguyên nhân','근거 없음','Chưa xác định']:
            self.assertNotIn(text,html)
        self.assertIn('공장 성능 미검증 · 작업자 확정 필요',html)
        self.assertIn('Chưa kiểm chứng tại nhà máy',html)
        self.assertIn('기준 초과 패치가 없습니다.',html)

    def test_html_middleware_preserves_json_headers_and_other_routes(self):
        app=FastAPI()
        @app.get('/')
        def home():return HTMLResponse('<html><head></head><body><span class="brand-name">M&amp;C</span></body></html>')
        @app.get('/api/inspections/id/report')
        def report():return HTMLResponse(HEADER+'<p>정상 참조32 · CAL64 · 점수0.099228</p>'+FOOTER)
        @app.get('/api/config')
        def config():return Response(b'{"confidence":null,"is_defect":false,"score":0.09922802448272705}',media_type='application/json',headers={'X-Original':'kept'})
        @app.get('/unrelated')
        def unrelated():return HTMLResponse(HEADER+FOOTER)
        original_config=b'{"confidence":null,"is_defect":false,"score":0.09922802448272705}'
        install_company_branding(app);install_company_branding(app)
        client=TestClient(app)
        value=client.get('/api/config')
        self.assertEqual(value.content,original_config)
        self.assertEqual(value.headers['x-original'],'kept')
        self.assertNotIn(MARKER,client.get('/unrelated').text)
        for path in ['/','/api/inspections/id/report']:
            response=client.get(path)
            self.assertIn(MARKER,response.text)
            self.assertEqual(int(response.headers['content-length']),len(response.content))
            self.assertEqual(response.text.count('alt="M&amp;C Electronics"'),1)

    def test_error_response_not_changed(self):
        app=FastAPI()
        @app.get('/')
        def home():return HTMLResponse(HEADER+FOOTER,status_code=409)
        install_company_branding(app)
        value=TestClient(app).get('/')
        self.assertEqual(value.status_code,409);self.assertNotIn(MARKER,value.text)

    def test_presentation_registration_link_and_source_mutation_rejection(self):
        source=ROOT/'qa-output/dino-7B-reference-review-api-v5/source-freeze-v5.json'
        expected=[
            'mnc_harness/company_branding_v1.py','mnc_harness/company_branding_v2.py',
            'mnc_harness/branding_static/SOURCE.json','mnc_harness/branding_static/mnc-electronics-logo.png',
            'mnc_harness/dino7b_branded_reference_api_v6.py',
            'mnc_harness/roi_inspection_static/company-display-overlay-v2.js',
            'tools/run-dino7b-branded-development-api-v6.py',
        ]
        pins=[]
        for name in expected:
            raw=(ROOT/name).read_bytes();pins.append({'path':name,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
        document={'review_state':'presentation_frozen_for_display_checks',
            'role':'HTML_presentation_only_not_model_registration',
            'model_execution_source_freeze':{'sha256':MODEL_FREEZE_SHA},
            'new_model_forwards':0,'new_optimizer_updates':0,'presentation_source_pins':pins}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'presentation.json';path.write_text(json.dumps(document),encoding='utf-8')
            self.assertEqual(validate_registration(source,path)['presentation_source_pins'],pins)
            document['presentation_source_pins'][0]['sha256']='0'*64
            path.write_text(json.dumps(document),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'presentation_frozen_source_changed'):
                validate_registration(source,path)


if __name__=='__main__':unittest.main()
