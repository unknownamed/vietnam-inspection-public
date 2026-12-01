# PatchCore whole320 보호 개발 실행

```powershell
.venv/Scripts/python.exe tools/run-patchcore-local-development.py --execute
```

기본 호출은 도움말만 출력한다. 실제 모델 실행은 root가 담당한다. 독립 로컬 CUDA runtime과 성공한 V3 특징 검사 `00000000-0000-4000-8000-e2ba664aa7f1`의 원시 SHA `aba70907372d298a747b5e7a1708c0bf6a74e0c6e9775f6828d4146ad2b4fab7`를 요구한다. 연구실 실행이나 기존 bank 사용은 없다.

고정 SoliDAIR TRAIN542 중 **정상499장만** bank에 사용한다. 원본 전체 사진의 RGB→320×320 bilinear resize이며 crop은 없다. 공식 `fcaa92f124fb1ad74a7acf56726decd4b27cbcad`의 단일 WR50 layer2/3, patch3, adaptive1024/1024, seed22, projection128, 10개 시작점, 전체 풀의1% approximate greedy coreset 수학을 그대로 사용한다. 기존 ImageNet 가중치는 TorchVision **IMAGENET1K_V2**다. 과거 `pretrained=True`의 V1 가중치나 resize+center-crop recipe를 정확히 재현했다고 부르지 않는다.

전체 특징798,400×1024 FP32는 3,270,246,400바이트 디스크 파일로 순차 저장한다. projection은 GPU408,780,800바이트, bank는32,702,464바이트다. fullpool RAM 로드·reservoir·새 bank cap·근사 NN은 없다. 거리 계산은 query32/support1024 블록의 정확한 **squared-L2 합**이며 원시 값은1보다 클 수 있다. feature bank 선택에는 Euclidean 거리를 사용하는 기존 공식 sampler 수학을 유지한다. image score는 unsmoothed40×40 patch max, 영역 map은 bilinear320→Gaussian sigma4→원본 크기 bilinear→8픽셀 cell 평균이다. 모든 원본 GT는 그대로 두며 native100과 common5를 따로 평가한다.

임계값은 실제 결과 전에 승인된 engineering rule이다. all499-fit coreset에서 질의 정상 사진과 같은 사진에 속한 모든 선택 support를 제외해499장의 점수를 구한다. image score의 nearest-rank99%와 동일 원본 좌표 cell8 map 전체의99.5%를 각각 image/region 임계값으로 사용한다. region quantile은 FP32 파일의4회 radix scan으로 정확한 순서를 고르며1MiB 블록과256개 counter만 유지한다. 평가 집합 min-max·확률 변환은 없다.

각 질의 사진도 이미 coreset 선택에 영향을 주었으므로 **499회 bank를 새로 학습한 독립 leave-one-image-out 검증이 아니다**. 별도 CAL·독립 최종 시험·보정 확률이 아니다. DEV175 정답은 bank·normal score·임계값 산출에 전달하지 않는다. 기존 노출 DEV175와 공통 clean157은 유지하며 physical independence는 미검증이다. source class는 surface_defect 하나이며 subtype이나 원인을 추정하지 않는다. confidence는 `None`이다.

단일 Windows private Job은 memory4096MiB, CPU affinity4/BELOW_NORMAL, allocator fraction0.30, FP32/no-autocast/no-TF32, 최대14,400초다. runtime17,158개 파일을 import 전과 계산 후 실제 SHA로 검사한다. 시작 전 GPU free6144MiB·host available RAM8GiB·disk24GiB를 요구한다. 실행·입력 staging 중 RAM4GiB와 disk16GiB reserve를 유지하고 GPU free4096MiB를 감시한다. WDDM의 기존 PID inventory 공유를 명시하며 per-PID 메모리·타 작업 idle을 주장하지 않는다. 새 외부 GPU PID·압력·미확인 값은 우리 Job을 먼저 중단한다.

V3 native helper로 런처를 포함한 현재 Job 구성원마다 SID·Job membership·PID/생성 FILETIME·liveness를 검증한다. 종료 시 own private Job active0과 관찰한 모든 PID의 fresh GPU 부재가 필요하다. 성공·실패·timeout·KeyboardInterrupt 모두 정리한다. 타인 프로세스의 종료·우선순위 변경은 없다. 본 경로는 검토된 코드에 대한 보호 실행이며 같은 계정의 악성 코드용 OS 파일 sandbox를 주장하지 않는다.

새 UUID별 request/source snapshot/manifest/progress/bank/threshold/raw25개 batch/원시 결과/비용/정리 보고서를 보존한다. bank sampler 중에는 주기적인 진행 파일을 남긴다. `.execute.lock`은 기존 smoke와 공유한다. 같은 profile의 기존 시도가 있으면 성공·실패와 관계없이 무근거 반복하지 않는다. 부분 bank를 재개하거나 장부·비용을 지우지 않는다. 비정상 종료의 임시 파일도 이후 검토 전까지 보존한다. 다음 실험은 별도 검토 profile로 진행한다.

정답이 있는 parent는 전체 Job 정리·전체175 raw batch·runtime/source/input 검증 후에만 고정 scorer를 호출한다. `cleanup-evidence.json`과 `scoring-proof.json`을 별도로 보존하며 raw 결과를 수정하지 않는다. 보고서의 `native_policy`/`common_clean_dev.native_policy`는 기존 개발 preference DTO와 호환된다. model identity는 backbone+bank+recipe의 한 pipeline이고 policy identity는 고정 threshold와 native/common cap이다. D-FINE 구현 SHA를 사용하지 않는다. 목표95% recall/2% FPR은 개발 목표로만 남고, 성능 결과나 최종 주력 모델을 미리 선언하지 않는다.

실행 시간과 전체 peak는 아직 측정하지 않았다. 공식 greedy 단계는 약63.74억 projected-row pair update, 약3.26TB의 device projection scan을 수행한다.4시간은 자원 사용 상한이며 예상 소요 시간을 보증하지 않는다. 소스 준비 파일은 `qa-output/patchcore-local-development-whole320-v1/preparation.json`과 `source-freeze-v1.json`이다.
