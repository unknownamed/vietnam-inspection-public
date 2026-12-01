"""New qualitative presentation, never edits a sealed result or authored Rn.

Only frozen projector type labels can select a group. Possible mechanisms are
predictions, not an observed manufacturing process, physical damage or certainty.
"""
from html import escape

LABELS = {
 'ko': {'긁힘·마모 계열': 1, '찍힘·돌출 형상 계열': 2, '변색·잉크 등 색차 계열': 3},
 'vi': {'Nhóm vết xước · mài mòn': 1, 'Nhóm dấu dập · gồ': 2, 'Nhóm khác màu, gồm đổi màu · mực': 3},
}
CONTENT = {
 'ko': {
  1: ('표면이 다른 물체와 접촉하거나 마찰하면서 자국이 생겼을 가능성이 있습니다.',
      '조명 방향을 바꿔 자국의 연속성과 표면 상태를 확대 확인하고, 실제 접촉 가능한 지그·공구·이송부의 마모와 이물 부착 여부를 점검하세요.'),
  2: ('취급·이송 중 국부 접촉이나 충격으로 표면 모양이 달라졌을 가능성이 있습니다.',
      '비스듬한 조명과 확대 관찰로 음영·높이 차이를 확인하고, 필요하면 허용된 치수 검사로 형상 변화를 확인하세요. 취급·고정 부위의 접촉 흔적도 확인하세요.'),
  3: ('표면의 잉크·부착물·표면 상태 차이 또는 조명 반사로 색차가 나타났을 수 있습니다.',
      '같은 촬영 조건에서 기준 사진과 비교하고 반사 방향을 바꿔 확인하세요. 실제 부착물이 의심되면 해당 표면에 허용된 확인·세정 절차를 적용하세요.'),
 },
 'vi': {
  1: ('Dấu có thể hình thành khi bề mặt tiếp xúc hoặc ma sát với vật khác.',
      'Đổi hướng chiếu sáng và phóng đại để kiểm tra tính liên tục của dấu và trạng thái bề mặt; kiểm tra mòn hoặc vật bám trên đồ gá, dụng cụ và bộ phận vận chuyển có thể tiếp xúc thực tế.'),
  2: ('Tiếp xúc cục bộ hoặc va chạm khi thao tác, vận chuyển có thể làm thay đổi hình dạng bề mặt.',
      'Quan sát phóng đại với ánh sáng xiên để kiểm tra bóng và chênh lệch độ cao; nếu cần, đo kích thước theo quy trình được phép. Kiểm tra dấu tiếp xúc tại vị trí giữ và thao tác.'),
  3: ('Chênh lệch màu có thể liên quan đến mực, vật bám, trạng thái bề mặt hoặc phản xạ ánh sáng.',
      'So sánh với ảnh chuẩn trong cùng điều kiện và đổi hướng phản xạ. Nếu nghi có vật bám, dùng quy trình kiểm tra hoặc làm sạch được phép cho bề mặt đó.'),
 },
}


def render_components(projected, language):
    if language not in ('ko','vi'): raise ValueError('concise_language')
    e=lambda x:escape(str(x),quote=True);ko=language=='ko';chunks=[]
    for region in projected['regions']:
        items=[v for v in region['components']if v['type']is not None]
        if not items: continue
        chunks.append('<h4>'+e(str(region['number'])+' · '+region['name'])+'</h4>')
        for item in items:
            code=LABELS[language].get(item['type'])
            if code is None: raise ValueError('concise_exact_sealed_type_label')
            cause,action=CONTENT[language][code]
            chunks+=['<p><strong>'+('유형'if ko else'Loại lỗi')+':</strong> '+e(item['type'])+'</p>',
                     '<p><strong>'+('원인'if ko else'Nguyên nhân')+':</strong> '+e(cause)+'</p>',
                     '<p><strong>'+('조치'if ko else'Biện pháp')+':</strong> '+e(action)+'</p>']
    return '<section class="Team15-detected-components">'+''.join(chunks)+'</section>'if chunks else ''


def concise_fragment(html,language):
    """Change only known headings; preserve authored sentences/time/source/limits."""
    pairs=({'지원 유형':'유형','검토 순서':'조치','문헌상 검토 후보':'원인','검토자가 설계한 확인 제안':'조치',
            '비파괴 광학 확인 제안':'조치','작업자 관찰 · 긁힘·마모 검토':'긁힘·마모',
            '유형 모델 예측: 긁힘·마모 계열':'유형: 긁힘·마모 계열'}if language=='ko'else
           {'Các loại được hỗ trợ':'Loại lỗi','Các bước xem xét':'Biện pháp',
            'Khả năng cần xem xét theo tài liệu':'Nguyên nhân','Đề xuất kiểm tra của người rà soát':'Biện pháp',
            'Đề xuất kiểm tra quang học không phá hủy':'Biện pháp',
            'Quan sát của người vận hành · xem xét vết xước, mài mòn':'Vết xước, mài mòn',
            'Dự đoán loại của mô hình: nhóm vết xước, mài mòn':'Loại lỗi: nhóm vết xước, mài mòn'})
    # Exact literal replacement is presentation only; source DTOs and Rn bytes
    # are untouched. Known citations and operator-declared test notices remain.
    for before,after in pairs.items():
        for tag in ('h2','h3','h4'):
            html=html.replace('<'+tag+'>'+escape(before)+'</'+tag+'>','<'+tag+'>'+escape(after)+'</'+tag+'>')
    return html
