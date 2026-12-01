# 외관 검사 에이전트 개발 패키지

베트남 제조 품질 해커톤 주제 1을 위한 **개발 명세와 실행 가능한 시작 코드**입니다. 정상 이미지의 동결 DINO 특징으로 의심 부위를 찾고 검수자가 유형과 보고서를 확인하는 방향입니다.

현재 완료한 공장 서비스가 아닙니다. 실제 모델 정확도, 새 이미지 업로드 API, 권한별 사용자 인증, 현지 용어 승인과 서버 배포는 후속 개발입니다. 실제 이미지와 모델 없이 가짜 성능을 생성하지 않습니다.

## 개발 문서

- [전체 개발 명세 HTML](docs/주제1_개발명세서_20261008.html)
- [전체 개발 명세 Word](docs/주제1_개발명세서_20261008.docx)
- [초기 실행 안내](START_HERE.txt)
- [오픈소스 조사와 선택 이유](docs/open_source_choices.json)
- [작업 순서와 완료 조건](records/tasks.json)
- [결정 기록](records/decisions.jsonl)

## 실행

Python 3.12 프로젝트 환경을 만들고 `requirements-core.txt`를 설치합니다. GPU 실험에는 공식 조합의 torch/torchvision 및 로컬 DINO 코드와 허가된 가중치가 별도로 필요합니다. 자세한 설치 명령은 명세 15장에 있습니다.

```powershell
python -m unittest discover -s tests -v
python tests/ui_smoke.py
python harness.py --config configs/dinov3.json --stage audit
python harness.py --config configs/dinov3.json --stage preflight
python harness.py --config configs/dinov3.json --stage run
python harness.py --config configs/dinov3.json --stage locale
python -m streamlit run app.py --server.address 127.0.0.1
```

`run`은 validation까지만 평가합니다. 모델 선택을 기록한 후 `test` 명령에 `--release-note`로 이유를 남깁니다. 다른 설정으로 같은 test를 다시 개방하는 것을 초기 하네스가 차단합니다. 실패는 FAILED로 기록합니다.

## 번역 검수

한국어·영어·베트남어 파일은 `locales/`에 있습니다. 검수 화면에는 검사에 필요한 짧은 표현만 사용합니다. 구조 PASS와 의미 검수 승인은 다른 상태입니다.

`locale_harness.py`는 언어별 언어 검수와 업무 검수 6개 역할 입력을 생성합니다. 선택적 `role_runner.py`는 별도로 띄운 로컬 llama.cpp 호환 서버에 순차 요청합니다.

```powershell
python role_runner.py --endpoint http://127.0.0.1:8080 --model-id ACTUAL_MODEL_AND_REVISION --language all
```

모델 ID, 프롬프트 해시, 입력 해시, 수정안과 이유 및 실패를 보존합니다. 같은 모델의 역할 분리가 실제 독립적 검수 능력을 증명하지는 않습니다. 베트남 현장 업무 용어는 현지 검수자의 확인 기록을 요구합니다. 현재 번역은 초안입니다.

## 기록과 배포

실험 설정, 데이터·코드·체크포인트 해시, 지표와 상태는 `runs/`에 저장합니다. 사람의 수정과 보고서는 UI 시작 코드에서 로컬 SQLite에 저장합니다. 최종 제품 스키마 이관과 인증은 명세의 T07 작업입니다.

개발 PC, 연구실 서버와 현장 오프라인 노트북은 별도 실행 모드입니다. 서버 해외 접근, HTTPS·인증·권한, 새 환경 시작과 백업 복구는 배포 전에 실제 검증합니다. 현재 UI는 localhost 개발용입니다.

## 데이터와 코드 범위

KSDD2 원본과 마스크는 공식 배포처에서 확보합니다. 연구 공개 자료를 기업 자체 데이터처럼 설명하지 않습니다. 비상업적 데이터의 실제 상업적 사용은 해당 사용 조건을 충족해야 합니다.

저장소에는 자체 코드·스키마·번역 초안·개발 문서만 포함합니다. 데이터, 가중치, 계정 정보, 개인 대화와 대회 원문은 포함하지 않습니다. 제3자 코드를 복사해 포함하지 않았습니다. 프로젝트 코드의 별도 재배포 라이선스는 소유자가 결정할 때까지 지정하지 않습니다.
