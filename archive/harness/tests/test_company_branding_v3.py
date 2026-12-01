"""Only changed renderer-wording conditions; reuse frozen v2 seven checks."""
from pathlib import Path
import re,unittest

from mnc_harness.company_branding_v3 import brand_html,MARKER,TEXT


class FixedReportWordingTests(unittest.TestCase):
    def report(self,lang):
        path=Path(__file__).resolve().parents[1]/f'qa-output/dino-7B-reference-review-api-v5/{lang}-confirmed-report-v5.html'
        return path.read_text(encoding='utf-8')

    def test_known_metadata_header_title_and_scope_only_KO_VI(self):
        for lang in ('ko','vi'):
            original=self.report(lang);text=TEXT[lang];html=brand_html(original)
            self.assertIn(MARKER,html);self.assertEqual(brand_html(html),html)
            self.assertNotIn(text['other_row'],re.search(r'<dl class="meta">.*?</dl>',html,re.S).group(0))
            self.assertIn('<h1>'+text['title']+'</h1>',html)
            self.assertIn('M&amp;C · '+text['brand'],html)
            self.assertNotIn('QUALITY INSPECTION',html)
            self.assertIn('<p>'+text['scope']+'</p>',html)
            self.assertNotIn(text['tails'][0],html)
            retained=('공장 성능 미검증' if lang=='ko' else 'Chưa kiểm chứng tại nhà máy')
            self.assertIn(retained,re.search(r'<dl class="meta">.*?</dl>',html,re.S).group(0))
            self.assertIn('0.099228',html);self.assertIn('0.162223',html)

    def test_free_observation_and_review_text_not_globally_replaced(self):
        for lang in ('ko','vi'):
            text=TEXT[lang]
            user='<section class="review-note"><h2>작업자 메모</h2><p>'+text['old_title']+' · QUALITY INSPECTION · '+text['scope']+text['tails'][0]+'</p></section>'
            html=brand_html(self.report(lang).replace('</main>',user+'</main>',1))
            self.assertIn(user,html)

    def test_other_non_renderer_content_and_required_notice_preserved(self):
        fragment=('<html lang="ko"><head></head><body><span class="brand-name">M&amp;C</span>'
            '<div><dt>제품 분류</dt><dd>기타</dd></div>'
            '<p>불량 유형·원인·현장 성능은 검증하지 않았습니다.</p>'
            '<p>검사 영역을 확정하십시오. 공장 성능 미검증.</p></body></html>')
        html=brand_html(fragment)
        self.assertIn('<div><dt>제품 분류</dt><dd>기타</dd></div>',html)
        self.assertIn('<p>불량 유형·원인·현장 성능은 검증하지 않았습니다.</p>',html)
        self.assertIn('<p>검사 영역을 확정하십시오. 공장 성능 미검증.</p>',html)


if __name__=='__main__':unittest.main()
