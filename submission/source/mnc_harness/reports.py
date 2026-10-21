"""Self-contained, revision-specific inspection reports with no inferred claims."""

import base64
from datetime import timedelta, timezone
from html import escape

from .catalog import defect_label, family_label, terminology_label, MATERIALS, PROCESSES
from .contracts import Inspection

TEXT = {
    "ko": {
        "title": "부품 불량 분석 보고서", "record": "검사 번호", "part": "품번", "family": "제품 분류",
        "process": "공정", "operator": "등록자", "reviewer": "검토자", "date": "등록 시각", "revision": "검토 차수",
        "decision": "검토 결과", "pending": "검토 대기", "ok": "OK · 적합", "ng": "NG · 부적합", "hold": "판정 보류",
        "photo": "검사 이미지", "area": "의심 영역", "type": "결함 유형", "confidence": "검증 신뢰도",
        "observation": "관찰 내용", "evidence": "판정 근거", "cause": "원인 후보", "action": "조치 권고",
        "note": "검토 의견", "source": "참조", "model": "검사 모델", "manual": "작업자 표시", "machine": "모델 검출", "calibration": "신뢰도 검증 자료", "scope": "적용 제품 분류",
        "confirmed": "검토 확정", "draft": "검토 중", "footer": "검사 결과는 표시된 검토 차수에 해당합니다.",
    },
    "vi": {
        "title": "Báo cáo phân tích lỗi chi tiết", "record": "Mã kiểm tra", "part": "Mã chi tiết", "family": "Nhóm sản phẩm",
        "process": "Công đoạn", "operator": "Người đăng ký", "reviewer": "Người xác nhận", "date": "Thời gian đăng ký", "revision": "Lần xem xét",
        "decision": "Kết quả xem xét", "pending": "Chờ xem xét", "ok": "OK · Đạt", "ng": "NG · Không đạt", "hold": "Chờ xác minh",
        "photo": "Ảnh kiểm tra", "area": "Vùng nghi vấn", "type": "Loại lỗi", "confidence": "Độ tin cậy đã kiểm chứng",
        "observation": "Đặc điểm quan sát", "evidence": "Căn cứ đánh giá", "cause": "Nguyên nhân có thể", "action": "Khuyến nghị xử lý",
        "note": "Ý kiến xem xét", "source": "Tham chiếu", "model": "Mô hình kiểm tra", "manual": "Vùng do người dùng đánh dấu", "machine": "Vùng mô hình phát hiện", "calibration": "Hồ sơ kiểm chứng độ tin cậy", "scope": "Nhóm sản phẩm áp dụng",
        "confirmed": "Đã xác nhận", "draft": "Đang xem xét", "footer": "Kết quả tương ứng với lần xem xét ghi trên báo cáo.",
    },
}


def render_report(inspection: Inspection, image_bytes: bytes, language: str, *, family_labels=None, validation_note=None) -> str:
    if language not in TEXT:
        raise ValueError("Unsupported report language")
    t = TEXT[language]
    h = lambda value: escape(str(value), quote=True)
    record = inspection
    status = t["confirmed"] if record.status == "reviewed" else t["draft"]
    meta = [(t["record"], "MNC-" + record.id[:8].upper()), (t["part"], record.part_number)]
    if record.product_family != "unspecified":
        meta.append((t["family"], (family_labels or {}).get(record.product_family, family_label(record.product_family, language))))
    if validation_note:
        meta.append(("검증 범위" if language == "ko" else "Phạm vi kiểm chứng", validation_note))
    if record.material != "unspecified":
        meta.append(("소재 분류" if language == "ko" else "Phân loại vật liệu",
                     terminology_label(MATERIALS, record.material, language)))
    display_date = record.created_at.astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M (UTC+09:00)")
    process = terminology_label(PROCESSES, record.process, language) if record.process and record.process != "unspecified" else ""
    meta.extend([(t["process"], process), (t["operator"], record.operator), (t["reviewer"], record.reviewer), (t["date"], display_date), (t["revision"], record.revision)])
    if record.model_id:
        meta.append((t["model"], f"{record.model_id} · {record.model_version}"))
    metadata = "".join(f"<div><dt>{h(label)}</dt><dd>{h(value)}</dd></div>" for label, value in meta if value is not None and str(value).strip())
    rectangles = []
    findings = []
    for number, item in enumerate(record.findings, 1):
        b = item.box
        x, y, width, height = (b.x * record.image_width, b.y * record.image_height, b.width * record.image_width, b.height * record.image_height)
        label_size = max(record.image_width, record.image_height) / 40
        label_x = min(x, record.image_width - label_size * 1.9)
        label_y = max(0, y - label_size * 1.5)
        rectangles.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}"/><rect style="fill:white;stroke:none" x="{label_x:.2f}" y="{label_y:.2f}" width="{label_size * 1.9:.2f}" height="{label_size * 1.4:.2f}"/><text style="font-size:{label_size:.2f}px;stroke:none" x="{label_x + label_size / 4:.2f}" y="{label_y + label_size * 1.05:.2f}">{number:02d}</text>')
        confidence = ""
        if item.confidence is not None and item.confidence.value > 0:
            confidence = f'<span class="confidence">{h(t["confidence"])} {item.confidence.value:.1%}</span>'
        content = []
        if item.confidence is not None and item.confidence.value > 0:
            content.append(f'<details><summary>{h(t["calibration"])}</summary><p>{h(item.confidence.calibration_id)}</p><p>{h(t["scope"])}: {h(", ".join(family_label(key, language) for key in item.confidence.product_families))}</p></details>')
        if item.observation:
            content.append(f'<section><h3>{h(t["observation"])}</h3><p>{h(item.observation)}</p></section>')
        if item.evidence:
            sources = []
            for evidence in item.evidence:
                title = h(evidence.title_translations.get(language, evidence.title))
                if evidence.source_url:
                    title = f'<a href="{h(evidence.source_url)}" rel="noopener noreferrer">{title}</a>'
                excerpt_text = evidence.excerpt_translations.get(language, evidence.excerpt)
                excerpt = f'<p>{h(excerpt_text)}</p>' if excerpt_text else ""
                sources.append(f'<li><strong>{title}</strong>{excerpt}</li>')
            content.append(f'<section><h3>{h(t["evidence"])}</h3><ul>{"".join(sources)}</ul></section>')
        for field, label in [(item.cause_candidates, "cause"), (item.recommended_actions, "action")]:
            if field:
                evidence_index = {entry.id: entry.title_translations.get(language, entry.title) for entry in item.evidence}
                claims = "".join(f'<li><p>{h(claim.text_translations.get(language, claim.text))}</p><small>{h(t["source"])}: {h(", ".join(evidence_index[key] for key in claim.evidence_ids))}</small></li>' for claim in field)
                content.append(f'<section><h3>{h(t[label])}</h3><ul>{claims}</ul></section>')
        origin = t["manual"] if item.origin == "operator" else t["machine"]
        findings.append(f'<article class="finding"><header><div><span class="number">{number:02d}</span><h2>{h(defect_label(item.defect_type, language))}</h2></div><span class="origin">{h(origin)}</span></header>{confidence}{"".join(content)}</article>')
    photo = base64.b64encode(image_bytes).decode("ascii")
    note = f'<section class="review-note"><h2>{h(t["note"])}</h2><p>{h(record.review_note)}</p></section>' if record.review_note else ""
    return f'''<!doctype html>
<html lang="{language}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{h(t["title"])} · MNC-{h(record.id[:8].upper())}</title>
<style>
:root{{font-family:Arial,"Malgun Gothic",sans-serif;color:#182c43;background:#e9eef2;font-size:13px}}*{{box-sizing:border-box}}body{{margin:0}}main{{max-width:1000px;margin:32px auto;background:#fff;padding:40px 44px}}.document-header{{display:flex;justify-content:space-between;align-items:flex-start;border-top:5px solid #152f45;border-bottom:1px solid #d7e0e6;padding:22px 0}}.brand{{font-size:13px;font-weight:700;letter-spacing:.13em;color:#14776f}}h1{{font-size:25px;margin:10px 0 0;line-height:1.4}}.state{{font-size:12px;border:1px solid #a9bcc6;padding:8px 12px;border-radius:3px}}.meta{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px 25px;padding:24px 0}}dt{{font-size:11px;color:#637787;margin-bottom:5px}}dd{{margin:0;font-weight:600;overflow-wrap:anywhere}}.decision{{display:flex;justify-content:space-between;align-items:center;border:1px solid #d7e0e6;background:#f7f9fb;padding:16px 18px;margin-bottom:24px}}.decision strong{{font-size:18px}}h2{{font-size:15px;margin:0}}.photo{{position:relative;max-width:760px;margin:14px auto 26px}}.photo img{{width:100%;display:block;max-height:600px;object-fit:contain}}.photo svg{{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}}svg rect{{fill:#d68a1712;stroke:#b86104;stroke-width:2;vector-effect:non-scaling-stroke}}svg text{{fill:#9b4c00;font-family:Arial;font-weight:bold;font-size:22px;paint-order:stroke;stroke:white;stroke-width:4px;stroke-linejoin:round}}.finding{{border:1px solid #d7e0e6;margin-bottom:16px;padding:18px 20px;break-inside:avoid}}.finding header{{display:flex;justify-content:space-between;align-items:center;gap:12px}}.finding header div{{display:flex;align-items:center;gap:12px}}.number{{color:#14776f;font-weight:700}}.origin,small{{font-size:11px;color:#607687}}.confidence{{display:inline-block;margin-top:12px;font-size:12px;color:#14776f}}section{{margin-top:15px}}h3{{font-size:11px;color:#607687;margin:0 0 6px}}p{{margin:4px 0;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere}}ul{{padding-left:18px;margin:5px 0}}li{{margin-bottom:7px}}a{{color:#14776f;text-decoration:none}}.review-note{{border-top:1px solid #d7e0e6;padding-top:20px}}footer{{font-size:10px;color:#6b7b88;border-top:1px solid #d7e0e6;margin-top:28px;padding-top:12px;display:flex;justify-content:space-between;gap:15px}}@page{{size:A4;margin:13mm}}@media print{{:root{{background:white;font-size:11px}}main{{padding:0;margin:0;max-width:none}}.photo img{{max-height:110mm}}h1{{font-size:21px}}.meta{{gap:12px}}.finding{{padding:12px 16px}}a{{color:inherit}}}}@media(max-width:600px){{main{{margin:0;padding:20px}}.meta{{grid-template-columns:repeat(2,1fr)}}h1{{font-size:20px}}}}
</style></head><body><main>
<header class="document-header"><div><span class="brand">M&amp;C · QUALITY INSPECTION</span><h1>{h(t["title"])}</h1></div><span class="state">{h(status)}</span></header>
<dl class="meta">{metadata}</dl><div class="decision"><span>{h(t["decision"])}</span><strong>{h(t[record.review_decision])}</strong></div>
<h2>{h(t["photo"])}</h2><div class="photo"><img alt="{h(t["photo"])}" src="data:image/png;base64,{photo}"><svg aria-label="{h(t["area"])}" viewBox="0 0 {record.image_width} {record.image_height}" preserveAspectRatio="xMidYMid meet">{"".join(rectangles)}</svg></div>
{"".join(findings)}{note}<footer><span>{h(t["footer"])}</span><span>MNC-{h(record.id[:8].upper())} · R{record.revision}</span></footer>
</main></body></html>'''
