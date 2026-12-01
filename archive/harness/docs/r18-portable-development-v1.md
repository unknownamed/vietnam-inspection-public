# R18 개발용 검사 묶음

RT-DETR-R18 저장물 1,000회의 모델 파라미터만 포함하는 내부 개발용 묶음입니다. 한국어·베트남어 화면, 수동 검사 영역, 실제 CPU 분석, 영역별 검토와 보고서를 제공합니다. 검사 영역은 불량 정답이 아닙니다. 모델 점수는 보정된 불량 확률이 아닙니다.

기존 공개 개발 평가의 검출은 35/35, 정상 오탐은 23/122입니다. 오탐률 2% 목표에 미달합니다. 이 평가는 검사 영역의 정확도, 독립 최종 시험, 현장 성능, 모든 제품군 지원을 입증하지 않습니다.

호환되는 기존 Python 환경을 직접 지정합니다. Python·패키지·설치 도구는 포함하지 않습니다. 초기 검증 대상은 Windows의 소유가 확인되는 CPU 작업입니다. 다른 운영체제 지원과 독립 설치를 주장하지 않습니다. 패키지 버전은 `requirements/model-runtime-cpu.lock.txt`에 기록되어 있습니다.

묶음을 사용할 위치로 옮긴 뒤, 공개 자료의 1024×1024 사진을 외부 입력으로 지정해 새 실행 근거를 만듭니다. 사진·정답·기존 검사 기록은 배포물에 포함하지 않습니다. 아래의 `CPU_PYTHON`과 `PUBLIC_IMAGE`는 실제 경로로 바꿉니다.

```text
CPU_PYTHON -B tools/run-r18-portable-development-v1.py --prepare --python CPU_PYTHON --pilot-image PUBLIC_IMAGE --public-source-url https://github.com/stepanje/MPDD --public-license CC-BY-NC-SA-4.0
CPU_PYTHON -B tools/run-r18-portable-development-v1.py --execute-pilot --python CPU_PYTHON
CPU_PYTHON -B tools/run-r18-portable-development-v1.py --check-only --python CPU_PYTHON
CPU_PYTHON -B tools/run-r18-portable-development-v1.py --serve --python CPU_PYTHON
```

`--prepare`는 저장소·검사 영역·요청만 만듭니다. `--execute-pilot`는 두 검사 영역을 한 번 분석합니다. 재시도는 자동으로 수행하지 않으며 실패 기록을 보존합니다. 새 시도가 필요하면 `--state-root`로 묶음의 `var` 아래 새 디렉터리를 지정합니다. 위치나 실행 파일이 바뀌면 기존 실행 근거를 재사용하지 않습니다.

화면은 `http://127.0.0.1:8000`에서 열립니다. 외부 네트워크에 공개하는 서버 구성이 아닙니다. 관찰 내용, 의심 영역, 판정 근거와 작업자 검토를 구분합니다. 입력 자료가 뒷받침하지 않는 원인이나 조치를 확정하지 않습니다.

상위 RT-DETR 소스와 Apache-2.0 이용조건은 `assets/upstream/source/LICENSE`에 포함됩니다. 학습 자료는 SoliDAIR(CC-BY-SA-4.0)이며 자료 자체는 포함하지 않습니다. 공개 시험 사진을 사용할 때는 해당 자료의 별도 이용조건을 따릅니다. 이 개발 묶음은 회사 원본 자료, 학습 상태·옵티마이저·난수 상태, 과거 운영 저장소나 실행 자격을 포함하지 않습니다. 프로젝트의 추가 배포·상업적 이용 허가를 주장하지 않습니다.
