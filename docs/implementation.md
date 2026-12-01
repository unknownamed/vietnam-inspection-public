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

## 원본별 통합 범위

[이전 개발 기록](history/README.md)에서 초기 기획, 후보 모델 비교, 검수 흐름 수정, 배포와 발표까지 네 저장소의 변경 110개를 볼 수 있습니다. 하네스와 배포용 저장소의 각 단계에는 공개한 파일의 변경분과 원래 커밋을 대조할 번호가 있습니다.

| 원본 저장소 | 공개본에 담은 내용 |
| --- | --- |
| [vietnam-inspection-agent](../prototype) | 초기 앱, 기획서, 개발 명세, 데이터 출처, 테스트를 포함한 기본 브랜치 전체 68개 파일과 커밋 이력 |
| [mnc-inspection-showcase](../archive/showcase) | 최종 제출 코드·다국어 안내·샘플·녹화 영상·평가 자료를 포함한 기본 브랜치 전체 334개 파일과 커밋 이력 |
| [mnc-inspection-release](../archive/release) | 사용 안내, 화면 녹화, 자료 출처를 포함한 기본 브랜치 전체 25개 파일 |
| [mnc-inspection-harness](../archive/harness) | 검사 코드·후보 모델 설정·테스트·개발 문서 2,008개. [기능별 개발 자료 안내](../archive/harness/README.md). 영역 계산 코드와 테스트는 [geometry](../geometry)에도 수록 |

팀 실험은 [공개 데이터 분류 결과](../README.md#무엇을-실험했나요)에서, 검수 흐름은 [한국어 시연](demo/inspection-ko.mp4)과 [시연 보고서](demo/report-ko.pdf)에서 확인할 수 있습니다. 팀 비공개 소스와 모델 가중치는 공개 배포 범위에서 제외했습니다. 아래 발표 자료는 공개 샘플을 사용한 대회 시연입니다.

[제출 코드·발표 녹화 원본 다운로드](https://github.com/unknownamed/vietnam-inspection-public/releases/tag/final009) · [하네스 연결 도구](https://github.com/unknownamed/vietnam-inspection-public/releases/tag/mnc-local-integrated-candidate24-ui58-guide26) · [검수 화면 녹화](https://github.com/unknownamed/vietnam-inspection-public/releases/tag/mnc-local-submission-v1) · [검수 절차 도식](demo/inspection-flow.svg) · [사진 이용 조건](demo/sample-source.md)

현재 안내의 다운로드 링크는 이 공개 저장소의 릴리스로 연결됩니다. 제출 당시 문서와 파일 목록을 그대로 대조하려면 [최종 제출본](https://github.com/unknownamed/vietnam-inspection-public/tree/86116d4571fa681afab3f5638fdbbe9135aae081)과 [당시 배포 안내](https://github.com/unknownamed/vietnam-inspection-public/tree/b42e108/archive/release)를 확인하세요.
