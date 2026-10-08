# 사진으로 보는 외관 검사 핵심 기획

- [핵심 기획서 읽기](주제1_사진중심_핵심기획서_20261008.html)
- [Word 핵심 기획서](주제1_사진중심_핵심기획서_20261008.docx)

데이터와 사진 → 처리와 DINOv3 원리 → 검수와 보고서의 세 단계만 설명합니다. HTML에서 그림을 누르면 크게 볼 수 있습니다.

실제 KSDD2 학습용 사진 11009, 12071, 11612를 사용합니다. 정답 박스는 데이터 제공자의 마스크에서 얻었습니다. 실제 AI 탐지 결과는 아직 검증 전입니다.

사진과 사진의 가공본은 Kolektor Group 및 ViCoS Lab의 KSDD2 자료이며 CC BY-NC-SA 4.0 조건을 따릅니다. 원본의 크기 조정, 확대, 제공된 정답 위치 표시를 적용했습니다. 출처와 개별 파일 해시는 `sources.json`에 기록합니다.

- [KSDD2 공식 배포처](https://www.vicos.si/resources/kolektorsdd2/)
- [사진 사용 조건](https://creativecommons.org/licenses/by-nc-sa/4.0/)

`build_brief.py`는 같은 본문으로 Word와 오프라인 HTML을 만듭니다. 원본 사진은 Git에서 제외된 `data/document_examples/ksdd2/`에서 읽습니다. `acquire_examples.py`는 공식 데이터 ZIP의 일부 바이트만 읽어 사진 예시를 확보합니다. 저장소에는 전체 데이터셋을 넣지 않았습니다.
