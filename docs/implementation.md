# 검사 구현과 테스트

브라우저에서 발표 시연을 보려면 [시연 페이지](../demo/demo.html)를 로컬에서 여세요. 준비된 공개 샘플로 사진 선택부터 PDF 저장까지 진행할 수 있습니다.

## 초기 앱

[prototype](../prototype)은 대회 초기의 Python 구현입니다. [데이터 분할](../prototype/data_adapter.py), [기준 특징과 입력 특징의 거리 계산](../prototype/core.py), [언어별 표시 문구](../prototype/locales), [번역 검토 규칙](../prototype/locale_harness.py)을 확인할 수 있습니다. 모델을 직접 실행하려면 설정에 맞는 데이터와 가중치를 별도로 준비해야 합니다.

아래 테스트는 임시로 만든 사진을 사용합니다. 프로젝트 루트에서 다음 명령으로 전처리 좌표 복원, 데이터 분할 중복 감지, 최근접 특징 탐색, 다국어 문구 검사를 실행할 수 있습니다.

```shell
cd prototype
python -m pip install numpy Pillow jsonschema
python -m unittest discover -s tests
```

## 검사 영역

[영역 계산 코드](../geometry/mnc_harness/dino_surface_geometry_v1.py)와 [테스트](../geometry/tests/test_dino_surface_geometry_v1.py)는 통합 검사 하네스에서 가져왔습니다. 프로젝트 루트에서 다음 명령을 실행하면 Python 표준 라이브러리만으로 검사할 수 있습니다.

```shell
cd geometry
python -m unittest discover -s tests
```

초기 앱, 통합 하네스의 영역 계산, 배포 안내의 검수 절차, 최종 발표의 다국어 보고서를 함께 수록했습니다. 현장 원본 사진·가중치·내부 설치 패키지는 비공개 자료입니다.
