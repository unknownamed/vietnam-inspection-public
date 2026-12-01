# 전체 파일 목록

경로는 각 release ZIP 내부 상대경로입니다. 저장소 `submission/`에는 제출 ZIP의 299파일을 같은 상대 구조로 보존합니다. 예: `submission/Start.cmd`, `submission/source/mnc_harness/`, `submission/demo/`. 아래 역할은 소스 설명이며 실행·모든 버전 적재 자격이 아닙니다. `source-templates/`는 호스트 전제 제거·치환 템플릿이며 새 PC 설치기가 아닙니다. 과거 버전도 실제 동결 패키지의 핀 계보로 보존됩니다. 원 ZIP의 README/PACKAGE-SCOPE는 준비시점 기록이고 최신 검수 범위는 저장소 README를 따릅니다.

## 제출 자산: 299파일

`mnc-submission-final009.zip` · 2,635,724 bytes · SHA256 `6481506fdaeb3188f1038dbb074dd1ee54e1ace541610c5359128a67d4dba627`

| 경로 | 바이트 | 실제 역할 | 주요 코드 심볼 |
|---|---:|---|---|
| `demo/BUILD-UPSTREAM-MANIFEST.json` | 1961 | 패키지 범위·버전·파일 핀 메타데이터(파일명별) |  |
| `demo/demo-pdf-v2.js` | 15032 | 시연 저장 차수의 다중 페이지 PDF 생성·직접 다운로드 |  |
| `demo/demo-sample.js` | 831193 | 공개 샘플·공식 로고의 내장 data URI |  |
| `demo/demo.css` | 14746 | 해당 화면의 배치·색상·상태 스타일 |  |
| `demo/demo.html` | 9313 | 해당 화면의 HTML 구조·컨트롤 진입 문서 |  |
| `demo/demo.js` | 39580 | 독립 시연의 메모리 사진·ROI·확정·시연 결과·보고서 차수 상태 |  |
| `demo/logo.png` | 3911 | 공개 사진 또는 공식 브랜드 이미지; 경로로 구분 |  |
| `demo/operator.css` | 21570 | 해당 화면의 배치·색상·상태 스타일 |  |
| `demo/operator.js` | 7849 | 기존 검수 화면의 시각 표시·시연 후보 카드 |  |
| `demo/report.css` | 6769 | 해당 화면의 배치·색상·상태 스타일 |  |
| `demo/report.js` | 56228 | 보고서 표시·언어 정합을 묶은 기존 프론트 자산 |  |
| `demo/roi-fine-controls.css` | 3489 | 해당 화면의 배치·색상·상태 스타일 |  |
| `demo/roi-fine-controls.js` | 15699 | 원 픽셀 ±1·키보드·크기 미세 조정 패널 |  |
| `demo/roi-pointer-v2.css` | 2588 | 해당 화면의 배치·색상·상태 스타일 |  |
| `demo/roi-pointer-v2.js` | 7514 | ROI 포인터 이동·모서리/변 크기 조절과 선택 보호 |  |
| `HARNESS-SOURCE-ROLES.md` | 4670 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `PACKAGE-SCOPE.json` | 804 | 패키지 범위·버전·파일 핀 메타데이터(파일명별) |  |
| `README.en.md` | 4754 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `README.ko.md` | 5377 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `README.md` | 786 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `README.vi.md` | 5076 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `samples/LICENSE-CC-BY-SA-4.0.txt` | 20564 | 공개 샘플 CC BY-SA 4.0 이용조건 원문 |  |
| `samples/Public-connectivity-demo-AMF-800x680.png` | 619071 | 공개 사진 또는 공식 브랜드 이미지; 경로로 구분 |  |
| `samples/SOURCE.md` | 1292 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `settings-live008.json` | 908 | 패키지 범위·버전·파일 핀 메타데이터(파일명별) |  |
| `settings.json` | 2302 | 패키지 범위·버전·파일 핀 메타데이터(파일명별) |  |
| `source/mnc_harness/__init__.py` | 100 | Python 패키지 경계·초기화 | — |
| `source/mnc_harness/adapters/__init__.py` | 81 | Python 패키지 경계·초기화 | — |
| `source/mnc_harness/adapters/casting_head512_cal128_v1.py` | 14356 | QUERY1 특징을 이미지 판정으로 투영하는 어댑터 | VerifiedCastingMeanQuery, OwnedCastingMeanQueryVerifier, FixedHeadLogit, FixedCastingCPUHead, CastingHeadAssessmentAdapter, assessment_presentation |
| `source/mnc_harness/adapters/dino_normal_query_v1.py` | 6752 | 원 normal-bank query 어댑터 경계 | _require, _sha, _distance, _snapshot, _canonical_input, DinoNormalQueryAdapter |
| `source/mnc_harness/branding_static/mnc-electronics-logo.png` | 3911 | 공개 사진 또는 공식 브랜드 이미지; 경로로 구분 |  |
| `source/mnc_harness/casting_head512_cal128_profile_v1.py` | 4576 | Casting512 이미지 head의 고정 메타데이터 | require, sha, is_sha, read, doc, CastingHeadCAL128Recipe |
| `source/mnc_harness/casting_head512_image_api_v12.py` | 22563 | Casting 이미지 head 페이지·불변 평가 원장 | require, read_pin, AssessmentCAS, ImageOperatorReview, CastingImageJournal, render_image_report |
| `source/mnc_harness/casting_head512_image_engine_v2.py` | 12104 | 확정 fullframe QUERY1과 이미지 head 연결 | save, closed_report_pin, CastingHeadImageEngine |
| `source/mnc_harness/catalog.py` | 2858 | 지원 자격과 구분되는 검수자 용어 목록 | terminology_label, defect_label, family_label |
| `source/mnc_harness/company_branding_v1.py` | 3314 | 검사값을 바꾸지 않는 M&C 브랜드 표시 계층 | brand_html, install_company_branding |
| `source/mnc_harness/company_branding_v2.py` | 5487 | 검사값을 바꾸지 않는 M&C 브랜드 표시 계층 | brand_html, install_company_branding |
| `source/mnc_harness/company_branding_v3.py` | 4569 | 검사값을 바꾸지 않는 M&C 브랜드 표시 계층 | brand_html, install_report_wording |
| `source/mnc_harness/contracts.py` | 6518 | 모델 독립 검사 흐름 데이터 검증 계약 | Contract, Box, Evidence, Confidence, SupportedClaim, Finding |
| `source/mnc_harness/dfine_operator_contract.py` | 6531 | 단일 사진 검수자 wire 계약 | canonical, digest, sha, uuid, integer, validate_operator_context |
| `source/mnc_harness/dino7b_surface_location_api_v1.py` | 14167 | Surface ROI·기준·이력 UI와 명시적 query 경계 | SurfaceLocationJournal, render_surface_report, create_app |
| `source/mnc_harness/dino7b_surface_location_contract_v1.py` | 4906 | Surface 고정 fullframe 계약; 추론 없음 | require, read_pin, profile, require_native_request, signed_components |
| `source/mnc_harness/dino7b_surface_location_engine_v1.py` | 11457 | 확정 fullframe broker와 기존 실행기·결과 연결 | write, SurfaceLocationEngine |
| `source/mnc_harness/dino_normal_product_v1.py` | 13518 | 모델 적재 없는 DINO 제품 메타데이터 | Frozen, _local_path, ArtifactPin, OfficialLAssets, BankAsset, NormalGeometry |
| `source/mnc_harness/dino_surface_geometry_v1.py` | 4717 | 원 사진 geometry와 예측 부위 추출 | tile_grid, reference_token_indices, _distance, union_components, components_from_maps |
| `source/mnc_harness/editable_report_v5.py` | 29253 | 원 기록과 분리된 작업자 보고서 편집 계층 | canonical, digest, require, identifier, RevisionStore, render |
| `source/mnc_harness/frozen_operator_assets_v2.py` | 4136 | 검토된 고정 JavaScript 바이트 제공 | require, FrozenOperatorAssets |
| `source/mnc_harness/knowledge.py` | 12184 | 범위가 정해진 오프라인 산업 문헌 검색 | LocalizedText, ScopeCode, SourceSnapshot, KnowledgeSource, KnowledgeScope, KnowledgeClaim |
| `source/mnc_harness/manual_roi.py` | 20240 | 결함 정답과 구분되는 수동 검사 ROI 데이터 | canonical, digest, ROIError, Contract, Region, ROIUpdate |
| `source/mnc_harness/manual_roi_api.py` | 7903 | 수동 ROI 버전·검토 API | create_app |
| `source/mnc_harness/manual_roi_static/index.html` | 5454 | 해당 화면의 HTML 구조·컨트롤 진입 문서 |  |
| `source/mnc_harness/manual_roi_static/manual-roi.css` | 4218 | 해당 화면의 배치·색상·상태 스타일 |  |
| `source/mnc_harness/manual_roi_static/manual-roi.js` | 19653 | `manual roi` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/model_port.py` | 4329 | 모델을 적재하지 않는 중립 통합 포트 | ExecutionPolicy, ModelRegistration, AnalysisOutput, CalibrationProof, CalibrationRegistry, InspectionAdapter |
| `source/mnc_harness/operator_api.py` | 10157 | 모델 평가 코드와 분리된 검수 API | normalize_image, create_app |
| `source/mnc_harness/operator_concise_display_v1.py` | 5095 | 봉인 결과·작성 차수를 바꾸지 않는 정성 표시 | render_components, concise_fragment |
| `source/mnc_harness/operator_r01_observation_v2.py` | 10617 | R01 관찰 기록의 순수 데이터 투영 | require, bounded_text, validate_binding, utc_text, make_operator_record, validate_record |
| `source/mnc_harness/operator_r01_r02_report_api_v2.py` | 30704 | 같은 원 보고서 Rn의 R01/R02 작업자 기록 경로 | integer, hex_digest, unique_object, CombinedReports, install_operator_r01_r02 |
| `source/mnc_harness/operator_r01_report_api_v3.py` | 20610 | 같은 원 Rn의 R01 작업자 기록 경로 | integer, hex_digest, unique_object, R01Reports, install_operator_r01 |
| `source/mnc_harness/operator_r02_observation_v1.py` | 9828 | 검증된 검출 부위에 대한 R02 작업자 선언 | digest, hex_digest, integer, plain, make_record, validate_record |
| `source/mnc_harness/operator_roi_reuse_v2.py` | 19093 | 기존 named-ROI의 좌표 재사용; 추론 아님 | display_name, Choice, Draft, Baseline, canonical_save_key, named_reference |
| `source/mnc_harness/operator_saved_report_pdf_v1.py` | 17294 | 저장된 Rn의 PDF 내보내기; 새 검사·보고서 쓰기 없음 | require, stable_bytes, png_uri, Fragment, static_document, Renderer |
| `source/mnc_harness/operator_saved_report_pdf_v2.py` | 18149 | 저장된 Rn의 PDF 내보내기; 새 검사·보고서 쓰기 없음 | require, stable_bytes, png_uri, Fragment, static_document, Renderer |
| `source/mnc_harness/operator_store.py` | 18121 | 사진·차수의 원자적 원장 | plain, read_pin, image_identity, OperatorAnalysisToken, OperatorStoreJournal |
| `source/mnc_harness/original_saved_report_downloads_v2.py` | 29176 | 기존 Surface/Thread 저장 보고서의 읽기 전용 GET 어댑터 | original_owner_verifier, MachinePhoto, fixed_named_GET, SurfaceNamedReports, ReportCatalogue, require |
| `source/mnc_harness/original_saved_report_downloads_v3.py` | 29410 | 기존 Surface/Thread 저장 보고서의 읽기 전용 GET 어댑터 | original_owner_verifier, MachinePhoto, fixed_named_GET, SurfaceNamedReports, ReportCatalogue, ScopeUnavailable |
| `source/mnc_harness/original_saved_report_downloads_v5.py` | 29923 | 기존 Surface/Thread 저장 보고서의 읽기 전용 GET 어댑터 | original_owner_verifier, MachinePhoto, fixed_named_GET, SurfaceNamedReports, ReportCatalogue, ScopeUnavailable |
| `source/mnc_harness/original_saved_report_downloads_v6.py` | 29937 | 기존 Surface/Thread 저장 보고서의 읽기 전용 GET 어댑터 | original_owner_verifier, MachinePhoto, fixed_named_GET, SurfaceNamedReports, ReportCatalogue, ScopeUnavailable |
| `source/mnc_harness/process_runner.py` | 25348 | private Windows Job의 로컬 CPU 자식 격리 | WorkerExecutionError, _json_bytes, CpuWorkerExecutor, _WindowsJob, _WindowsApi |
| `source/mnc_harness/product_capture_advisory_api_v3.py` | 10156 | 등록 사진의 촬영 안내 읽기 전용 경로 | _plain, _stat_key, _join_key, _digest, install_capture_advisory |
| `source/mnc_harness/product_capture_advisory_v3.py` | 3161 | 검증된 사진 픽셀의 제한된 촬영 품질 안내 | analyze_registered_png_rgb |
| `source/mnc_harness/product_codex_profile_api_v12.py` | 36958 | 기존 호스트의 Thread/Surface 문안 보고서 경로 | identity, unique, saved_presentation, native_preview_response_send, ProfileOperations, install_profile_reports |
| `source/mnc_harness/product_codex_report_api_v7.py` | 25357 | 기존 Team 앱의 제품 문안 보고서 HTTP 경로 | identity, unique, team_reader, install_product_codex_report, ProductReportAdmission |
| `source/mnc_harness/product_codex_report_store_v2.py` | 9096 | 원 append-only Rn에 부가 문안을 저장하는 계층 | GeneratedReports |
| `source/mnc_harness/product_codex_report_store_v4.py` | 9406 | 원 append-only Rn에 부가 문안을 저장하는 계층 | GeneratedReports |
| `source/mnc_harness/product_codex_report_v2.py` | 20833 | 검토된 CLI 전송을 사용하는 제품 보고서 어댑터 | require, canonical, digest, binding, text, prepare |
| `source/mnc_harness/product_codex_report_v4.py` | 25832 | 검토된 CLI 전송을 사용하는 제품 보고서 어댑터 | require, canonical, digest, binding, text, prepare |
| `source/mnc_harness/product_codex_report_v5.py` | 26244 | 검토된 CLI 전송을 사용하는 제품 보고서 어댑터 | require, canonical, digest, binding, text, prepare |
| `source/mnc_harness/product_codex_requests_v2.py` | 15022 | 중복을 막는 단일 활성 문안 요청·이벤트 원장 | identity, Requests, ProductCall |
| `source/mnc_harness/product_codex_requests_v3.py` | 15022 | 중복을 막는 단일 활성 문안 요청·이벤트 원장 | identity, Requests, ProductCall |
| `source/mnc_harness/product_codex_store_v5.py` | 9406 | 원 append-only Rn에 부가 문안을 저장하는 계층 | GeneratedReports |
| `source/mnc_harness/product_codex_transport_v1.py` | 23735 | 명시 승인 제품 Codex CLI 호출 전송 경계 | _digest, _strict_json, valid_usage, ProductCodexTransport, _ownership_binding, ProductCpuExecutor |
| `source/mnc_harness/product_codex_transport_v2.py` | 25618 | 명시 승인 제품 Codex CLI 호출 전송 경계 | _digest, _strict_json, valid_usage, ProductCodexTransport, _ownership_binding, ProductCpuExecutor |
| `source/mnc_harness/product_codex_transport_v3.py` | 28925 | 명시 승인 제품 Codex CLI 호출 전송 경계 | _digest, _strict_json, valid_usage, ProductCodexTransport, _ownership_binding, ProductCpuExecutor |
| `source/mnc_harness/product_codex_worker_v1.py` | 20214 | 제품 보고서 문안 작업의 private Windows Job 자식 | _outcome, native_command, _matches, NativeEvents, _drain, _validate |
| `source/mnc_harness/product_codex_worker_v2.py` | 20214 | 제품 보고서 문안 작업의 private Windows Job 자식 | _outcome, native_command, _matches, NativeEvents, _drain, _validate |
| `source/mnc_harness/product_codex_worker_v3.py` | 20734 | 제품 보고서 문안 작업의 private Windows Job 자식 | _outcome, native_command, _matches, NativeEvents, _drain, _validate |
| `source/mnc_harness/product_multi_roi_api_team_v1.py` | 13159 | 복수 ROI 묶음·결과 연결의 sidecar HTTP 경로 | Change, Confirm, Link, Notes, OriginalBridge, install_multi_roi |
| `source/mnc_harness/product_multi_roi_api_v1.py` | 13184 | 복수 ROI 묶음·결과 연결의 sidecar HTTP 경로 | Change, Confirm, Link, Notes, OriginalBridge, install_multi_roi |
| `source/mnc_harness/product_multi_roi_v1.py` | 14763 | append-only ROI 묶음과 검증된 전체사진 분석의 연결 | BundleConflict, require, identity, regions_for, intersection, region_box |
| `source/mnc_harness/product_operator_summary_api_v7.py` | 9251 | 기존 검증 결과의 기본 요약 읽기 전용 경로 | install_operator_summary |
| `source/mnc_harness/product_operator_summary_api_v8.py` | 9272 | 기존 검증 결과의 기본 요약 읽기 전용 경로 | install_operator_summary |
| `source/mnc_harness/product_operator_summary_api_v9.py` | 9272 | 기존 검증 결과의 기본 요약 읽기 전용 경로 | install_operator_summary |
| `source/mnc_harness/product_operator_summary_v1.py` | 7520 | 검증된 저장 분석을 화면 요약으로 투영 | project_summary, render_summary |
| `source/mnc_harness/product_original_profile_binder_v3.py` | 35262 | 원 Thread/Surface 결과 reader를 연결하는 바인더 | require, digest, human_fragment, readonly, native_bytes, named_native_fragment |
| `source/mnc_harness/product_original_profile_handoff_v5.py` | 10236 | 최근 원 결과의 신뢰된 전달; 원 DB 쓰기 없음 | require, digest, RecentOriginalResults |
| `source/mnc_harness/product_original_profile_index_v2.py` | 13928 | 보존된 원 결과의 검색·정확 조회 | require, digest, uuid, NativeOriginalIndex |
| `source/mnc_harness/product_original_profile_report_v2.py` | 34878 | 원 프로필 사실과 부가 생성 보고서 결속 | require, canonical, digest, sealed, identifier, text |
| `source/mnc_harness/product_profile_document_v1.py` | 8007 | 기존 원 보고서의 헤더·문서 구성 | require, _Structure, _HeaderLogo, _official_header, _team_header, compose_profile_document |
| `source/mnc_harness/product_profile_read_phase_v1.py` | 8369 | 한 응답 범위의 읽기 검증; 요청 간 캐시 아님 | require, canonical, digest, ProfileReadPhase |
| `source/mnc_harness/product_start_v1.py` | 3016 | 기존 로컬 앱의 품목 시작 화면 | install_product_start, ProductStartAdmission |
| `source/mnc_harness/product_submission_drain_v1.py` | 4698 | 제품 요청 입장·drain 보호 경계 | require, AdmissionGate, SubmissionDrainASGI |
| `source/mnc_harness/reports.py` | 11161 | 근거 없는 추론을 추가하지 않는 차수별 보고서 구성 | render_report |
| `source/mnc_harness/roi_alignment_proposal_v1.py` | 3786 | 등록된 정렬 backend 없는 보수적 ROI 제안 | alignment_backend_status, _photo, propose_roi_alignment |
| `source/mnc_harness/roi_inspection_provider.py` | 24676 | 신뢰된 ROI 실행 포트와 원자적 작업자 흐름 | ROIProviderUnavailable, VerifiedROIAdmission, VerifiedROIExecution, OwnedROIBackend, ImmutableROICrop, prepare_roi_crops |
| `source/mnc_harness/roi_inspection_static/editable_report_v3.css` | 4537 | 원 기록과 분리된 작업자 보고서 편집 계층 |  |
| `source/mnc_harness/roi_inspection_static/editable_report_v3.js` | 9299 | 원 기록과 분리된 작업자 보고서 편집 계층 |  |
| `source/mnc_harness/roi_inspection_static/operator-r01-r02-report-v2.js` | 31957 | `operator r01 r02 report` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/operator-r01-report-v3.js` | 21671 | `operator r01 report` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/operator-saved-report-pdf-v1.js` | 4078 | `operator saved report pdf` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/original-saved-report-downloads-v2.js` | 4548 | `original saved report downloads` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/original-saved-report-downloads-v3.js` | 4592 | `original saved report downloads` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/original-saved-report-downloads-v4.js` | 4674 | `original saved report downloads` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-capture-advisory-binding-v1.js` | 8565 | `product capture advisory binding` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-capture-advisory-v1.js` | 4885 | `product capture advisory` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-codex-profile-v7.js` | 15515 | `product codex profile` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-codex-report-v3.js` | 14565 | `product codex report` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-codex-report-v4.js` | 16880 | `product codex report` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-multi-roi-v2.css` | 3977 | 해당 화면의 배치·색상·상태 스타일 |  |
| `source/mnc_harness/roi_inspection_static/product-operator-roi-manual-v1.js` | 1676 | `product operator roi manual` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-operator-roi-v1.css` | 2180 | 해당 화면의 배치·색상·상태 스타일 |  |
| `source/mnc_harness/roi_inspection_static/product-operator-roi-v1.js` | 6147 | `product operator roi` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-operator-summary-v4.js` | 7544 | `product operator summary` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-operator-summary-v5.js` | 10312 | `product operator summary` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/product-start-v1.html` | 2636 | 해당 화면의 HTML 구조·컨트롤 진입 문서 |  |
| `source/mnc_harness/roi_inspection_static/product-start-v1.js` | 3791 | `product start` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/reference-review-overlay-v1.js` | 16364 | `reference review overlay` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/team-amf-anmf-ui-v1.js` | 10842 | `team amf anmf ui` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/team-multi-roi-v1.js` | 18186 | `team multi roi` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/team-multi-roi-v3.js` | 32728 | `team multi roi` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/team-multi-roi-v4.js` | 33816 | `team multi roi` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-named-ROI-operator-v6.js` | 8913 | `Team named ROI operator` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-named-ROI-operator-v8.js` | 10402 | `Team named ROI operator` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-named-ROI-operator-v9.js` | 10317 | `Team named ROI operator` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-operator-summary-report-v3.js` | 5477 | `Team operator summary report` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-operator-summary-report-v4.js` | 7075 | `Team operator summary report` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-operator-summary-report-v5.js` | 8363 | `Team operator summary report` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-photo-registration-v4.html` | 7888 | 해당 화면의 HTML 구조·컨트롤 진입 문서 |  |
| `source/mnc_harness/roi_inspection_static/Team-photo-registration-v4.js` | 29987 | `Team photo registration` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-photo-registration-v5.html` | 8182 | 해당 화면의 HTML 구조·컨트롤 진입 문서 |  |
| `source/mnc_harness/roi_inspection_static/Team-photo-registration-v5.js` | 32216 | `Team photo registration` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_inspection_static/Team-product-navigation-v1.js` | 6117 | `Team product navigation` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/mnc_harness/roi_reference_api_v1.py` | 8015 | 기존 앱에 추가하는 기준 버전·검토 REST 경로 | StrictRequest, Scope, Provenance, ReferenceSave, ReviewCAS, ReferenceSelect |
| `source/mnc_harness/roi_reference_review_v1.py` | 19944 | 기준 버전과 사진별 명시적 검토 상태 | ReferenceScope, PhotoProvenance, _uuid, _integer, _actor, ROIReferenceReviewStore |
| `source/mnc_harness/static/styles.css` | 28958 | 해당 화면의 배치·색상·상태 스타일 |  |
| `source/mnc_harness/storage.py` | 13283 | 버전 검토·분석 트랜잭션의 로컬 SQLite 저장 | RevisionConflict, WorkflowError, _now, Store |
| `source/mnc_harness/Surface_resident_engine_v5.py` | 8234 | 기존 정밀도 Surface 상주 결과 어댑터 | SurfaceResidentEngine |
| `source/mnc_harness/Surface_resident_parent_v1.py` | 30703 | 원 7B Surface 상주 세션 부모·종료 관리 | require, encoded, sha, path, read, pin |
| `source/mnc_harness/Surface_resident_parent_v5.py` | 31889 | 원 7B Surface 상주 세션 부모·종료 관리 | require, encoded, sha, path, read, pin |
| `source/mnc_harness/Surface_resident_verifier_v2.py` | 11117 | warm 실행 증거의 별도 검증 | verify_live_proof, verify_session_ready, _stable_original_image_bytes, _snapshot_store_join, verify_query |
| `source/mnc_harness/team_amf_anmf_api_v1.py` | 11423 | 원 참조/차수 원장을 재사용하는 AMF/ANMF HTTP 경계 | body_json, TeamJournal, create_app |
| `source/mnc_harness/team_amf_anmf_api_v11.py` | 15453 | 원 참조/차수 원장을 재사용하는 AMF/ANMF HTTP 경계 | body_json, TeamJournal, create_app |
| `source/mnc_harness/team_amf_anmf_api_v12.py` | 15453 | 원 참조/차수 원장을 재사용하는 AMF/ANMF HTTP 경계 | body_json, TeamJournal, create_app |
| `source/mnc_harness/team_amf_anmf_api_v14.py` | 15453 | 원 참조/차수 원장을 재사용하는 AMF/ANMF HTTP 경계 | body_json, TeamJournal, create_app |
| `source/mnc_harness/team_amf_anmf_api_v15.py` | 15781 | 원 참조/차수 원장을 재사용하는 AMF/ANMF HTTP 경계 | body_json, TeamJournal, create_app |
| `source/mnc_harness/team_amf_anmf_api_v2.py` | 14103 | 원 참조/차수 원장을 재사용하는 AMF/ANMF HTTP 경계 | body_json, TeamJournal, create_app |
| `source/mnc_harness/team_amf_anmf_contract_v1.py` | 7524 | AMF/ANMF 모델·head·출력의 고정 계약 | require, path, fd, read, pin, save |
| `source/mnc_harness/team_amf_anmf_contract_v2.py` | 9857 | AMF/ANMF 모델·head·출력의 고정 계약 | require, path, fd, read, pin, save |
| `source/mnc_harness/team_amf_anmf_contract_v3.py` | 10349 | AMF/ANMF 모델·head·출력의 고정 계약 | require, path, fd, read, pin, save |
| `source/mnc_harness/team_amf_anmf_contract_v4.py` | 20453 | AMF/ANMF 모델·head·출력의 고정 계약 | same, source_row, Registration, Recipe, _integer, _sha |
| `source/mnc_harness/team_amf_anmf_engine_v1.py` | 6975 | 공급된 AMF/ANMF head의 이미지/semantic 출력 어댑터 | TeamImageEngine |
| `source/mnc_harness/team_amf_anmf_engine_v11.py` | 8982 | 공급된 AMF/ANMF head의 이미지/semantic 출력 어댑터 | TeamImageEngine |
| `source/mnc_harness/team_amf_anmf_engine_v12.py` | 8982 | 공급된 AMF/ANMF head의 이미지/semantic 출력 어댑터 | TeamImageEngine |
| `source/mnc_harness/team_amf_anmf_engine_v14.py` | 8982 | 공급된 AMF/ANMF head의 이미지/semantic 출력 어댑터 | TeamImageEngine |
| `source/mnc_harness/team_amf_anmf_engine_v15.py` | 11465 | 공급된 AMF/ANMF head의 이미지/semantic 출력 어댑터 | TeamImageEngine |
| `source/mnc_harness/team_amf_anmf_engine_v2.py` | 7313 | 공급된 AMF/ANMF head의 이미지/semantic 출력 어댑터 | TeamImageEngine |
| `source/mnc_harness/team_amf_anmf_held_source_v1.py` | 14019 | 실행 소스 handle·바이트 정합 확인 | require, canonical, closure, Native, HeldSourceProof |
| `source/mnc_harness/team_amf_anmf_report_v1.py` | 30995 | 원 분석과 구분되는 작업자 보고서 sidecar | canonical, digest, require, identifier, RevisionStore, render |
| `source/mnc_harness/team_amf_anmf_runner_v1.py` | 7897 | AMF/ANMF 작업의 private Job 실행 경계 | available, gpu_snapshot, own_gpu_absent, bind4, run |
| `source/mnc_harness/team_amf_anmf_runner_v11.py` | 30954 | AMF/ANMF 작업의 private Job 실행 경계 | gpu_snapshot, own_gpu_absent, publish, publish_lease, validate_typed_runtime, WarmWorker |
| `source/mnc_harness/team_amf_anmf_runner_v12.py` | 32541 | AMF/ANMF 작업의 private Job 실행 경계 | gpu_snapshot, own_gpu_absent, publish, publish_lease, validate_typed_runtime, WarmWorker |
| `source/mnc_harness/team_amf_anmf_runner_v14.py` | 35633 | AMF/ANMF 작업의 private Job 실행 경계 | own_gpu_absent, publish, publish_lease, validate_typed_runtime, WarmWorker |
| `source/mnc_harness/team_amf_anmf_runner_v15.py` | 35939 | AMF/ANMF 작업의 private Job 실행 경계 | own_gpu_absent, publish, publish_lease, validate_typed_runtime, WarmWorker |
| `source/mnc_harness/team_amf_anmf_runner_v2.py` | 8046 | AMF/ANMF 작업의 private Job 실행 경계 | available, gpu_snapshot, own_gpu_absent, bind4, run |
| `source/mnc_harness/team_amf_anmf_session_v1.py` | 8971 | 팀원 세션의 token·승격·drain 경계 | TeamController, TeamDrainASGI |
| `source/mnc_harness/team_amf_anmf_session_v2.py` | 8339 | 팀원 세션의 token·승격·drain 경계 | TeamController, TeamDrainASGI |
| `source/mnc_harness/team_amf_anmf_session_v3.py` | 8698 | 팀원 세션의 token·승격·drain 경계 | TeamController, TeamDrainASGI |
| `source/mnc_harness/team_component_type_feature_v1.py` | 19292 | 같은 forward의 원 component 특징 생성 | require, _canonical, _identity, _read, _unique, _registered_source |
| `source/mnc_harness/team_detected_component_presentation_v1.py` | 17211 | 검증된 부위 데이터를 표시하는 계층 | _require, _sha, _digest, _same, _integer, _plain |
| `source/mnc_harness/Team_named_ROI_local_delegate_v10.py` | 25273 | 기존 warm 모델 소유자에 연결하는 typed 위임 계층 | Authority, NoRedirect, TeamHTTP, Delegate |
| `source/mnc_harness/Team_named_ROI_local_delegate_v11.py` | 25273 | 기존 warm 모델 소유자에 연결하는 typed 위임 계층 | Authority, NoRedirect, TeamHTTP, Delegate |
| `source/mnc_harness/Team_named_ROI_local_delegate_v12.py` | 26026 | 기존 warm 모델 소유자에 연결하는 typed 위임 계층 | Authority, NoRedirect, TeamHTTP, Delegate |
| `source/mnc_harness/Team_named_ROI_local_delegate_v13.py` | 2358 | 기존 warm 모델 소유자에 연결하는 typed 위임 계층 | _same_phase_pin, Authority |
| `source/mnc_harness/Team_named_ROI_local_delegate_v8.py` | 25174 | 기존 warm 모델 소유자에 연결하는 typed 위임 계층 | Authority, NoRedirect, TeamHTTP, Delegate |
| `source/mnc_harness/Team_named_ROI_local_delegate_v9.py` | 25270 | 기존 warm 모델 소유자에 연결하는 typed 위임 계층 | Authority, NoRedirect, TeamHTTP, Delegate |
| `source/mnc_harness/Team_named_ROI_local_factory_v18.py` | 9028 | 팀원 전용 named-ROI 앱 구성 | LocalNamedROI, create_app |
| `source/mnc_harness/Team_named_ROI_local_factory_v19.py` | 9028 | 팀원 전용 named-ROI 앱 구성 | LocalNamedROI, create_app |
| `source/mnc_harness/Team_named_ROI_local_factory_v20.py` | 9030 | 팀원 전용 named-ROI 앱 구성 | LocalNamedROI, create_app |
| `source/mnc_harness/Team_named_ROI_local_factory_v21.py` | 9030 | 팀원 전용 named-ROI 앱 구성 | LocalNamedROI, create_app |
| `source/mnc_harness/Team_named_ROI_local_factory_v22.py` | 9156 | 팀원 전용 named-ROI 앱 구성 | LocalNamedROI, create_app |
| `source/mnc_harness/Team_named_ROI_local_factory_v23.py` | 9156 | 팀원 전용 named-ROI 앱 구성 | LocalNamedROI, create_app |
| `source/mnc_harness/Team_named_ROI_operator_factory_v31.py` | 18374 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | _capture_report_revision, install_report_history_capture, r01_sources, install_r01, CaptureAdmissionASGI, summary_authority |
| `source/mnc_harness/Team_named_ROI_operator_factory_v32.py` | 20994 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | _capture_report_revision, install_report_history_capture, r01_sources, install_r01, CaptureAdmissionASGI, summary_authority |
| `source/mnc_harness/Team_named_ROI_operator_factory_v33.py` | 25838 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current, install_current_report_fragment |
| `source/mnc_harness/Team_named_ROI_operator_factory_v34.py` | 25838 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current, install_current_report_fragment |
| `source/mnc_harness/Team_named_ROI_operator_factory_v35.py` | 30643 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v36.py` | 30643 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v37.py` | 33409 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v38.py` | 36889 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v39.py` | 36417 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v40.py` | 42125 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v41.py` | 42843 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v42.py` | 42882 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, r01_r02_sources, install_r01_r02, operator_snapshot_current |
| `source/mnc_harness/Team_named_ROI_operator_factory_v44.py` | 47713 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, product_codex_modules, machine_component_types, install_product_codex_current_readers |
| `source/mnc_harness/Team_named_ROI_operator_factory_v45.py` | 47713 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, product_codex_modules, machine_component_types, install_product_codex_current_readers |
| `source/mnc_harness/Team_named_ROI_operator_factory_v46.py` | 46904 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, product_codex_modules, machine_component_types, r01_r02_sources |
| `source/mnc_harness/Team_named_ROI_operator_factory_v58.py` | 64750 | ROI·요약·작업자 기록·보고서 계층을 결합하는 API 구성 | pdf_modules, _capture_report_revision, install_report_history_capture, checked_profile_modules, static_original_document, install_common_profiles |
| `source/mnc_harness/team_numeric_type_head_v1.py` | 8057 | 고정 수치 특징의 유형 head; 적재기 없음 | require, _unique, _fixed_raw, _vector, decode_registered, _arrays |
| `source/mnc_harness/Team_photo_registration_api_v3.py` | 6303 | 사진·품목·촬영면·기준 메타데이터 등록 API | canonical_uuid, positive_version, registration_route, RegistrationAdmissionASGI, install_registration_page |
| `source/mnc_harness/Team_photo_registration_api_v4.py` | 6303 | 사진·품목·촬영면·기준 메타데이터 등록 API | canonical_uuid, positive_version, registration_route, RegistrationAdmissionASGI, install_registration_page |
| `source/mnc_harness/Team_photo_registration_api_v5.py` | 6303 | 사진·품목·촬영면·기준 메타데이터 등록 API | canonical_uuid, positive_version, registration_route, RegistrationAdmissionASGI, install_registration_page |
| `source/mnc_harness/Team_photo_registration_api_v6.py` | 6303 | 사진·품목·촬영면·기준 메타데이터 등록 API | canonical_uuid, positive_version, registration_route, RegistrationAdmissionASGI, install_registration_page |
| `source/mnc_harness/thread_context25_type_engine_v1.py` | 13185 | 확정 Thread ROI와 원 query·유형 head 연결 | save, two, ThreadContext25TypeEngine |
| `source/mnc_harness/thread_context25_type_engine_v2.py` | 2176 | 확정 Thread ROI와 원 query·유형 head 연결 | ThreadContext25TypeEngine |
| `source/mnc_harness/thread_context25_type_engine_v4.py` | 2991 | 확정 Thread ROI와 원 query·유형 head 연결 | ThreadContext25TypeEngine |
| `source/mnc_harness/thread_context25_type_v1.py` | 16078 | 조건부 Thread 유형의 순수 계산 계약 | require, sha, canonical, read_pin, load_profile, context_box |
| `source/mnc_harness/thread_type_api_v3.py` | 17015 | Thread 유형 및 과거 차수 HTTP 표시 | confirmation_matches, CAS, Edit, Confirm, source_verifier, validate_result |
| `source/mnc_harness/thread_type_journal_v1.py` | 6783 | Thread 조건부 유형의 별도 차수 원장 | Conflict, ThreadTypeJournal |
| `source/mnc_harness/windows_nvml_snapshot_v1.py` | 12681 | 명시적 읽기 전용 NVML 관측기 | NVMLSnapshotError, _MemoryInfo, _Utilization, _require, _signature, _plain |
| `source/profiles/reviewed-product-session-v7/ownership_v1.py` | 6973 | 좁은 Windows 프로세스 소유 증거 조회 | require, closed, listener_pids, original_pid_absent, owned_listener_identity, bind_owned_CPU_two_processors |
| `source/profiles/reviewed-team-AMF-ANMF-session-v11/run-owned-team-session-v11.py` | 15301 | 팀원 모델 세션의 명시적 소유·상주 실행 진입점 | require, pin, now, save, canonical_uuid, post |
| `source/profiles/reviewed-team-AMF-ANMF-session-v12/run-owned-team-session-v12.py` | 15301 | 팀원 모델 세션의 명시적 소유·상주 실행 진입점 | require, pin, now, save, canonical_uuid, post |
| `source/profiles/reviewed-team-AMF-ANMF-session-v14/run-owned-team-session-v14.py` | 17430 | 팀원 모델 세션의 명시적 소유·상주 실행 진입점 | require, pin, now, save, canonical_uuid, post |
| `source/profiles/reviewed-team-AMF-ANMF-session-v15/run-owned-team-session-v15.py` | 17782 | 팀원 모델 세션의 명시적 소유·상주 실행 진입점 | require, pin, now, save, canonical_uuid, post |
| `source/profiles/reviewed-team-AMF-ANMF-session-v2/run-owned-team-session-v2.py` | 12359 | 팀원 모델 세션의 명시적 소유·상주 실행 진입점 | require, pin, now, save, canonical_uuid, post |
| `source/profiles/reviewed-Team-named-ROI-local-session-v28/run-owned-Team-named-ROI-local-session-v28.py` | 12229 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v31/run-owned-Team-named-ROI-local-session-v31.py` | 12229 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v32/run-owned-Team-named-ROI-local-session-v32.py` | 12230 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v33/run-owned-Team-named-ROI-local-session-v33.py` | 12232 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v34/run-owned-Team-named-ROI-local-session-v34.py` | 12232 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v35/run-owned-Team-named-ROI-local-session-v35.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v36/run-owned-Team-named-ROI-local-session-v36.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v37/run-owned-Team-named-ROI-local-session-v37.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v38/run-owned-Team-named-ROI-local-session-v38.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v39/run-owned-Team-named-ROI-local-session-v39.py` | 12232 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v40/run-owned-Team-named-ROI-local-session-v40.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v41/run-owned-Team-named-ROI-local-session-v41.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v42/run-owned-Team-named-ROI-local-session-v42.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v43/run-owned-Team-named-ROI-local-session-v43.py` | 12405 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v44/run-owned-Team-named-ROI-local-session-v44.py` | 12183 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v45/run-owned-Team-named-ROI-local-session-v45.py` | 12183 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v46/run-owned-Team-named-ROI-local-session-v46.py` | 12183 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-named-ROI-local-session-v58/run-owned-Team-named-ROI-local-session-v58.py` | 12183 | 이전 모델을 빌려 쓰는 로컬 ROI API 소유·종료 경계 | require, now, raw, pin, check, save |
| `source/profiles/reviewed-Team-warm-multi-roi-session-v1/ownership_v1.py` | 6973 | 좁은 Windows 프로세스 소유 증거 조회 | require, closed, listener_pids, original_pid_absent, owned_listener_identity, bind_owned_CPU_two_processors |
| `source/tools/run-team-amf-anmf-product-v1.py` | 3652 | AMF/ANMF 제품 실행 진입점; 별도 호스트 전제 | bootstrap, main |
| `source/tools/run-team-amf-anmf-product-v11.py` | 3976 | AMF/ANMF 제품 실행 진입점; 별도 호스트 전제 | bootstrap, main |
| `source/tools/run-team-amf-anmf-product-v12.py` | 4022 | AMF/ANMF 제품 실행 진입점; 별도 호스트 전제 | bootstrap, main |
| `source/tools/run-team-amf-anmf-product-v14.py` | 4064 | AMF/ANMF 제품 실행 진입점; 별도 호스트 전제 | bootstrap, main |
| `source/tools/run-team-amf-anmf-product-v15.py` | 4277 | AMF/ANMF 제품 실행 진입점; 별도 호스트 전제 | bootstrap, main |
| `source/tools/run-team-amf-anmf-product-v2.py` | 3804 | AMF/ANMF 제품 실행 진입점; 별도 호스트 전제 | bootstrap, main |
| `source/tools/team-amf-anmf-query-worker-v1.py` | 6800 | 단일 AMF/ANMF 특징/head query 작업자 | require, load, save, stop, main |
| `source/tools/team-amf-anmf-query-worker-v2.py` | 7693 | 단일 AMF/ANMF 특징/head query 작업자 | require, load, save, stop, main |
| `source/tools/team-amf-anmf-warm-worker-v7.py` | 18887 | 순차 요청을 받는 상주 특징/head 작업자 | require, identity, load, save, pin, validate_typed_runtime |
| `source/tools/team-amf-anmf-warm-worker-v8.py` | 21407 | 순차 요청을 받는 상주 특징/head 작업자 | require, identity, load, save, pin, validate_typed_runtime |
| `source/ui-host/DESIGN.md` | 3301 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `source/ui-host/english-download.js` | 2916 | `english download` 화면의 브라우저 컨트롤·상태 표시 소스 |  |
| `source/ui-host/english_named_pdf.py` | 18376 | 기존 저장 named-ROI 보고서의 영문 PDF 어댑터 | need, digest, fixed_bytes, load_pdf_subset, dictionary, EnglishDocument |
| `source/ui-host/english_report.py` | 9058 | 신뢰된 저장 reader/renderer의 영문 보고서 표시 | EnglishReportError, _require, _digest, _binding, _Document, PreparedEnglishReport |
| `source/ui-host/report-i18n.js` | 2329 | 보고서 표시 언어 어댑터; 작성 원문 보존 |  |
| `source/ui-host/roi-fine-hook-v1.js` | 2989 | 기존 ROI 도형 상태와 미세조정 패널의 좁은 연결 |  |
| `source/ui-original/demo.html` | 9292 | 해당 화면의 HTML 구조·컨트롤 진입 문서 |  |
| `SOURCE-SCAN-DECISIONS.md` | 3312 | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |  |
| `source-templates/mnc_harness/casting_A512_mean_query1_verifier_v1.py` | 14833 | 이미 종료된 QUERY1 결과의 검증 템플릿 | pin, plain_pin, source_map, verify_closed_owned, ClosedCastingMeanQueryVerifier |
| `source-templates/mnc_harness/product_codex_report_api_v3.py` | 23894 | 기존 Team 앱의 제품 문안 보고서 HTTP 경로 | identity, unique, team_reader, ProductCall, install_product_codex_report, ProductReportAdmission |
| `source-templates/mnc_harness/product_codex_report_api_v4.py` | 23894 | 기존 Team 앱의 제품 문안 보고서 HTTP 경로 | identity, unique, team_reader, ProductCall, install_product_codex_report, ProductReportAdmission |
| `source-templates/mnc_harness/product_codex_report_api_v6.py` | 25317 | 기존 Team 앱의 제품 문안 보고서 HTTP 경로 | identity, unique, team_reader, install_product_codex_report, ProductReportAdmission |
| `source-templates/mnc_harness/Surface_resident_contract_v1.py` | 4262 | 원 Surface 상주 모델 데이터 계약 템플릿 | require, canonical, sha, uuid, issha, ref |
| `source-templates/mnc_harness/Team_multi_roi_submission_v10.py` | 11877 | 기존 semantic 결과의 CPU ROI 매핑 템플릿 | CachedAuthority, CachedTeamASGI, create_app |
| `source-templates/mnc_harness/Team_multi_roi_submission_v11.py` | 11877 | 기존 semantic 결과의 CPU ROI 매핑 템플릿 | CachedAuthority, CachedTeamASGI, create_app |
| `source-templates/mnc_harness/Team_multi_roi_submission_v8.py` | 11686 | 기존 semantic 결과의 CPU ROI 매핑 템플릿 | CachedAuthority, CachedTeamASGI, create_app |
| `source-templates/mnc_harness/Team_multi_roi_submission_v9.py` | 11875 | 기존 semantic 결과의 CPU ROI 매핑 템플릿 | CachedAuthority, CachedTeamASGI, create_app |
| `source-templates/mnc_harness/thread_context25_type_query_verifier_v1.py` | 14136 | 이미 종료된 Thread query의 읽기 전용 검증 템플릿 | require, sha, read, pin, doc, source_map |
| `source-templates/mnc_harness/thread_context25_type_query_verifier_v3.py` | 14022 | 이미 종료된 Thread query의 읽기 전용 검증 템플릿 | require, sha, read, pin, doc, source_map |
| `source-templates/tools/prepare_team14_nvml_registration_v2.py` | 7340 | 이전 메타데이터에서 새 등록 제안을 만드는 템플릿 | require, checked, write, main |
| `source-templates/tools/run-Team-named-ROI-operator-v28.py` | 4753 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v31.py` | 4753 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v32.py` | 4753 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v33.py` | 4755 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v34.py` | 4755 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v35.py` | 4817 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v36.py` | 4817 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v37.py` | 4817 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v38.py` | 4817 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v39.py` | 4755 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v40.py` | 4817 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v41.py` | 4817 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v42.py` | 4817 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, main |
| `source-templates/tools/run-Team-named-ROI-operator-v44.py` | 5341 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, product_factory, main |
| `source-templates/tools/run-Team-named-ROI-operator-v45.py` | 5341 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, product_factory, main |
| `source-templates/tools/run-Team-named-ROI-operator-v46.py` | 5341 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, product_factory, main |
| `source-templates/tools/run-Team-named-ROI-operator-v58.py` | 5701 | 고정 등록을 사용하는 named-ROI 진입 템플릿 | bootstrap, product_factory, main |
| `source-templates/ui-host/english_host_identity.py` | 4418 | 기존 리스너의 정확 신원 읽기 전용 확인 템플릿 | checked, verifier |
| `source-templates/ui-host/run_owned_ui_v5.py` | 3181 | UI CPU 작업 복사본 소유 실행 템플릿 | pin, save, main |
| `source-templates/ui-host/serve_ui_v5.py` | 20120 | 고정 기존 backend를 표시하는 UI 복사본 템플릿 | record, build, english_pdf, Handler |
| `STAGING-MANIFEST.json` | 107656 | 패키지 범위·버전·파일 핀 메타데이터(파일명별) |  |
| `Start-Live.cmd` | 96 | 기존 008 로컬 UI의 GET 검증·연결; 서버 적재 없음 |  |
| `Start-Live.ps1` | 5191 | 기존 008 로컬 UI의 GET 검증·연결; 서버 적재 없음 |  |
| `Start.cmd` | 91 | 기본 독립 DEMO 파일 검증·브라우저 열기 |  |
| `Start.ps1` | 4540 | 기본 독립 DEMO 파일 검증·브라우저 열기 |  |

## 발표 자산: 1,334파일

`mnc-presentation-final009.zip` · 1,252,955,012 bytes · SHA256 `5e327ba7cf49aa9eb54c29a6983f9824e3f147eaf2cd2488fcccbc156f5c9e95`

PNG 시간은 녹화 원본 PTS이며 장면 의미를 임의로 추정하지 않습니다. 1,319개 모두 원 프레임을 보존합니다. VI/EN GIF는 10fps 파생으로 별도 분모이며 모든 원 프레임별 재현을 주장하지 않습니다.

| 경로 | 바이트 | 번호 / 원 시간(s) | 파일 역할 |
|---|---:|---|---|
| `ko/ko-original-timeline.mp4` | 2997417 | — | 원 시간·원 프레임 전체 MP4(손실 압축) |
| `ko/ko-whole-recording.gif` | 110892906 | — | 단일 전체 녹화 GIF; 샘플링/시간은 MEDIA-DETAILS 참조 |
| `ko/frames/000001.png` | 265458 | 1 / 0.000000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000002.png` | 262340 | 2 / 1.012000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000003.png` | 262242 | 3 / 2.019000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000004.png` | 262188 | 4 / 3.023000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000005.png` | 262041 | 5 / 4.024000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000006.png` | 261935 | 6 / 5.033000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000007.png` | 261924 | 7 / 6.042000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000008.png` | 262149 | 8 / 7.049000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000009.png` | 262183 | 9 / 8.054000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000010.png` | 262372 | 10 / 9.057000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000011.png` | 264579 | 11 / 9.756000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000012.png` | 271511 | 12 / 9.780000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000013.png` | 270521 | 13 / 9.810000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000014.png` | 269030 | 14 / 9.841000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000015.png` | 267972 | 15 / 9.879000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000016.png` | 267457 | 16 / 9.910000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000017.png` | 268814 | 17 / 9.941000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000018.png` | 268492 | 18 / 9.972000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000019.png` | 268769 | 19 / 10.012000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000020.png` | 269898 | 20 / 10.043000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000021.png` | 345681 | 21 / 10.076000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000022.png` | 356916 | 22 / 10.113000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000023.png` | 377901 | 23 / 10.145000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000024.png` | 386610 | 24 / 10.176000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000025.png` | 396989 | 25 / 10.207000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000026.png` | 412842 | 26 / 10.246000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000027.png` | 418148 | 27 / 10.277000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000028.png` | 417892 | 28 / 10.310000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000029.png` | 419124 | 29 / 10.341000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000030.png` | 423362 | 30 / 10.380000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000031.png` | 425763 | 31 / 10.412000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000032.png` | 423677 | 32 / 10.443000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000033.png` | 420806 | 33 / 10.474000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000034.png` | 422486 | 34 / 10.512000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000035.png` | 422253 | 35 / 10.543000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000036.png` | 422569 | 36 / 10.575000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000037.png` | 421946 | 37 / 10.614000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000038.png` | 421838 | 38 / 10.644000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000039.png` | 421540 | 39 / 10.675000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000040.png` | 421702 | 40 / 10.706000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000041.png` | 421916 | 41 / 10.746000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000042.png` | 422642 | 42 / 10.777000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000043.png` | 422082 | 43 / 10.808000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000044.png` | 422893 | 44 / 10.840000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000045.png` | 422558 | 45 / 10.879000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000046.png` | 422614 | 46 / 10.910000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000047.png` | 422636 | 47 / 10.941000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000048.png` | 422669 | 48 / 10.974000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000049.png` | 422249 | 49 / 11.012000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000050.png` | 422550 | 50 / 11.043000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000051.png` | 422311 | 51 / 11.074000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000052.png` | 422585 | 52 / 11.113000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000053.png` | 422510 | 53 / 11.144000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000054.png` | 422603 | 54 / 11.176000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000055.png` | 422461 | 55 / 11.208000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000056.png` | 422647 | 56 / 11.239000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000057.png` | 422360 | 57 / 11.279000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000058.png` | 422667 | 58 / 11.310000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000059.png` | 422331 | 59 / 11.341000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000060.png` | 422618 | 60 / 11.373000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000061.png` | 422381 | 61 / 11.412000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000062.png` | 422975 | 62 / 11.443000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000063.png` | 422682 | 63 / 11.473000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000064.png` | 422905 | 64 / 11.512000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000065.png` | 422905 | 65 / 11.542000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000066.png` | 422815 | 66 / 11.573000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000067.png` | 422624 | 67 / 11.613000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000068.png` | 423003 | 68 / 11.643000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000069.png` | 422807 | 69 / 11.675000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000070.png` | 422863 | 70 / 11.706000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000071.png` | 422892 | 71 / 11.745000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000072.png` | 422964 | 72 / 11.777000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000073.png` | 422747 | 73 / 11.808000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000074.png` | 422752 | 74 / 11.883000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000075.png` | 420727 | 75 / 12.905000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000076.png` | 420231 | 76 / 13.917000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000077.png` | 420311 | 77 / 14.925000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000078.png` | 420071 | 78 / 15.941000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000079.png` | 419999 | 79 / 16.945000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000080.png` | 420159 | 80 / 17.956000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000081.png` | 420135 | 81 / 18.958000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000082.png` | 420448 | 82 / 19.973000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000083.png` | 420826 | 83 / 20.976000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000084.png` | 867669 | 84 / 21.798000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000085.png` | 873685 | 85 / 21.817000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000086.png` | 876033 | 86 / 21.856000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000087.png` | 876902 | 87 / 21.888000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000088.png` | 883243 | 88 / 21.918000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000089.png` | 881686 | 89 / 21.957000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000090.png` | 889540 | 90 / 21.987000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000091.png` | 888371 | 91 / 22.018000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000092.png` | 905863 | 92 / 22.057000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000093.png` | 891375 | 93 / 22.088000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000094.png` | 905635 | 94 / 22.118000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000095.png` | 910987 | 95 / 22.158000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000096.png` | 902835 | 96 / 22.189000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000097.png` | 910869 | 97 / 22.219000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000098.png` | 909389 | 98 / 22.250000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000099.png` | 909390 | 99 / 22.290000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000100.png` | 909925 | 100 / 22.321000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000101.png` | 910620 | 101 / 22.353000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000102.png` | 883190 | 102 / 22.385000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000103.png` | 898676 | 103 / 22.423000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000104.png` | 893478 | 104 / 22.455000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000105.png` | 888462 | 105 / 22.485000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000106.png` | 902214 | 106 / 22.516000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000107.png` | 892599 | 107 / 22.555000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000108.png` | 897564 | 108 / 22.587000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000109.png` | 898864 | 109 / 22.618000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000110.png` | 898523 | 110 / 22.657000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000111.png` | 898966 | 111 / 22.688000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000112.png` | 898708 | 112 / 22.719000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000113.png` | 898693 | 113 / 22.750000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000114.png` | 898917 | 114 / 22.790000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000115.png` | 900635 | 115 / 22.821000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000116.png` | 900169 | 116 / 22.853000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000117.png` | 900696 | 117 / 22.884000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000118.png` | 900775 | 118 / 22.922000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000119.png` | 901020 | 119 / 22.954000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000120.png` | 900720 | 120 / 22.984000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000121.png` | 900352 | 121 / 23.024000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000122.png` | 900611 | 122 / 23.055000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000123.png` | 900752 | 123 / 23.086000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000124.png` | 900448 | 124 / 23.117000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000125.png` | 901039 | 125 / 23.155000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000126.png` | 900846 | 126 / 23.186000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000127.png` | 902047 | 127 / 23.216000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000128.png` | 901224 | 128 / 23.255000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000129.png` | 902203 | 129 / 23.288000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000130.png` | 901565 | 130 / 23.318000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000131.png` | 901759 | 131 / 23.356000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000132.png` | 901044 | 132 / 23.387000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000133.png` | 902202 | 133 / 23.418000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000134.png` | 901528 | 134 / 23.450000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000135.png` | 902774 | 135 / 23.527000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000136.png` | 895413 | 136 / 24.532000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000137.png` | 893592 | 137 / 25.533000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000138.png` | 893574 | 138 / 26.534000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000139.png` | 893586 | 139 / 27.550000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000140.png` | 893071 | 140 / 28.552000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000141.png` | 893431 | 141 / 29.558000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000142.png` | 893374 | 142 / 30.559000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000143.png` | 895812 | 143 / 31.567000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000144.png` | 654296 | 144 / 31.594000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000145.png` | 641548 | 145 / 31.627000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000146.png` | 648077 | 146 / 31.687000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000147.png` | 636378 | 147 / 31.719000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000148.png` | 636244 | 148 / 31.750000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000149.png` | 637949 | 149 / 31.781000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000150.png` | 640698 | 150 / 31.819000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000151.png` | 644603 | 151 / 31.850000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000152.png` | 648282 | 152 / 31.882000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000153.png` | 648979 | 153 / 31.920000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000154.png` | 649852 | 154 / 31.950000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000155.png` | 647537 | 155 / 31.983000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000156.png` | 501816 | 156 / 32.020000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000157.png` | 491488 | 157 / 32.052000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000158.png` | 490083 | 158 / 32.081000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000159.png` | 484973 | 159 / 32.119000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000160.png` | 485692 | 160 / 32.151000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000161.png` | 485663 | 161 / 32.183000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000162.png` | 486262 | 162 / 32.221000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000163.png` | 491059 | 163 / 32.253000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000164.png` | 1066253 | 164 / 32.284000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000165.png` | 1048992 | 165 / 32.315000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000166.png` | 1033493 | 166 / 32.353000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000167.png` | 1038076 | 167 / 32.384000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000168.png` | 1035736 | 168 / 32.416000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000169.png` | 1036493 | 169 / 32.448000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000170.png` | 1035780 | 170 / 32.487000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000171.png` | 1036065 | 171 / 32.518000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000172.png` | 1035567 | 172 / 32.549000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000173.png` | 1036416 | 173 / 32.587000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000174.png` | 1036200 | 174 / 32.617000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000175.png` | 1040476 | 175 / 32.649000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000176.png` | 1039190 | 176 / 32.687000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000177.png` | 1039638 | 177 / 32.719000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000178.png` | 1039254 | 178 / 32.751000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000179.png` | 1039373 | 179 / 32.783000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000180.png` | 1039387 | 180 / 32.814000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000181.png` | 1039060 | 181 / 32.853000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000182.png` | 1039383 | 182 / 32.884000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000183.png` | 1039621 | 183 / 32.915000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000184.png` | 1039195 | 184 / 32.954000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000185.png` | 1040213 | 185 / 32.985000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000186.png` | 1040679 | 186 / 33.014000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000187.png` | 1040269 | 187 / 33.052000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000188.png` | 1039957 | 188 / 33.083000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000189.png` | 1040166 | 189 / 33.114000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000190.png` | 1040248 | 190 / 33.152000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000191.png` | 1040184 | 191 / 33.182000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000192.png` | 1040140 | 192 / 33.215000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000193.png` | 1039788 | 193 / 33.255000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000194.png` | 1039755 | 194 / 33.285000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000195.png` | 1040901 | 195 / 33.316000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000196.png` | 1039845 | 196 / 33.354000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000197.png` | 1040188 | 197 / 33.385000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000198.png` | 1040479 | 198 / 33.415000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000199.png` | 1040313 | 199 / 33.453000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000200.png` | 1039896 | 200 / 33.482000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000201.png` | 1040546 | 201 / 33.519000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000202.png` | 1040335 | 202 / 33.550000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000203.png` | 1059796 | 203 / 33.581000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000204.png` | 1048534 | 204 / 33.621000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000205.png` | 1048104 | 205 / 33.696000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000206.png` | 1030953 | 206 / 34.721000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000207.png` | 1027214 | 207 / 35.722000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000208.png` | 1025119 | 208 / 36.730000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000209.png` | 1024864 | 209 / 37.737000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000210.png` | 1024529 | 210 / 38.746000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000211.png` | 1023992 | 211 / 39.749000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000212.png` | 1024210 | 212 / 40.766000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000213.png` | 1024358 | 213 / 41.781000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000214.png` | 1024035 | 214 / 42.782000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000215.png` | 1024604 | 215 / 43.788000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000216.png` | 874784 | 216 / 44.761000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000217.png` | 877940 | 217 / 44.785000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000218.png` | 879506 | 218 / 44.814000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000219.png` | 885433 | 219 / 44.851000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000220.png` | 893548 | 220 / 44.882000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000221.png` | 892266 | 221 / 44.913000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000222.png` | 902956 | 222 / 44.949000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000223.png` | 904301 | 223 / 44.980000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000224.png` | 912711 | 224 / 45.019000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000225.png` | 907356 | 225 / 45.051000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000226.png` | 924325 | 226 / 45.141000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000227.png` | 821703 | 227 / 45.217000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000228.png` | 803714 | 228 / 45.236000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000229.png` | 799156 | 229 / 45.266000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000230.png` | 800088 | 230 / 45.298000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000231.png` | 798052 | 231 / 45.337000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000232.png` | 796736 | 232 / 45.368000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000233.png` | 796453 | 233 / 45.399000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000234.png` | 796312 | 234 / 45.437000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000235.png` | 796396 | 235 / 45.468000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000236.png` | 796522 | 236 / 45.500000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000237.png` | 796281 | 237 / 45.530000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000238.png` | 797985 | 238 / 45.569000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000239.png` | 797877 | 239 / 45.599000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000240.png` | 798205 | 240 / 45.630000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000241.png` | 857285 | 241 / 45.670000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000242.png` | 846499 | 242 / 45.701000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000243.png` | 844388 | 243 / 45.733000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000244.png` | 838508 | 244 / 45.764000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000245.png` | 838527 | 245 / 45.796000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000246.png` | 837284 | 246 / 45.834000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000247.png` | 833200 | 247 / 45.865000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000248.png` | 835382 | 248 / 45.902000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000249.png` | 972066 | 249 / 45.933000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000250.png` | 957572 | 250 / 45.965000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000251.png` | 954986 | 251 / 45.997000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000252.png` | 943421 | 252 / 46.036000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000253.png` | 942115 | 253 / 46.068000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000254.png` | 941369 | 254 / 46.098000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000255.png` | 940469 | 255 / 46.136000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000256.png` | 939941 | 256 / 46.167000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000257.png` | 939608 | 257 / 46.198000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000258.png` | 1090261 | 258 / 46.238000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000259.png` | 1058159 | 259 / 46.268000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000260.png` | 1053594 | 260 / 46.301000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000261.png` | 1052916 | 261 / 46.331000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000262.png` | 1052235 | 262 / 46.370000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000263.png` | 1052070 | 263 / 46.402000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000264.png` | 1052024 | 264 / 46.433000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000265.png` | 1052545 | 265 / 46.465000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000266.png` | 1052065 | 266 / 46.496000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000267.png` | 1059918 | 267 / 46.535000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000268.png` | 1059415 | 268 / 46.565000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000269.png` | 1060458 | 269 / 46.604000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000270.png` | 1055729 | 270 / 46.637000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000271.png` | 1057020 | 271 / 46.667000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000272.png` | 1056400 | 272 / 46.698000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000273.png` | 1056859 | 273 / 46.731000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000274.png` | 1056804 | 274 / 46.770000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000275.png` | 1056868 | 275 / 46.802000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000276.png` | 1055974 | 276 / 46.834000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000277.png` | 1058215 | 277 / 46.864000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000278.png` | 1057157 | 278 / 46.903000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000279.png` | 1059698 | 279 / 46.934000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000280.png` | 1058527 | 280 / 46.965000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000281.png` | 1058573 | 281 / 46.996000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000282.png` | 1058007 | 282 / 47.035000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000283.png` | 1058724 | 283 / 47.067000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000284.png` | 1058058 | 284 / 47.098000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000285.png` | 1058762 | 285 / 47.130000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000286.png` | 1058631 | 286 / 47.169000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000287.png` | 1059095 | 287 / 47.201000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000288.png` | 1058469 | 288 / 47.233000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000289.png` | 1060575 | 289 / 47.264000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000290.png` | 1058866 | 290 / 47.302000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000291.png` | 1059171 | 291 / 47.334000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000292.png` | 1058631 | 292 / 47.364000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000293.png` | 1059289 | 293 / 47.396000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000294.png` | 1058831 | 294 / 47.435000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000295.png` | 1059163 | 295 / 47.467000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000296.png` | 1058938 | 296 / 47.498000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000297.png` | 1059082 | 297 / 47.536000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000298.png` | 1058590 | 298 / 47.567000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000299.png` | 1059890 | 299 / 47.598000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000300.png` | 1059303 | 300 / 47.630000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000301.png` | 1059837 | 301 / 47.667000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000302.png` | 1059716 | 302 / 47.698000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000303.png` | 1059776 | 303 / 47.737000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000304.png` | 1089222 | 304 / 47.767000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000305.png` | 1055948 | 305 / 47.798000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000306.png` | 1052551 | 306 / 47.837000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000307.png` | 1052783 | 307 / 47.868000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000308.png` | 1052290 | 308 / 47.897000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000309.png` | 1052658 | 309 / 47.936000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000310.png` | 1038391 | 310 / 48.956000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000311.png` | 1035019 | 311 / 49.972000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000312.png` | 1034346 | 312 / 50.987000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000313.png` | 1034374 | 313 / 51.990000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000314.png` | 1034425 | 314 / 53.004000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000315.png` | 1034170 | 315 / 54.009000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000316.png` | 1034348 | 316 / 55.014000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000317.png` | 1034388 | 317 / 56.015000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000318.png` | 1034151 | 318 / 57.017000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000319.png` | 1035053 | 319 / 58.021000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000320.png` | 1034376 | 320 / 59.023000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000321.png` | 1034406 | 321 / 60.027000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000322.png` | 368294 | 322 / 60.511000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000323.png` | 362002 | 323 / 60.534000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000324.png` | 361259 | 324 / 60.564000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000325.png` | 360223 | 325 / 60.596000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000326.png` | 360741 | 326 / 60.628000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000327.png` | 360978 | 327 / 60.666000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000328.png` | 360246 | 328 / 60.698000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000329.png` | 360131 | 329 / 60.729000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000330.png` | 360466 | 330 / 60.767000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000331.png` | 359803 | 331 / 60.797000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000332.png` | 376210 | 332 / 60.828000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000333.png` | 366373 | 333 / 60.867000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000334.png` | 365277 | 334 / 60.899000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000335.png` | 361445 | 335 / 60.930000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000336.png` | 360740 | 336 / 60.968000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000337.png` | 361403 | 337 / 60.999000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000338.png` | 362038 | 338 / 61.030000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000339.png` | 361988 | 339 / 61.061000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000340.png` | 361493 | 340 / 61.099000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000341.png` | 361850 | 341 / 61.130000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000342.png` | 361815 | 342 / 61.162000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000343.png` | 353720 | 343 / 61.201000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000344.png` | 481949 | 344 / 61.231000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000345.png` | 547864 | 345 / 61.263000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000346.png` | 614978 | 346 / 61.302000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000347.png` | 664654 | 347 / 61.333000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000348.png` | 681905 | 348 / 61.364000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000349.png` | 708270 | 349 / 61.395000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000350.png` | 712257 | 350 / 61.433000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000351.png` | 729483 | 351 / 61.465000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000352.png` | 720528 | 352 / 61.497000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000353.png` | 727132 | 353 / 61.528000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000354.png` | 706673 | 354 / 61.568000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000355.png` | 704921 | 355 / 61.601000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000356.png` | 700900 | 356 / 61.630000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000357.png` | 702473 | 357 / 61.668000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000358.png` | 702750 | 358 / 61.699000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000359.png` | 706632 | 359 / 61.729000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000360.png` | 705670 | 360 / 61.767000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000361.png` | 705348 | 361 / 61.796000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000362.png` | 706556 | 362 / 61.835000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000363.png` | 705738 | 363 / 61.866000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000364.png` | 706859 | 364 / 61.897000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000365.png` | 706555 | 365 / 61.928000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000366.png` | 706310 | 366 / 61.967000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000367.png` | 705753 | 367 / 61.998000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000368.png` | 706234 | 368 / 62.030000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000369.png` | 706058 | 369 / 62.068000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000370.png` | 706220 | 370 / 62.099000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000371.png` | 706238 | 371 / 62.130000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000372.png` | 706562 | 372 / 62.162000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000373.png` | 706284 | 373 / 62.202000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000374.png` | 706695 | 374 / 62.233000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000375.png` | 706143 | 375 / 62.265000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000376.png` | 706197 | 376 / 62.295000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000377.png` | 706101 | 377 / 62.334000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000378.png` | 706382 | 378 / 62.366000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000379.png` | 706101 | 379 / 62.397000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000380.png` | 706435 | 380 / 62.428000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000381.png` | 706245 | 381 / 62.467000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000382.png` | 706452 | 382 / 62.497000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000383.png` | 706217 | 383 / 62.529000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000384.png` | 707071 | 384 / 62.568000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000385.png` | 706555 | 385 / 62.598000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000386.png` | 706972 | 386 / 62.629000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000387.png` | 706618 | 387 / 62.668000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000388.png` | 707252 | 388 / 62.699000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000389.png` | 706374 | 389 / 62.730000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000390.png` | 706942 | 390 / 62.762000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000391.png` | 706346 | 391 / 62.800000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000392.png` | 706759 | 392 / 62.830000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000393.png` | 706371 | 393 / 62.862000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000394.png` | 707312 | 394 / 62.900000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000395.png` | 706863 | 395 / 62.931000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000396.png` | 707302 | 396 / 63.944000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000397.png` | 706752 | 397 / 64.948000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000398.png` | 707224 | 398 / 65.954000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000399.png` | 706775 | 399 / 66.963000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000400.png` | 707107 | 400 / 67.968000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000401.png` | 706786 | 401 / 68.977000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000402.png` | 707088 | 402 / 69.993000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000403.png` | 706656 | 403 / 71.000000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000404.png` | 707192 | 404 / 72.001000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000405.png` | 718225 | 405 / 73.002000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000406.png` | 698612 | 406 / 74.005000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000407.png` | 695167 | 407 / 75.009000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000408.png` | 606973 | 408 / 75.343000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000409.png` | 591043 | 409 / 75.367000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000410.png` | 588135 | 410 / 75.397000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000411.png` | 586454 | 411 / 75.429000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000412.png` | 585640 | 412 / 75.468000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000413.png` | 587367 | 413 / 75.499000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000414.png` | 587205 | 414 / 75.531000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000415.png` | 587348 | 415 / 75.562000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000416.png` | 586806 | 416 / 75.594000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000417.png` | 586998 | 417 / 75.633000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000418.png` | 586730 | 418 / 75.663000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000419.png` | 587949 | 419 / 75.710000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000420.png` | 586126 | 420 / 75.731000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000421.png` | 594850 | 421 / 75.763000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000422.png` | 593950 | 422 / 75.799000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000423.png` | 596222 | 423 / 75.827000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000424.png` | 594889 | 424 / 75.867000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000425.png` | 596522 | 425 / 75.900000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000426.png` | 596718 | 426 / 75.938000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000427.png` | 598462 | 427 / 75.969000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000428.png` | 597654 | 428 / 75.996000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000429.png` | 598861 | 429 / 76.034000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000430.png` | 598619 | 430 / 76.066000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000431.png` | 598304 | 431 / 76.101000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000432.png` | 596860 | 432 / 76.129000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000433.png` | 597073 | 433 / 76.160000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000434.png` | 597763 | 434 / 76.199000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000435.png` | 597745 | 435 / 76.229000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000436.png` | 598090 | 436 / 76.260000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000437.png` | 598262 | 437 / 76.299000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000438.png` | 598140 | 438 / 76.330000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000439.png` | 598852 | 439 / 76.362000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000440.png` | 598508 | 440 / 76.400000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000441.png` | 598559 | 441 / 76.430000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000442.png` | 598582 | 442 / 76.461000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000443.png` | 598880 | 443 / 76.501000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000444.png` | 598496 | 444 / 76.532000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000445.png` | 598551 | 445 / 76.563000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000446.png` | 598666 | 446 / 76.594000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000447.png` | 598618 | 447 / 76.633000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000448.png` | 598484 | 448 / 76.664000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000449.png` | 598696 | 449 / 76.695000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000450.png` | 598634 | 450 / 76.734000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000451.png` | 598738 | 451 / 76.764000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000452.png` | 598393 | 452 / 76.796000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000453.png` | 598663 | 453 / 76.827000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000454.png` | 598564 | 454 / 76.866000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000455.png` | 598512 | 455 / 76.898000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000456.png` | 598476 | 456 / 76.929000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000457.png` | 598425 | 457 / 76.961000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000458.png` | 598412 | 458 / 77.000000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000459.png` | 598678 | 459 / 77.033000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000460.png` | 598582 | 460 / 77.063000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000461.png` | 598614 | 461 / 77.095000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000462.png` | 598676 | 462 / 78.109000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000463.png` | 598636 | 463 / 79.112000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000464.png` | 598580 | 464 / 80.127000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000465.png` | 598690 | 465 / 81.129000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000466.png` | 598559 | 466 / 82.136000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000467.png` | 598630 | 467 / 83.142000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000468.png` | 598571 | 468 / 84.157000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000469.png` | 599184 | 469 / 84.977000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000470.png` | 598585 | 470 / 84.999000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000471.png` | 598512 | 471 / 85.031000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000472.png` | 598987 | 472 / 85.063000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000473.png` | 598988 | 473 / 85.094000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000474.png` | 599133 | 474 / 85.150000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000475.png` | 595765 | 475 / 85.176000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000476.png` | 96891 | 476 / 85.205000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000477.png` | 102012 | 477 / 85.237000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000478.png` | 124241 | 478 / 85.268000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000479.png` | 125739 | 479 / 85.306000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000480.png` | 126161 | 480 / 85.335000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000481.png` | 450562 | 481 / 85.366000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000482.png` | 451023 | 482 / 85.404000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000483.png` | 450358 | 483 / 85.434000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000484.png` | 468326 | 484 / 85.467000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000485.png` | 472805 | 485 / 85.497000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000486.png` | 473997 | 486 / 85.536000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000487.png` | 473507 | 487 / 85.568000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000488.png` | 472710 | 488 / 85.598000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000489.png` | 472545 | 489 / 85.637000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000490.png` | 472829 | 490 / 85.668000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000491.png` | 472421 | 491 / 85.698000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000492.png` | 472214 | 492 / 85.737000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000493.png` | 472665 | 493 / 85.769000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000494.png` | 472147 | 494 / 85.800000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000495.png` | 472323 | 495 / 85.831000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000496.png` | 473027 | 496 / 85.869000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000497.png` | 472737 | 497 / 85.900000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000498.png` | 472413 | 498 / 85.932000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000499.png` | 472782 | 499 / 85.970000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000500.png` | 472678 | 500 / 86.002000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000501.png` | 472547 | 501 / 86.033000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000502.png` | 472856 | 502 / 86.064000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000503.png` | 472542 | 503 / 86.102000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000504.png` | 472624 | 504 / 86.132000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000505.png` | 472742 | 505 / 86.163000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000506.png` | 488087 | 506 / 86.203000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000507.png` | 477445 | 507 / 86.232000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000508.png` | 476658 | 508 / 86.270000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000509.png` | 476229 | 509 / 86.301000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000510.png` | 476280 | 510 / 86.332000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000511.png` | 475966 | 511 / 86.363000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000512.png` | 475994 | 512 / 86.403000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000513.png` | 476128 | 513 / 86.434000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000514.png` | 476057 | 514 / 86.469000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000515.png` | 475854 | 515 / 86.503000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000516.png` | 476324 | 516 / 86.535000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000517.png` | 475980 | 517 / 86.566000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000518.png` | 475340 | 518 / 86.598000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000519.png` | 475513 | 519 / 86.673000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000520.png` | 475502 | 520 / 87.689000 | 원해상도 녹화 장면 PNG |
| `ko/frames/000521.png` | 475602 | 521 / 88.693000 | 원해상도 녹화 장면 PNG |
| `ko/MNC-demo-R1-ko.pdf` | 305945 | — | 해당 언어 저장 R1 시연 보고서, 2페이지 |
| `vi/vi-original-timeline.mp4` | 2108052 | — | 원 시간·원 프레임 전체 MP4(손실 압축) |
| `vi/vi-whole-recording-10fps-timed.gif` | 97544318 | — | 단일 전체 녹화 GIF; 샘플링/시간은 MEDIA-DETAILS 참조 |
| `vi/frames/000001.png` | 334073 | 1 / 0.000000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000002.png` | 339633 | 2 / 0.020000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000003.png` | 343059 | 3 / 0.059000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000004.png` | 345465 | 4 / 0.082000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000005.png` | 345314 | 5 / 0.115000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000006.png` | 344382 | 6 / 0.145000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000007.png` | 345538 | 7 / 0.183000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000008.png` | 349221 | 8 / 0.214000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000009.png` | 351188 | 9 / 0.245000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000010.png` | 357496 | 10 / 0.284000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000011.png` | 454181 | 11 / 0.314000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000012.png` | 430380 | 12 / 0.345000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000013.png` | 436702 | 13 / 0.384000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000014.png` | 454541 | 14 / 0.413000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000015.png` | 463378 | 15 / 0.445000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000016.png` | 482960 | 16 / 0.484000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000017.png` | 491718 | 17 / 0.515000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000018.png` | 496741 | 18 / 0.547000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000019.png` | 496654 | 19 / 0.579000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000020.png` | 502761 | 20 / 0.616000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000021.png` | 501598 | 21 / 0.647000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000022.png` | 510952 | 22 / 0.678000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000023.png` | 502777 | 23 / 0.718000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000024.png` | 503338 | 24 / 0.749000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000025.png` | 500560 | 25 / 0.780000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000026.png` | 500784 | 26 / 0.818000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000027.png` | 502008 | 27 / 0.849000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000028.png` | 501422 | 28 / 0.879000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000029.png` | 502933 | 29 / 0.918000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000030.png` | 501972 | 30 / 0.948000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000031.png` | 503533 | 31 / 0.980000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000032.png` | 502560 | 32 / 1.017000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000033.png` | 498051 | 33 / 1.049000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000034.png` | 500788 | 34 / 1.081000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000035.png` | 499246 | 35 / 1.112000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000036.png` | 497179 | 36 / 1.150000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000037.png` | 497670 | 37 / 1.182000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000038.png` | 497310 | 38 / 1.213000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000039.png` | 497064 | 39 / 1.245000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000040.png` | 496709 | 40 / 1.284000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000041.png` | 496759 | 41 / 1.315000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000042.png` | 496450 | 42 / 1.346000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000043.png` | 497036 | 43 / 1.384000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000044.png` | 496477 | 44 / 1.414000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000045.png` | 496651 | 45 / 1.446000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000046.png` | 496836 | 46 / 1.483000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000047.png` | 497085 | 47 / 1.515000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000048.png` | 496934 | 48 / 1.545000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000049.png` | 497003 | 49 / 1.584000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000050.png` | 496707 | 50 / 1.615000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000051.png` | 496730 | 51 / 1.645000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000052.png` | 496559 | 52 / 1.678000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000053.png` | 496794 | 53 / 1.716000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000054.png` | 496667 | 54 / 1.747000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000055.png` | 496941 | 55 / 1.778000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000056.png` | 496670 | 56 / 1.817000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000057.png` | 496909 | 57 / 1.848000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000058.png` | 496799 | 58 / 1.879000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000059.png` | 496842 | 59 / 1.918000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000060.png` | 496838 | 60 / 1.949000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000061.png` | 497004 | 61 / 1.981000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000062.png` | 496884 | 62 / 2.012000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000063.png` | 496892 | 63 / 2.051000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000064.png` | 496808 | 64 / 2.081000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000065.png` | 495326 | 65 / 2.609000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000066.png` | 494813 | 66 / 3.146000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000067.png` | 494753 | 67 / 3.691000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000068.png` | 494538 | 68 / 4.222000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000069.png` | 494821 | 69 / 4.754000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000070.png` | 494872 | 70 / 5.299000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000071.png` | 494607 | 71 / 5.844000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000072.png` | 494742 | 72 / 6.377000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000073.png` | 494516 | 73 / 6.914000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000074.png` | 494680 | 74 / 7.446000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000075.png` | 494536 | 75 / 7.984000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000076.png` | 494552 | 76 / 8.516000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000077.png` | 494767 | 77 / 9.049000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000078.png` | 868754 | 78 / 9.191000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000079.png` | 880889 | 79 / 9.210000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000080.png` | 874420 | 80 / 9.241000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000081.png` | 886740 | 81 / 9.273000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000082.png` | 891713 | 82 / 9.313000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000083.png` | 895303 | 83 / 9.344000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000084.png` | 897143 | 84 / 9.375000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000085.png` | 906154 | 85 / 9.406000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000086.png` | 903047 | 86 / 9.445000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000087.png` | 922221 | 87 / 9.477000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000088.png` | 926035 | 88 / 9.509000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000089.png` | 916841 | 89 / 9.539000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000090.png` | 918622 | 90 / 9.577000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000091.png` | 928603 | 91 / 9.608000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000092.png` | 919730 | 92 / 9.640000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000093.png` | 925954 | 93 / 9.679000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000094.png` | 926819 | 94 / 9.709000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000095.png` | 926364 | 95 / 9.740000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000096.png` | 926901 | 96 / 9.778000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000097.png` | 927594 | 97 / 9.809000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000098.png` | 927620 | 98 / 9.841000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000099.png` | 929468 | 99 / 9.872000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000100.png` | 928959 | 100 / 9.911000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000101.png` | 929441 | 101 / 9.943000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000102.png` | 897742 | 102 / 9.974000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000103.png` | 914400 | 103 / 10.006000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000104.png` | 900673 | 104 / 10.045000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000105.png` | 906369 | 105 / 10.077000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000106.png` | 906693 | 106 / 10.107000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000107.png` | 907701 | 107 / 10.139000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000108.png` | 908487 | 108 / 10.177000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000109.png` | 914942 | 109 / 10.208000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000110.png` | 912152 | 110 / 10.240000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000111.png` | 914368 | 111 / 10.279000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000112.png` | 914580 | 112 / 10.310000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000113.png` | 914492 | 113 / 10.340000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000114.png` | 914640 | 114 / 10.379000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000115.png` | 915637 | 115 / 10.410000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000116.png` | 915318 | 116 / 10.442000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000117.png` | 915550 | 117 / 10.473000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000118.png` | 915594 | 118 / 10.512000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000119.png` | 916734 | 119 / 10.543000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000120.png` | 916454 | 120 / 10.574000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000121.png` | 917056 | 121 / 10.605000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000122.png` | 916424 | 122 / 10.644000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000123.png` | 916899 | 123 / 10.675000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000124.png` | 916670 | 124 / 10.707000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000125.png` | 916510 | 125 / 10.739000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000126.png` | 916406 | 126 / 10.777000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000127.png` | 916991 | 127 / 10.808000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000128.png` | 916553 | 128 / 10.840000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000129.png` | 917660 | 129 / 10.918000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000130.png` | 917306 | 130 / 11.189000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000131.png` | 911463 | 131 / 11.727000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000132.png` | 910120 | 132 / 12.263000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000133.png` | 906613 | 133 / 12.796000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000134.png` | 905836 | 134 / 13.332000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000135.png` | 905951 | 135 / 13.868000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000136.png` | 905992 | 136 / 14.403000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000137.png` | 905414 | 137 / 14.938000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000138.png` | 915689 | 138 / 15.472000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000139.png` | 910201 | 139 / 16.005000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000140.png` | 668694 | 140 / 16.261000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000141.png` | 659530 | 141 / 16.287000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000142.png` | 673651 | 142 / 16.324000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000143.png` | 657658 | 143 / 16.347000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000144.png` | 658367 | 144 / 16.385000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000145.png` | 660147 | 145 / 16.416000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000146.png` | 662944 | 146 / 16.447000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000147.png` | 666709 | 147 / 16.479000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000148.png` | 671530 | 148 / 16.517000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000149.png` | 674821 | 149 / 16.549000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000150.png` | 676125 | 150 / 16.580000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000151.png` | 676260 | 151 / 16.619000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000152.png` | 526719 | 152 / 16.653000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000153.png` | 515312 | 153 / 16.682000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000154.png` | 513725 | 154 / 16.713000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000155.png` | 508386 | 155 / 16.752000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000156.png` | 508275 | 156 / 16.784000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000157.png` | 508340 | 157 / 16.815000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000158.png` | 508354 | 158 / 16.846000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000159.png` | 508760 | 159 / 16.886000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000160.png` | 510660 | 160 / 16.917000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000161.png` | 1061874 | 161 / 16.949000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000162.png` | 972088 | 162 / 16.981000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000163.png` | 950416 | 163 / 17.019000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000164.png` | 947384 | 164 / 17.049000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000165.png` | 937515 | 165 / 17.081000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000166.png` | 939336 | 166 / 17.113000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000167.png` | 938257 | 167 / 17.151000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000168.png` | 934555 | 168 / 17.183000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000169.png` | 936865 | 169 / 17.214000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000170.png` | 937580 | 170 / 17.252000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000171.png` | 941731 | 171 / 17.293000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000172.png` | 941629 | 172 / 17.367000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000173.png` | 841043 | 173 / 17.440000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000174.png` | 834780 | 174 / 17.462000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000175.png` | 820167 | 175 / 17.494000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000176.png` | 825795 | 176 / 17.524000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000177.png` | 834736 | 177 / 17.557000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000178.png` | 827139 | 178 / 17.595000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000179.png` | 828557 | 179 / 17.626000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000180.png` | 831624 | 180 / 17.657000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000181.png` | 829473 | 181 / 17.697000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000182.png` | 831419 | 182 / 17.728000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000183.png` | 829622 | 183 / 17.760000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000184.png` | 832922 | 184 / 17.792000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000185.png` | 832629 | 185 / 17.823000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000186.png` | 831235 | 186 / 17.861000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000187.png` | 830709 | 187 / 17.893000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000188.png` | 830848 | 188 / 17.924000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000189.png` | 830477 | 189 / 17.964000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000190.png` | 830548 | 190 / 17.995000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000191.png` | 830173 | 191 / 18.026000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000192.png` | 830707 | 192 / 18.058000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000193.png` | 830638 | 193 / 18.096000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000194.png` | 832845 | 194 / 18.127000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000195.png` | 832471 | 195 / 18.157000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000196.png` | 832446 | 196 / 18.195000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000197.png` | 832218 | 197 / 18.227000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000198.png` | 832746 | 198 / 18.258000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000199.png` | 832440 | 199 / 18.297000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000200.png` | 832842 | 200 / 18.329000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000201.png` | 833068 | 201 / 18.360000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000202.png` | 833384 | 202 / 18.391000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000203.png` | 829293 | 203 / 18.423000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000204.png` | 813470 | 204 / 18.463000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000205.png` | 811304 | 205 / 18.494000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000206.png` | 811031 | 206 / 18.526000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000207.png` | 811312 | 207 / 18.557000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000208.png` | 811470 | 208 / 18.596000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000209.png` | 811469 | 209 / 18.626000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000210.png` | 811463 | 210 / 18.657000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000211.png` | 811327 | 211 / 18.730000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000212.png` | 811571 | 212 / 18.800000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000213.png` | 812955 | 213 / 18.824000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000214.png` | 882045 | 214 / 18.855000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000215.png` | 869759 | 215 / 18.885000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000216.png` | 867913 | 216 / 18.923000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000217.png` | 861102 | 217 / 18.954000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000218.png` | 863990 | 218 / 18.985000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000219.png` | 860836 | 219 / 19.023000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000220.png` | 853451 | 220 / 19.056000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000221.png` | 858255 | 221 / 19.087000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000222.png` | 1012638 | 222 / 19.125000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000223.png` | 982714 | 223 / 19.155000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000224.png` | 978427 | 224 / 19.185000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000225.png` | 978333 | 225 / 19.218000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000226.png` | 977562 | 226 / 19.257000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000227.png` | 978240 | 227 / 19.290000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000228.png` | 977524 | 228 / 19.321000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000229.png` | 978537 | 229 / 19.352000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000230.png` | 1109975 | 230 / 19.384000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000231.png` | 1073610 | 231 / 19.423000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000232.png` | 1078272 | 232 / 19.453000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000233.png` | 1073865 | 233 / 19.485000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000234.png` | 1070927 | 234 / 19.523000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000235.png` | 1070867 | 235 / 19.555000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000236.png` | 1070673 | 236 / 19.587000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000237.png` | 1070503 | 237 / 19.618000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000238.png` | 1070189 | 238 / 19.656000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000239.png` | 1078354 | 239 / 19.689000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000240.png` | 1077035 | 240 / 19.723000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000241.png` | 1072597 | 241 / 19.751000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000242.png` | 1074381 | 242 / 19.790000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000243.png` | 1072519 | 243 / 19.820000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000244.png` | 1071899 | 244 / 19.851000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000245.png` | 1071614 | 245 / 19.891000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000246.png` | 1072191 | 246 / 19.922000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000247.png` | 1071091 | 247 / 19.953000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000248.png` | 1071925 | 248 / 19.984000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000249.png` | 1072070 | 249 / 20.023000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000250.png` | 1071885 | 250 / 20.054000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000251.png` | 1074246 | 251 / 20.084000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000252.png` | 1074109 | 252 / 20.123000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000253.png` | 1073698 | 253 / 20.155000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000254.png` | 1074293 | 254 / 20.186000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000255.png` | 1074210 | 255 / 20.217000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000256.png` | 1073878 | 256 / 20.258000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000257.png` | 1074045 | 257 / 20.288000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000258.png` | 1073610 | 258 / 20.319000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000259.png` | 1073396 | 259 / 20.350000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000260.png` | 1073666 | 260 / 20.388000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000261.png` | 1075099 | 261 / 20.420000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000262.png` | 1073804 | 262 / 20.453000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000263.png` | 1074173 | 263 / 20.490000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000264.png` | 1074343 | 264 / 20.520000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000265.png` | 1074348 | 265 / 20.551000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000266.png` | 1073656 | 266 / 20.591000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000267.png` | 1074586 | 267 / 20.623000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000268.png` | 1074253 | 268 / 20.655000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000269.png` | 1074048 | 269 / 20.686000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000270.png` | 1074208 | 270 / 20.718000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000271.png` | 1075120 | 271 / 20.758000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000272.png` | 1074655 | 272 / 20.789000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000273.png` | 1075134 | 273 / 20.820000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000274.png` | 1074537 | 274 / 20.850000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000275.png` | 1074849 | 275 / 20.890000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000276.png` | 1074461 | 276 / 20.922000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000277.png` | 1072149 | 277 / 20.954000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000278.png` | 1069412 | 278 / 20.985000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000279.png` | 1071343 | 279 / 21.025000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000280.png` | 1071193 | 280 / 21.055000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000281.png` | 1071341 | 281 / 21.087000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000282.png` | 1071224 | 282 / 21.163000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000283.png` | 1070948 | 283 / 21.346000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000284.png` | 1071001 | 284 / 21.882000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000285.png` | 1070962 | 285 / 22.416000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000286.png` | 1071001 | 286 / 22.952000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000287.png` | 1071045 | 287 / 23.488000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000288.png` | 1070722 | 288 / 24.019000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000289.png` | 1070896 | 289 / 24.562000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000290.png` | 1070918 | 290 / 25.100000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000291.png` | 1071554 | 291 / 25.633000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000292.png` | 1071264 | 292 / 26.167000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000293.png` | 1071387 | 293 / 26.702000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000294.png` | 1071205 | 294 / 27.240000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000295.png` | 1071467 | 295 / 27.775000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000296.png` | 1070878 | 296 / 28.313000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000297.png` | 1071011 | 297 / 28.844000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000298.png` | 1070779 | 298 / 29.380000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000299.png` | 1071055 | 299 / 29.917000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000300.png` | 395272 | 300 / 30.041000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000301.png` | 388034 | 301 / 30.063000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000302.png` | 387224 | 302 / 30.093000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000303.png` | 386318 | 303 / 30.124000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000304.png` | 394606 | 304 / 30.163000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000305.png` | 386104 | 305 / 30.195000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000306.png` | 385887 | 306 / 30.226000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000307.png` | 385891 | 307 / 30.258000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000308.png` | 385936 | 308 / 30.297000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000309.png` | 413021 | 309 / 30.328000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000310.png` | 401392 | 310 / 30.359000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000311.png` | 400113 | 311 / 30.391000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000312.png` | 394564 | 312 / 30.429000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000313.png` | 395951 | 313 / 30.462000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000314.png` | 394896 | 314 / 30.492000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000315.png` | 395927 | 315 / 30.523000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000316.png` | 396176 | 316 / 30.563000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000317.png` | 396231 | 317 / 30.594000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000318.png` | 396160 | 318 / 30.624000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000319.png` | 396101 | 319 / 30.657000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000320.png` | 396039 | 320 / 30.695000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000321.png` | 407091 | 321 / 30.725000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000322.png` | 543176 | 322 / 30.764000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000323.png` | 609258 | 323 / 30.796000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000324.png` | 649510 | 324 / 30.828000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000325.png` | 699935 | 325 / 30.860000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000326.png` | 718395 | 326 / 30.890000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000327.png` | 737877 | 327 / 30.928000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000328.png` | 738524 | 328 / 30.959000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000329.png` | 765918 | 329 / 30.990000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000330.png` | 756194 | 330 / 31.029000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000331.png` | 754333 | 331 / 31.060000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000332.png` | 740443 | 332 / 31.090000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000333.png` | 619678 | 333 / 31.128000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000334.png` | 602321 | 334 / 31.159000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000335.png` | 600052 | 335 / 31.197000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000336.png` | 599413 | 336 / 31.227000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000337.png` | 599644 | 337 / 31.258000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000338.png` | 600212 | 338 / 31.289000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000339.png` | 600123 | 339 / 31.329000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000340.png` | 597527 | 340 / 31.359000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000341.png` | 597376 | 341 / 31.390000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000342.png` | 597165 | 342 / 31.427000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000343.png` | 597636 | 343 / 31.468000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000344.png` | 593276 | 344 / 31.497000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000345.png` | 603822 | 345 / 31.537000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000346.png` | 602859 | 346 / 31.559000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000347.png` | 606850 | 347 / 31.590000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000348.png` | 606106 | 348 / 31.628000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000349.png` | 604650 | 349 / 31.659000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000350.png` | 603658 | 350 / 31.689000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000351.png` | 603696 | 351 / 31.727000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000352.png` | 603816 | 352 / 31.759000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000353.png` | 603716 | 353 / 31.797000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000354.png` | 604405 | 354 / 31.828000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000355.png` | 604215 | 355 / 31.859000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000356.png` | 604149 | 356 / 31.889000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000357.png` | 604124 | 357 / 31.930000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000358.png` | 604291 | 358 / 31.960000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000359.png` | 604271 | 359 / 31.992000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000360.png` | 604294 | 360 / 32.024000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000361.png` | 604264 | 361 / 32.061000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000362.png` | 603916 | 362 / 32.092000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000363.png` | 603702 | 363 / 32.123000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000364.png` | 604612 | 364 / 32.163000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000365.png` | 604376 | 365 / 32.194000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000366.png` | 604612 | 366 / 32.224000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000367.png` | 604580 | 367 / 32.263000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000368.png` | 604689 | 368 / 32.296000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000369.png` | 604415 | 369 / 32.327000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000370.png` | 604836 | 370 / 32.357000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000371.png` | 604636 | 371 / 32.396000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000372.png` | 604782 | 372 / 32.427000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000373.png` | 604639 | 373 / 32.458000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000374.png` | 604988 | 374 / 32.490000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000375.png` | 605112 | 375 / 32.529000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000376.png` | 605335 | 376 / 32.561000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000377.png` | 605457 | 377 / 32.592000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000378.png` | 605608 | 378 / 32.624000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000379.png` | 605349 | 379 / 32.656000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000380.png` | 605466 | 380 / 32.694000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000381.png` | 605647 | 381 / 32.724000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000382.png` | 605624 | 382 / 32.756000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000383.png` | 605574 | 383 / 32.796000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000384.png` | 606149 | 384 / 32.828000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000385.png` | 605771 | 385 / 32.859000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000386.png` | 605898 | 386 / 33.112000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000387.png` | 605860 | 387 / 33.644000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000388.png` | 605931 | 388 / 34.180000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000389.png` | 605885 | 389 / 34.716000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000390.png` | 605848 | 390 / 35.252000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000391.png` | 605856 | 391 / 35.790000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000392.png` | 605918 | 392 / 36.323000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000393.png` | 605973 | 393 / 36.869000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000394.png` | 605660 | 394 / 37.405000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000395.png` | 605629 | 395 / 37.940000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000396.png` | 605494 | 396 / 38.477000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000397.png` | 605713 | 397 / 39.012000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000398.png` | 605520 | 398 / 39.548000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000399.png` | 605507 | 399 / 40.080000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000400.png` | 605559 | 400 / 40.616000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000401.png` | 605650 | 401 / 41.149000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000402.png` | 605514 | 402 / 41.680000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000403.png` | 605531 | 403 / 42.210000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000404.png` | 605798 | 404 / 42.744000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000405.png` | 623103 | 405 / 43.289000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000406.png` | 606186 | 406 / 43.792000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000407.png` | 605071 | 407 / 43.816000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000408.png` | 604289 | 408 / 43.846000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000409.png` | 603901 | 409 / 43.877000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000410.png` | 604410 | 410 / 43.909000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000411.png` | 604528 | 411 / 43.961000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000412.png` | 600570 | 412 / 43.984000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000413.png` | 95951 | 413 / 44.015000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000414.png` | 101421 | 414 / 44.047000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000415.png` | 124216 | 415 / 44.079000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000416.png` | 126289 | 416 / 44.117000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000417.png` | 132285 | 417 / 44.149000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000418.png` | 526523 | 418 / 44.176000 | 원해상도 녹화 장면 PNG |
| `vi/frames/000419.png` | 515460 | 419 / 44.216000 | 원해상도 녹화 장면 PNG |
| `vi/MNC-demo-R1-vi.pdf` | 359659 | — | 해당 언어 저장 R1 시연 보고서, 2페이지 |
| `en/en-original-timeline.mp4` | 2176795 | — | 원 시간·원 프레임 전체 MP4(손실 압축) |
| `en/en-whole-recording-10fps.gif` | 86969705 | — | 단일 전체 녹화 GIF; 샘플링/시간은 MEDIA-DETAILS 참조 |
| `en/frames/000001.png` | 286039 | 1 / 0.000000 | 원해상도 녹화 장면 PNG |
| `en/frames/000002.png` | 292507 | 2 / 0.060000 | 원해상도 녹화 장면 PNG |
| `en/frames/000003.png` | 293493 | 3 / 0.084000 | 원해상도 녹화 장면 PNG |
| `en/frames/000004.png` | 295335 | 4 / 0.114000 | 원해상도 녹화 장면 PNG |
| `en/frames/000005.png` | 295444 | 5 / 0.146000 | 원해상도 녹화 장면 PNG |
| `en/frames/000006.png` | 294910 | 6 / 0.184000 | 원해상도 녹화 장면 PNG |
| `en/frames/000007.png` | 295208 | 7 / 0.215000 | 원해상도 녹화 장면 PNG |
| `en/frames/000008.png` | 295135 | 8 / 0.247000 | 원해상도 녹화 장면 PNG |
| `en/frames/000009.png` | 295246 | 9 / 0.278000 | 원해상도 녹화 장면 PNG |
| `en/frames/000010.png` | 295289 | 10 / 0.317000 | 원해상도 녹화 장면 PNG |
| `en/frames/000011.png` | 390772 | 11 / 0.346000 | 원해상도 녹화 장면 PNG |
| `en/frames/000012.png` | 401207 | 12 / 0.385000 | 원해상도 녹화 장면 PNG |
| `en/frames/000013.png` | 421304 | 13 / 0.416000 | 원해상도 녹화 장면 PNG |
| `en/frames/000014.png` | 431503 | 14 / 0.447000 | 원해상도 녹화 장면 PNG |
| `en/frames/000015.png` | 443159 | 15 / 0.478000 | 원해상도 녹화 장면 PNG |
| `en/frames/000016.png` | 461053 | 16 / 0.518000 | 원해상도 녹화 장면 PNG |
| `en/frames/000017.png` | 466722 | 17 / 0.548000 | 원해상도 녹화 장면 PNG |
| `en/frames/000018.png` | 476664 | 18 / 0.581000 | 원해상도 녹화 장면 PNG |
| `en/frames/000019.png` | 476996 | 19 / 0.612000 | 원해상도 녹화 장면 PNG |
| `en/frames/000020.png` | 479747 | 20 / 0.651000 | 원해상도 녹화 장면 PNG |
| `en/frames/000021.png` | 482899 | 21 / 0.681000 | 원해상도 녹화 장면 PNG |
| `en/frames/000022.png` | 478275 | 22 / 0.713000 | 원해상도 녹화 장면 PNG |
| `en/frames/000023.png` | 476912 | 23 / 0.750000 | 원해상도 녹화 장면 PNG |
| `en/frames/000024.png` | 478236 | 24 / 0.782000 | 원해상도 녹화 장면 PNG |
| `en/frames/000025.png` | 477440 | 25 / 0.813000 | 원해상도 녹화 장면 PNG |
| `en/frames/000026.png` | 478235 | 26 / 0.851000 | 원해상도 녹화 장면 PNG |
| `en/frames/000027.png` | 477066 | 27 / 0.882000 | 원해상도 녹화 장면 PNG |
| `en/frames/000028.png` | 480214 | 28 / 0.913000 | 원해상도 녹화 장면 PNG |
| `en/frames/000029.png` | 477683 | 29 / 0.951000 | 원해상도 녹화 장면 PNG |
| `en/frames/000030.png` | 481254 | 30 / 0.982000 | 원해상도 녹화 장면 PNG |
| `en/frames/000031.png` | 479141 | 31 / 1.013000 | 원해상도 녹화 장면 PNG |
| `en/frames/000032.png` | 476833 | 32 / 1.044000 | 원해상도 녹화 장면 PNG |
| `en/frames/000033.png` | 476231 | 33 / 1.084000 | 원해상도 녹화 장면 PNG |
| `en/frames/000034.png` | 476234 | 34 / 1.116000 | 원해상도 녹화 장면 PNG |
| `en/frames/000035.png` | 476495 | 35 / 1.147000 | 원해상도 녹화 장면 PNG |
| `en/frames/000036.png` | 476733 | 36 / 1.178000 | 원해상도 녹화 장면 PNG |
| `en/frames/000037.png` | 476051 | 37 / 1.217000 | 원해상도 녹화 장면 PNG |
| `en/frames/000038.png` | 475694 | 38 / 1.249000 | 원해상도 녹화 장면 PNG |
| `en/frames/000039.png` | 475774 | 39 / 1.281000 | 원해상도 녹화 장면 PNG |
| `en/frames/000040.png` | 475927 | 40 / 1.312000 | 원해상도 녹화 장면 PNG |
| `en/frames/000041.png` | 475916 | 41 / 1.350000 | 원해상도 녹화 장면 PNG |
| `en/frames/000042.png` | 476696 | 42 / 1.381000 | 원해상도 녹화 장면 PNG |
| `en/frames/000043.png` | 476435 | 43 / 1.411000 | 원해상도 녹화 장면 PNG |
| `en/frames/000044.png` | 476686 | 44 / 1.450000 | 원해상도 녹화 장면 PNG |
| `en/frames/000045.png` | 476549 | 45 / 1.481000 | 원해상도 녹화 장면 PNG |
| `en/frames/000046.png` | 476911 | 46 / 1.511000 | 원해상도 녹화 장면 PNG |
| `en/frames/000047.png` | 476800 | 47 / 1.550000 | 원해상도 녹화 장면 PNG |
| `en/frames/000048.png` | 477097 | 48 / 1.581000 | 원해상도 녹화 장면 PNG |
| `en/frames/000049.png` | 476874 | 49 / 1.612000 | 원해상도 녹화 장면 PNG |
| `en/frames/000050.png` | 477080 | 50 / 1.651000 | 원해상도 녹화 장면 PNG |
| `en/frames/000051.png` | 476971 | 51 / 1.682000 | 원해상도 녹화 장면 PNG |
| `en/frames/000052.png` | 477152 | 52 / 1.713000 | 원해상도 녹화 장면 PNG |
| `en/frames/000053.png` | 477033 | 53 / 1.744000 | 원해상도 녹화 장면 PNG |
| `en/frames/000054.png` | 477461 | 54 / 1.785000 | 원해상도 녹화 장면 PNG |
| `en/frames/000055.png` | 477034 | 55 / 1.815000 | 원해상도 녹화 장면 PNG |
| `en/frames/000056.png` | 477302 | 56 / 1.848000 | 원해상도 녹화 장면 PNG |
| `en/frames/000057.png` | 477138 | 57 / 1.878000 | 원해상도 녹화 장면 PNG |
| `en/frames/000058.png` | 477171 | 58 / 1.918000 | 원해상도 녹화 장면 PNG |
| `en/frames/000059.png` | 477175 | 59 / 1.948000 | 원해상도 녹화 장면 PNG |
| `en/frames/000060.png` | 477487 | 60 / 1.979000 | 원해상도 녹화 장면 PNG |
| `en/frames/000061.png` | 477090 | 61 / 2.011000 | 원해상도 녹화 장면 PNG |
| `en/frames/000062.png` | 477601 | 62 / 2.048000 | 원해상도 녹화 장면 PNG |
| `en/frames/000063.png` | 477165 | 63 / 2.079000 | 원해상도 녹화 장면 PNG |
| `en/frames/000064.png` | 477635 | 64 / 2.155000 | 원해상도 녹화 장면 PNG |
| `en/frames/000065.png` | 476430 | 65 / 3.174000 | 원해상도 녹화 장면 PNG |
| `en/frames/000066.png` | 475233 | 66 / 4.175000 | 원해상도 녹화 장면 PNG |
| `en/frames/000067.png` | 475515 | 67 / 5.188000 | 원해상도 녹화 장면 PNG |
| `en/frames/000068.png` | 475251 | 68 / 6.191000 | 원해상도 녹화 장면 PNG |
| `en/frames/000069.png` | 475288 | 69 / 7.193000 | 원해상도 녹화 장면 PNG |
| `en/frames/000070.png` | 475401 | 70 / 8.200000 | 원해상도 녹화 장면 PNG |
| `en/frames/000071.png` | 475168 | 71 / 9.206000 | 원해상도 녹화 장면 PNG |
| `en/frames/000072.png` | 875439 | 72 / 9.277000 | 원해상도 녹화 장면 PNG |
| `en/frames/000073.png` | 878252 | 73 / 9.299000 | 원해상도 녹화 장면 PNG |
| `en/frames/000074.png` | 877316 | 74 / 9.330000 | 원해상도 녹화 장면 PNG |
| `en/frames/000075.png` | 881369 | 75 / 9.362000 | 원해상도 녹화 장면 PNG |
| `en/frames/000076.png` | 883067 | 76 / 9.400000 | 원해상도 녹화 장면 PNG |
| `en/frames/000077.png` | 891011 | 77 / 9.431000 | 원해상도 녹화 장면 PNG |
| `en/frames/000078.png` | 889139 | 78 / 9.462000 | 원해상도 녹화 장면 PNG |
| `en/frames/000079.png` | 911409 | 79 / 9.500000 | 원해상도 녹화 장면 PNG |
| `en/frames/000080.png` | 897310 | 80 / 9.531000 | 원해상도 녹화 장면 PNG |
| `en/frames/000081.png` | 909096 | 81 / 9.563000 | 원해상도 녹화 장면 PNG |
| `en/frames/000082.png` | 914200 | 82 / 9.594000 | 원해상도 녹화 장면 PNG |
| `en/frames/000083.png` | 920096 | 83 / 9.633000 | 원해상도 녹화 장면 PNG |
| `en/frames/000084.png` | 913314 | 84 / 9.663000 | 원해상도 녹화 장면 PNG |
| `en/frames/000085.png` | 920533 | 85 / 9.694000 | 원해상도 녹화 장면 PNG |
| `en/frames/000086.png` | 919008 | 86 / 9.736000 | 원해상도 녹화 장면 PNG |
| `en/frames/000087.png` | 919373 | 87 / 9.766000 | 원해상도 녹화 장면 PNG |
| `en/frames/000088.png` | 918463 | 88 / 9.797000 | 원해상도 녹화 장면 PNG |
| `en/frames/000089.png` | 918830 | 89 / 9.829000 | 원해상도 녹화 장면 PNG |
| `en/frames/000090.png` | 918594 | 90 / 9.860000 | 원해상도 녹화 장면 PNG |
| `en/frames/000091.png` | 919563 | 91 / 9.899000 | 원해상도 녹화 장면 PNG |
| `en/frames/000092.png` | 918804 | 92 / 9.930000 | 원해상도 녹화 장면 PNG |
| `en/frames/000093.png` | 921461 | 93 / 9.962000 | 원해상도 녹화 장면 PNG |
| `en/frames/000094.png` | 920842 | 94 / 9.999000 | 원해상도 녹화 장면 PNG |
| `en/frames/000095.png` | 921253 | 95 / 10.031000 | 원해상도 녹화 장면 PNG |
| `en/frames/000096.png` | 921334 | 96 / 10.061000 | 원해상도 녹화 장면 PNG |
| `en/frames/000097.png` | 921913 | 97 / 10.099000 | 원해상도 녹화 장면 PNG |
| `en/frames/000098.png` | 921288 | 98 / 10.131000 | 원해상도 녹화 장면 PNG |
| `en/frames/000099.png` | 921580 | 99 / 10.163000 | 원해상도 녹화 장면 PNG |
| `en/frames/000100.png` | 921513 | 100 / 10.194000 | 원해상도 녹화 장면 PNG |
| `en/frames/000101.png` | 921762 | 101 / 10.234000 | 원해상도 녹화 장면 PNG |
| `en/frames/000102.png` | 895710 | 102 / 10.264000 | 원해상도 녹화 장면 PNG |
| `en/frames/000103.png` | 911900 | 103 / 10.296000 | 원해상도 녹화 장면 PNG |
| `en/frames/000104.png` | 895151 | 104 / 10.327000 | 원해상도 녹화 장면 PNG |
| `en/frames/000105.png` | 904032 | 105 / 10.367000 | 원해상도 녹화 장면 PNG |
| `en/frames/000106.png` | 903999 | 106 / 10.398000 | 원해상도 녹화 장면 PNG |
| `en/frames/000107.png` | 905745 | 107 / 10.429000 | 원해상도 녹화 장면 PNG |
| `en/frames/000108.png` | 906021 | 108 / 10.460000 | 원해상도 녹화 장면 PNG |
| `en/frames/000109.png` | 907897 | 109 / 10.499000 | 원해상도 녹화 장면 PNG |
| `en/frames/000110.png` | 907339 | 110 / 10.530000 | 원해상도 녹화 장면 PNG |
| `en/frames/000111.png` | 907860 | 111 / 10.562000 | 원해상도 녹화 장면 PNG |
| `en/frames/000112.png` | 907417 | 112 / 10.593000 | 원해상도 녹화 장면 PNG |
| `en/frames/000113.png` | 913443 | 113 / 10.631000 | 원해상도 녹화 장면 PNG |
| `en/frames/000114.png` | 912114 | 114 / 10.662000 | 원해상도 녹화 장면 PNG |
| `en/frames/000115.png` | 913459 | 115 / 10.701000 | 원해상도 녹화 장면 PNG |
| `en/frames/000116.png` | 912068 | 116 / 10.731000 | 원해상도 녹화 장면 PNG |
| `en/frames/000117.png` | 913346 | 117 / 10.763000 | 원해상도 녹화 장면 PNG |
| `en/frames/000118.png` | 913297 | 118 / 10.801000 | 원해상도 녹화 장면 PNG |
| `en/frames/000119.png` | 914065 | 119 / 10.833000 | 원해상도 녹화 장면 PNG |
| `en/frames/000120.png` | 913129 | 120 / 10.864000 | 원해상도 녹화 장면 PNG |
| `en/frames/000121.png` | 914292 | 121 / 10.894000 | 원해상도 녹화 장면 PNG |
| `en/frames/000122.png` | 913582 | 122 / 10.934000 | 원해상도 녹화 장면 PNG |
| `en/frames/000123.png` | 915039 | 123 / 11.009000 | 원해상도 녹화 장면 PNG |
| `en/frames/000124.png` | 906639 | 124 / 12.015000 | 원해상도 녹화 장면 PNG |
| `en/frames/000125.png` | 904453 | 125 / 13.022000 | 원해상도 녹화 장면 PNG |
| `en/frames/000126.png` | 904781 | 126 / 14.025000 | 원해상도 녹화 장면 PNG |
| `en/frames/000127.png` | 904553 | 127 / 15.038000 | 원해상도 녹화 장면 PNG |
| `en/frames/000128.png` | 903897 | 128 / 16.055000 | 원해상도 녹화 장면 PNG |
| `en/frames/000129.png` | 664164 | 129 / 16.151000 | 원해상도 녹화 장면 PNG |
| `en/frames/000130.png` | 647886 | 130 / 16.184000 | 원해상도 녹화 장면 PNG |
| `en/frames/000131.png` | 645407 | 131 / 16.204000 | 원해상도 녹화 장면 PNG |
| `en/frames/000132.png` | 662715 | 132 / 16.235000 | 원해상도 녹화 장면 PNG |
| `en/frames/000133.png` | 650610 | 133 / 16.274000 | 원해상도 녹화 장면 PNG |
| `en/frames/000134.png` | 654541 | 134 / 16.305000 | 원해상도 녹화 장면 PNG |
| `en/frames/000135.png` | 656837 | 135 / 16.337000 | 원해상도 녹화 장면 PNG |
| `en/frames/000136.png` | 661251 | 136 / 16.368000 | 원해상도 녹화 장면 PNG |
| `en/frames/000137.png` | 662303 | 137 / 16.400000 | 원해상도 녹화 장면 PNG |
| `en/frames/000138.png` | 663091 | 138 / 16.438000 | 원해상도 녹화 장면 PNG |
| `en/frames/000139.png` | 663750 | 139 / 16.469000 | 원해상도 녹화 장면 PNG |
| `en/frames/000140.png` | 663927 | 140 / 16.501000 | 원해상도 녹화 장면 PNG |
| `en/frames/000141.png` | 663702 | 141 / 16.539000 | 원해상도 녹화 장면 PNG |
| `en/frames/000142.png` | 522435 | 142 / 16.572000 | 원해상도 녹화 장면 PNG |
| `en/frames/000143.png` | 510827 | 143 / 16.602000 | 원해상도 녹화 장면 PNG |
| `en/frames/000144.png` | 508792 | 144 / 16.640000 | 원해상도 녹화 장면 PNG |
| `en/frames/000145.png` | 504353 | 145 / 16.671000 | 원해상도 녹화 장면 PNG |
| `en/frames/000146.png` | 504905 | 146 / 16.702000 | 원해상도 녹화 장면 PNG |
| `en/frames/000147.png` | 504968 | 147 / 16.733000 | 원해상도 녹화 장면 PNG |
| `en/frames/000148.png` | 505044 | 148 / 16.772000 | 원해상도 녹화 장면 PNG |
| `en/frames/000149.png` | 505619 | 149 / 16.803000 | 원해상도 녹화 장면 PNG |
| `en/frames/000150.png` | 508755 | 150 / 16.834000 | 원해상도 녹화 장면 PNG |
| `en/frames/000151.png` | 1073294 | 151 / 16.873000 | 원해상도 녹화 장면 PNG |
| `en/frames/000152.png` | 968859 | 152 / 16.903000 | 원해상도 녹화 장면 PNG |
| `en/frames/000153.png` | 950279 | 153 / 16.935000 | 원해상도 녹화 장면 PNG |
| `en/frames/000154.png` | 946967 | 154 / 16.973000 | 원해상도 녹화 장면 PNG |
| `en/frames/000155.png` | 932111 | 155 / 17.004000 | 원해상도 녹화 장면 PNG |
| `en/frames/000156.png` | 930543 | 156 / 17.035000 | 원해상도 녹화 장면 PNG |
| `en/frames/000157.png` | 931578 | 157 / 17.073000 | 원해상도 녹화 장면 PNG |
| `en/frames/000158.png` | 931666 | 158 / 17.104000 | 원해상도 녹화 장면 PNG |
| `en/frames/000159.png` | 931198 | 159 / 17.136000 | 원해상도 녹화 장면 PNG |
| `en/frames/000160.png` | 931351 | 160 / 17.166000 | 원해상도 녹화 장면 PNG |
| `en/frames/000161.png` | 934630 | 161 / 17.212000 | 원해상도 녹화 장면 PNG |
| `en/frames/000162.png` | 840855 | 162 / 17.251000 | 원해상도 녹화 장면 PNG |
| `en/frames/000163.png` | 827034 | 163 / 17.273000 | 원해상도 녹화 장면 PNG |
| `en/frames/000164.png` | 821071 | 164 / 17.304000 | 원해상도 녹화 장면 PNG |
| `en/frames/000165.png` | 822762 | 165 / 17.335000 | 원해상도 녹화 장면 PNG |
| `en/frames/000166.png` | 823842 | 166 / 17.373000 | 원해상도 녹화 장면 PNG |
| `en/frames/000167.png` | 817166 | 167 / 17.405000 | 원해상도 녹화 장면 PNG |
| `en/frames/000168.png` | 820928 | 168 / 17.436000 | 원해상도 녹화 장면 PNG |
| `en/frames/000169.png` | 819982 | 169 / 17.467000 | 원해상도 녹화 장면 PNG |
| `en/frames/000170.png` | 819945 | 170 / 17.505000 | 원해상도 녹화 장면 PNG |
| `en/frames/000171.png` | 819632 | 171 / 17.536000 | 원해상도 녹화 장면 PNG |
| `en/frames/000172.png` | 820758 | 172 / 17.567000 | 원해상도 녹화 장면 PNG |
| `en/frames/000173.png` | 822076 | 173 / 17.607000 | 원해상도 녹화 장면 PNG |
| `en/frames/000174.png` | 821591 | 174 / 17.637000 | 원해상도 녹화 장면 PNG |
| `en/frames/000175.png` | 821695 | 175 / 17.668000 | 원해상도 녹화 장면 PNG |
| `en/frames/000176.png` | 821521 | 176 / 17.706000 | 원해상도 녹화 장면 PNG |
| `en/frames/000177.png` | 821599 | 177 / 17.737000 | 원해상도 녹화 장면 PNG |
| `en/frames/000178.png` | 821515 | 178 / 17.770000 | 원해상도 녹화 장면 PNG |
| `en/frames/000179.png` | 821959 | 179 / 17.801000 | 원해상도 녹화 장면 PNG |
| `en/frames/000180.png` | 821699 | 180 / 17.840000 | 원해상도 녹화 장면 PNG |
| `en/frames/000181.png` | 821507 | 181 / 17.871000 | 원해상도 녹화 장면 PNG |
| `en/frames/000182.png` | 822011 | 182 / 17.902000 | 원해상도 녹화 장면 PNG |
| `en/frames/000183.png` | 822811 | 183 / 17.940000 | 원해상도 녹화 장면 PNG |
| `en/frames/000184.png` | 822897 | 184 / 17.972000 | 원해상도 녹화 장면 PNG |
| `en/frames/000185.png` | 822603 | 185 / 18.003000 | 원해상도 녹화 장면 PNG |
| `en/frames/000186.png` | 822164 | 186 / 18.034000 | 원해상도 녹화 장면 PNG |
| `en/frames/000187.png` | 822944 | 187 / 18.074000 | 원해상도 녹화 장면 PNG |
| `en/frames/000188.png` | 822385 | 188 / 18.104000 | 원해상도 녹화 장면 PNG |
| `en/frames/000189.png` | 822584 | 189 / 18.136000 | 원해상도 녹화 장면 PNG |
| `en/frames/000190.png` | 822764 | 190 / 18.167000 | 원해상도 녹화 장면 PNG |
| `en/frames/000191.png` | 822378 | 191 / 18.206000 | 원해상도 녹화 장면 PNG |
| `en/frames/000192.png` | 822226 | 192 / 18.237000 | 원해상도 녹화 장면 PNG |
| `en/frames/000193.png` | 824031 | 193 / 18.268000 | 원해상도 녹화 장면 PNG |
| `en/frames/000194.png` | 823720 | 194 / 18.308000 | 원해상도 녹화 장면 PNG |
| `en/frames/000195.png` | 823840 | 195 / 18.339000 | 원해상도 녹화 장면 PNG |
| `en/frames/000196.png` | 884333 | 196 / 18.370000 | 원해상도 녹화 장면 PNG |
| `en/frames/000197.png` | 872169 | 197 / 18.401000 | 원해상도 녹화 장면 PNG |
| `en/frames/000198.png` | 869932 | 198 / 18.439000 | 원해상도 녹화 장면 PNG |
| `en/frames/000199.png` | 861415 | 199 / 18.470000 | 원해상도 녹화 장면 PNG |
| `en/frames/000200.png` | 862310 | 200 / 18.502000 | 원해상도 녹화 장면 PNG |
| `en/frames/000201.png` | 860316 | 201 / 18.540000 | 원해상도 녹화 장면 PNG |
| `en/frames/000202.png` | 856973 | 202 / 18.571000 | 원해상도 녹화 장면 PNG |
| `en/frames/000203.png` | 883054 | 203 / 18.602000 | 원해상도 녹화 장면 PNG |
| `en/frames/000204.png` | 1012737 | 204 / 18.642000 | 원해상도 녹화 장면 PNG |
| `en/frames/000205.png` | 990587 | 205 / 18.674000 | 원해상도 녹화 장면 PNG |
| `en/frames/000206.png` | 994933 | 206 / 18.704000 | 원해상도 녹화 장면 PNG |
| `en/frames/000207.png` | 965325 | 207 / 18.735000 | 원해상도 녹화 장면 PNG |
| `en/frames/000208.png` | 969374 | 208 / 18.773000 | 원해상도 녹화 장면 PNG |
| `en/frames/000209.png` | 969189 | 209 / 18.804000 | 원해상도 녹화 장면 PNG |
| `en/frames/000210.png` | 969558 | 210 / 18.837000 | 원해상도 녹화 장면 PNG |
| `en/frames/000211.png` | 968706 | 211 / 18.868000 | 원해상도 녹화 장면 PNG |
| `en/frames/000212.png` | 968753 | 212 / 18.908000 | 원해상도 녹화 장면 PNG |
| `en/frames/000213.png` | 1102040 | 213 / 18.938000 | 원해상도 녹화 장면 PNG |
| `en/frames/000214.png` | 1066563 | 214 / 18.969000 | 원해상도 녹화 장면 PNG |
| `en/frames/000215.png` | 1072013 | 215 / 19.000000 | 원해상도 녹화 장면 PNG |
| `en/frames/000216.png` | 1067211 | 216 / 19.039000 | 원해상도 녹화 장면 PNG |
| `en/frames/000217.png` | 1063677 | 217 / 19.070000 | 원해상도 녹화 장면 PNG |
| `en/frames/000218.png` | 1063809 | 218 / 19.101000 | 원해상도 녹화 장면 PNG |
| `en/frames/000219.png` | 1063511 | 219 / 19.140000 | 원해상도 녹화 장면 PNG |
| `en/frames/000220.png` | 1063099 | 220 / 19.172000 | 원해상도 녹화 장면 PNG |
| `en/frames/000221.png` | 1062909 | 221 / 19.203000 | 원해상도 녹화 장면 PNG |
| `en/frames/000222.png` | 1071062 | 222 / 19.236000 | 원해상도 녹화 장면 PNG |
| `en/frames/000223.png` | 1069592 | 223 / 19.272000 | 원해상도 녹화 장면 PNG |
| `en/frames/000224.png` | 1064591 | 224 / 19.305000 | 원해상도 녹화 장면 PNG |
| `en/frames/000225.png` | 1067177 | 225 / 19.336000 | 원해상도 녹화 장면 PNG |
| `en/frames/000226.png` | 1065211 | 226 / 19.367000 | 원해상도 녹화 장면 PNG |
| `en/frames/000227.png` | 1064836 | 227 / 19.406000 | 원해상도 녹화 장면 PNG |
| `en/frames/000228.png` | 1064942 | 228 / 19.438000 | 원해상도 녹화 장면 PNG |
| `en/frames/000229.png` | 1065420 | 229 / 19.469000 | 원해상도 녹화 장면 PNG |
| `en/frames/000230.png` | 1064255 | 230 / 19.506000 | 원해상도 녹화 장면 PNG |
| `en/frames/000231.png` | 1065052 | 231 / 19.537000 | 원해상도 녹화 장면 PNG |
| `en/frames/000232.png` | 1065300 | 232 / 19.570000 | 원해상도 녹화 장면 PNG |
| `en/frames/000233.png` | 1065335 | 233 / 19.608000 | 원해상도 녹화 장면 PNG |
| `en/frames/000234.png` | 1067504 | 234 / 19.639000 | 원해상도 녹화 장면 PNG |
| `en/frames/000235.png` | 1067448 | 235 / 19.669000 | 원해상도 녹화 장면 PNG |
| `en/frames/000236.png` | 1066888 | 236 / 19.707000 | 원해상도 녹화 장면 PNG |
| `en/frames/000237.png` | 1067343 | 237 / 19.739000 | 원해상도 녹화 장면 PNG |
| `en/frames/000238.png` | 1067373 | 238 / 19.771000 | 원해상도 녹화 장면 PNG |
| `en/frames/000239.png` | 1067071 | 239 / 19.803000 | 원해상도 녹화 장면 PNG |
| `en/frames/000240.png` | 1067436 | 240 / 19.834000 | 원해상도 녹화 장면 PNG |
| `en/frames/000241.png` | 1066904 | 241 / 19.873000 | 원해상도 녹화 장면 PNG |
| `en/frames/000242.png` | 1066498 | 242 / 19.904000 | 원해상도 녹화 장면 PNG |
| `en/frames/000243.png` | 1066988 | 243 / 19.935000 | 원해상도 녹화 장면 PNG |
| `en/frames/000244.png` | 1068605 | 244 / 19.974000 | 원해상도 녹화 장면 PNG |
| `en/frames/000245.png` | 1067011 | 245 / 20.006000 | 원해상도 녹화 장면 PNG |
| `en/frames/000246.png` | 1067075 | 246 / 20.036000 | 원해상도 녹화 장면 PNG |
| `en/frames/000247.png` | 1067484 | 247 / 20.075000 | 원해상도 녹화 장면 PNG |
| `en/frames/000248.png` | 1067449 | 248 / 20.106000 | 원해상도 녹화 장면 PNG |
| `en/frames/000249.png` | 1066388 | 249 / 20.137000 | 원해상도 녹화 장면 PNG |
| `en/frames/000250.png` | 1067374 | 250 / 20.168000 | 원해상도 녹화 장면 PNG |
| `en/frames/000251.png` | 1067012 | 251 / 20.208000 | 원해상도 녹화 장면 PNG |
| `en/frames/000252.png` | 1066778 | 252 / 20.239000 | 원해상도 녹화 장면 PNG |
| `en/frames/000253.png` | 1067129 | 253 / 20.270000 | 원해상도 녹화 장면 PNG |
| `en/frames/000254.png` | 1067977 | 254 / 20.301000 | 원해상도 녹화 장면 PNG |
| `en/frames/000255.png` | 1067642 | 255 / 20.340000 | 원해상도 녹화 장면 PNG |
| `en/frames/000256.png` | 1068264 | 256 / 20.372000 | 원해상도 녹화 장면 PNG |
| `en/frames/000257.png` | 1067343 | 257 / 20.403000 | 원해상도 녹화 장면 PNG |
| `en/frames/000258.png` | 1067605 | 258 / 20.434000 | 원해상도 녹화 장면 PNG |
| `en/frames/000259.png` | 1067367 | 259 / 20.473000 | 원해상도 녹화 장면 PNG |
| `en/frames/000260.png` | 1063548 | 260 / 20.504000 | 원해상도 녹화 장면 PNG |
| `en/frames/000261.png` | 1061051 | 261 / 20.535000 | 원해상도 녹화 장면 PNG |
| `en/frames/000262.png` | 1063606 | 262 / 20.574000 | 원해상도 녹화 장면 PNG |
| `en/frames/000263.png` | 1063312 | 263 / 20.605000 | 원해상도 녹화 장면 PNG |
| `en/frames/000264.png` | 1063561 | 264 / 20.636000 | 원해상도 녹화 장면 PNG |
| `en/frames/000265.png` | 1063389 | 265 / 20.712000 | 원해상도 녹화 장면 PNG |
| `en/frames/000266.png` | 1052191 | 266 / 21.725000 | 원해상도 녹화 장면 PNG |
| `en/frames/000267.png` | 1050502 | 267 / 22.732000 | 원해상도 녹화 장면 PNG |
| `en/frames/000268.png` | 1049449 | 268 / 23.735000 | 원해상도 녹화 장면 PNG |
| `en/frames/000269.png` | 1049156 | 269 / 24.739000 | 원해상도 녹화 장면 PNG |
| `en/frames/000270.png` | 1049249 | 270 / 25.743000 | 원해상도 녹화 장면 PNG |
| `en/frames/000271.png` | 1048994 | 271 / 26.758000 | 원해상도 녹화 장면 PNG |
| `en/frames/000272.png` | 1048830 | 272 / 27.761000 | 원해상도 녹화 장면 PNG |
| `en/frames/000273.png` | 1049035 | 273 / 28.767000 | 원해상도 녹화 장면 PNG |
| `en/frames/000274.png` | 382428 | 274 / 29.082000 | 원해상도 녹화 장면 PNG |
| `en/frames/000275.png` | 377631 | 275 / 29.102000 | 원해상도 녹화 장면 PNG |
| `en/frames/000276.png` | 376539 | 276 / 29.134000 | 원해상도 녹화 장면 PNG |
| `en/frames/000277.png` | 375938 | 277 / 29.164000 | 원해상도 녹화 장면 PNG |
| `en/frames/000278.png` | 375783 | 278 / 29.195000 | 원해상도 녹화 장면 PNG |
| `en/frames/000279.png` | 375486 | 279 / 29.235000 | 원해상도 녹화 장면 PNG |
| `en/frames/000280.png` | 375626 | 280 / 29.266000 | 원해상도 녹화 장면 PNG |
| `en/frames/000281.png` | 375769 | 281 / 29.297000 | 원해상도 녹화 장면 PNG |
| `en/frames/000282.png` | 375291 | 282 / 29.328000 | 원해상도 녹화 장면 PNG |
| `en/frames/000283.png` | 400897 | 283 / 29.367000 | 원해상도 녹화 장면 PNG |
| `en/frames/000284.png` | 389754 | 284 / 29.398000 | 원해상도 녹화 장면 PNG |
| `en/frames/000285.png` | 388405 | 285 / 29.429000 | 원해상도 녹화 장면 PNG |
| `en/frames/000286.png` | 382574 | 286 / 29.460000 | 원해상도 녹화 장면 PNG |
| `en/frames/000287.png` | 383670 | 287 / 29.500000 | 원해상도 녹화 장면 PNG |
| `en/frames/000288.png` | 383002 | 288 / 29.532000 | 원해상도 녹화 장면 PNG |
| `en/frames/000289.png` | 384169 | 289 / 29.562000 | 원해상도 녹화 장면 PNG |
| `en/frames/000290.png` | 384377 | 290 / 29.594000 | 원해상도 녹화 장면 PNG |
| `en/frames/000291.png` | 384402 | 291 / 29.633000 | 원해상도 녹화 장면 PNG |
| `en/frames/000292.png` | 384453 | 292 / 29.664000 | 원해상도 녹화 장면 PNG |
| `en/frames/000293.png` | 384456 | 293 / 29.695000 | 원해상도 녹화 장면 PNG |
| `en/frames/000294.png` | 383799 | 294 / 29.736000 | 원해상도 녹화 장면 PNG |
| `en/frames/000295.png` | 414558 | 295 / 29.766000 | 원해상도 녹화 장면 PNG |
| `en/frames/000296.png` | 530351 | 296 / 29.796000 | 원해상도 녹화 장면 PNG |
| `en/frames/000297.png` | 607864 | 297 / 29.836000 | 원해상도 녹화 장면 PNG |
| `en/frames/000298.png` | 656456 | 298 / 29.867000 | 원해상도 녹화 장면 PNG |
| `en/frames/000299.png` | 692944 | 299 / 29.898000 | 원해상도 녹화 장면 PNG |
| `en/frames/000300.png` | 717055 | 300 / 29.929000 | 원해상도 녹화 장면 PNG |
| `en/frames/000301.png` | 735845 | 301 / 29.967000 | 원해상도 녹화 장면 PNG |
| `en/frames/000302.png` | 757858 | 302 / 29.997000 | 원해상도 녹화 장면 PNG |
| `en/frames/000303.png` | 747671 | 303 / 30.029000 | 원해상도 녹화 장면 PNG |
| `en/frames/000304.png` | 744044 | 304 / 30.068000 | 원해상도 녹화 장면 PNG |
| `en/frames/000305.png` | 719217 | 305 / 30.099000 | 원해상도 녹화 장면 PNG |
| `en/frames/000306.png` | 716858 | 306 / 30.130000 | 원해상도 녹화 장면 PNG |
| `en/frames/000307.png` | 587395 | 307 / 30.160000 | 원해상도 녹화 장면 PNG |
| `en/frames/000308.png` | 577844 | 308 / 30.200000 | 원해상도 녹화 장면 PNG |
| `en/frames/000309.png` | 575839 | 309 / 30.231000 | 원해상도 녹화 장면 PNG |
| `en/frames/000310.png` | 575793 | 310 / 30.263000 | 원해상도 녹화 장면 PNG |
| `en/frames/000311.png` | 575534 | 311 / 30.300000 | 원해상도 녹화 장면 PNG |
| `en/frames/000312.png` | 575291 | 312 / 30.332000 | 원해상도 녹화 장면 PNG |
| `en/frames/000313.png` | 575782 | 313 / 30.363000 | 원해상도 녹화 장면 PNG |
| `en/frames/000314.png` | 575700 | 314 / 30.394000 | 원해상도 녹화 장면 PNG |
| `en/frames/000315.png` | 581873 | 315 / 30.434000 | 원해상도 녹화 장면 PNG |
| `en/frames/000316.png` | 586938 | 316 / 30.466000 | 원해상도 녹화 장면 PNG |
| `en/frames/000317.png` | 602739 | 317 / 30.510000 | 원해상도 녹화 장면 PNG |
| `en/frames/000318.png` | 596220 | 318 / 30.530000 | 원해상도 녹화 장면 PNG |
| `en/frames/000319.png` | 606515 | 319 / 30.570000 | 원해상도 녹화 장면 PNG |
| `en/frames/000320.png` | 605912 | 320 / 30.597000 | 원해상도 녹화 장면 PNG |
| `en/frames/000321.png` | 608725 | 321 / 30.629000 | 원해상도 녹화 장면 PNG |
| `en/frames/000322.png` | 608760 | 322 / 30.672000 | 원해상도 녹화 장면 PNG |
| `en/frames/000323.png` | 614053 | 323 / 30.703000 | 원해상도 녹화 장면 PNG |
| `en/frames/000324.png` | 613088 | 324 / 30.731000 | 원해상도 녹화 장면 PNG |
| `en/frames/000325.png` | 612661 | 325 / 30.761000 | 원해상도 녹화 장면 PNG |
| `en/frames/000326.png` | 614245 | 326 / 30.801000 | 원해상도 녹화 장면 PNG |
| `en/frames/000327.png` | 613672 | 327 / 30.832000 | 원해상도 녹화 장면 PNG |
| `en/frames/000328.png` | 616176 | 328 / 30.863000 | 원해상도 녹화 장면 PNG |
| `en/frames/000329.png` | 615393 | 329 / 30.894000 | 원해상도 녹화 장면 PNG |
| `en/frames/000330.png` | 615881 | 330 / 30.933000 | 원해상도 녹화 장면 PNG |
| `en/frames/000331.png` | 615941 | 331 / 30.964000 | 원해상도 녹화 장면 PNG |
| `en/frames/000332.png` | 615570 | 332 / 30.996000 | 원해상도 녹화 장면 PNG |
| `en/frames/000333.png` | 615470 | 333 / 31.034000 | 원해상도 녹화 장면 PNG |
| `en/frames/000334.png` | 615785 | 334 / 31.065000 | 원해상도 녹화 장면 PNG |
| `en/frames/000335.png` | 616211 | 335 / 31.096000 | 원해상도 녹화 장면 PNG |
| `en/frames/000336.png` | 615993 | 336 / 31.127000 | 원해상도 녹화 장면 PNG |
| `en/frames/000337.png` | 616189 | 337 / 31.167000 | 원해상도 녹화 장면 PNG |
| `en/frames/000338.png` | 616177 | 338 / 31.198000 | 원해상도 녹화 장면 PNG |
| `en/frames/000339.png` | 616031 | 339 / 31.229000 | 원해상도 녹화 장면 PNG |
| `en/frames/000340.png` | 616099 | 340 / 31.260000 | 원해상도 녹화 장면 PNG |
| `en/frames/000341.png` | 616375 | 341 / 31.300000 | 원해상도 녹화 장면 PNG |
| `en/frames/000342.png` | 616342 | 342 / 31.330000 | 원해상도 녹화 장면 PNG |
| `en/frames/000343.png` | 616600 | 343 / 31.360000 | 원해상도 녹화 장면 PNG |
| `en/frames/000344.png` | 616362 | 344 / 31.400000 | 원해상도 녹화 장면 PNG |
| `en/frames/000345.png` | 616168 | 345 / 31.431000 | 원해상도 녹화 장면 PNG |
| `en/frames/000346.png` | 616273 | 346 / 31.461000 | 원해상도 녹화 장면 PNG |
| `en/frames/000347.png` | 616456 | 347 / 31.499000 | 원해상도 녹화 장면 PNG |
| `en/frames/000348.png` | 616826 | 348 / 31.531000 | 원해상도 녹화 장면 PNG |
| `en/frames/000349.png` | 616672 | 349 / 31.561000 | 원해상도 녹화 장면 PNG |
| `en/frames/000350.png` | 616779 | 350 / 31.593000 | 원해상도 녹화 장면 PNG |
| `en/frames/000351.png` | 616559 | 351 / 31.632000 | 원해상도 녹화 장면 PNG |
| `en/frames/000352.png` | 616535 | 352 / 31.663000 | 원해상도 녹화 장면 PNG |
| `en/frames/000353.png` | 616366 | 353 / 31.695000 | 원해상도 녹화 장면 PNG |
| `en/frames/000354.png` | 616519 | 354 / 31.734000 | 원해상도 녹화 장면 PNG |
| `en/frames/000355.png` | 616260 | 355 / 31.764000 | 원해상도 녹화 장면 PNG |
| `en/frames/000356.png` | 616443 | 356 / 31.795000 | 원해상도 녹화 장면 PNG |
| `en/frames/000357.png` | 616604 | 357 / 31.833000 | 원해상도 녹화 장면 PNG |
| `en/frames/000358.png` | 616741 | 358 / 31.864000 | 원해상도 녹화 장면 PNG |
| `en/frames/000359.png` | 616873 | 359 / 31.939000 | 원해상도 녹화 장면 PNG |
| `en/frames/000360.png` | 616756 | 360 / 32.961000 | 원해상도 녹화 장면 PNG |
| `en/frames/000361.png` | 616781 | 361 / 33.964000 | 원해상도 녹화 장면 PNG |
| `en/frames/000362.png` | 616809 | 362 / 34.977000 | 원해상도 녹화 장면 PNG |
| `en/frames/000363.png` | 616805 | 363 / 35.993000 | 원해상도 녹화 장면 PNG |
| `en/frames/000364.png` | 616871 | 364 / 36.996000 | 원해상도 녹화 장면 PNG |
| `en/frames/000365.png` | 616910 | 365 / 38.010000 | 원해상도 녹화 장면 PNG |
| `en/frames/000366.png` | 616845 | 366 / 38.911000 | 원해상도 녹화 장면 PNG |
| `en/frames/000367.png` | 616534 | 367 / 38.934000 | 원해상도 녹화 장면 PNG |
| `en/frames/000368.png` | 617328 | 368 / 38.965000 | 원해상도 녹화 장면 PNG |
| `en/frames/000369.png` | 617205 | 369 / 38.995000 | 원해상도 녹화 장면 PNG |
| `en/frames/000370.png` | 617597 | 370 / 39.033000 | 원해상도 녹화 장면 PNG |
| `en/frames/000371.png` | 617687 | 371 / 39.084000 | 원해상도 녹화 장면 PNG |
| `en/frames/000372.png` | 614271 | 372 / 39.107000 | 원해상도 녹화 장면 PNG |
| `en/frames/000373.png` | 100381 | 373 / 39.136000 | 원해상도 녹화 장면 PNG |
| `en/frames/000374.png` | 105429 | 374 / 39.172000 | 원해상도 녹화 장면 PNG |
| `en/frames/000375.png` | 128483 | 375 / 39.203000 | 원해상도 녹화 장면 PNG |
| `en/frames/000376.png` | 128054 | 376 / 39.240000 | 원해상도 녹화 장면 PNG |
| `en/frames/000377.png` | 134437 | 377 / 39.269000 | 원해상도 녹화 장면 PNG |
| `en/frames/000378.png` | 498224 | 378 / 39.299000 | 원해상도 녹화 장면 PNG |
| `en/frames/000379.png` | 489675 | 379 / 39.336000 | 원해상도 녹화 장면 PNG |
| `en/MNC-demo-R1-en.pdf` | 369272 | — | 해당 언어 저장 R1 시연 보고서, 2페이지 |
| `README.ko.md` | 2155 | — | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |
| `README.vi.md` | 2479 | — | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |
| `README.en.md` | 1991 | — | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |
| `MEDIA-DETAILS.md` | 3917 | — | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |
| `public-sample/SOURCE.md` | 1375 | — | 파일명에 해당하는 동결 준비시점 안내·출처·범위 기록 |
| `public-sample/LICENSE-CC-BY-SA-4.0.txt` | 20564 | — | 공개 샘플 CC BY-SA 4.0 이용조건 원문 |

## 저장소 미리보기와 출처 원장

`media/{ko,vi,en}/demo.mp4`는 각 언어 원 시간 MP4, `report-R1.pdf`는 저장 R1 PDF, `preview.png`는 해당 녹화 `frames/000001.png`의 바이트 동일 복사본입니다(총 9파일). `FILE-MANIFEST.json`은 이 9파일과 `submission/`의 299파일, 총 308파일의 원 출처·SHA를 연결합니다. 대표 `media/overview.gif`는 영어 전체 녹화의 저해상도 5fps 파생으로 전체 시간을 보존합니다. 전체 GIF와 모든 PNG는 발표 release ZIP을 사용하세요.

### 저장소 미리보기 10파일(원복사9 + 대표GIF1)

| Path | Source / 역할 / Vai trò |
|---|---|
| `media/ko/demo.mp4` | 발표 ZIP `ko/ko-original-timeline.mp4`의 바이트 동일 복사 |
| `media/ko/report-R1.pdf` | 발표 ZIP `ko/MNC-demo-R1-ko.pdf`의 바이트 동일 복사 |
| `media/ko/preview.png` | 발표 ZIP `ko/frames/000001.png`의 바이트 동일 복사 |
| `media/vi/demo.mp4` | 발표 ZIP `vi/vi-original-timeline.mp4`의 바이트 동일 복사 |
| `media/vi/report-R1.pdf` | 발표 ZIP `vi/MNC-demo-R1-vi.pdf`의 바이트 동일 복사 |
| `media/vi/preview.png` | 발표 ZIP `vi/frames/000001.png`의 바이트 동일 복사 |
| `media/en/demo.mp4` | 발표 ZIP `en/en-original-timeline.mp4`의 바이트 동일 복사 |
| `media/en/report-R1.pdf` | 발표 ZIP `en/MNC-demo-R1-en.pdf`의 바이트 동일 복사 |
| `media/en/preview.png` | 발표 ZIP `en/frames/000001.png`의 바이트 동일 복사 |
| `media/overview.gif` | 영어 MP4 전체시간의 960×600·5fps·197프레임·39.4s 미리보기, 23,205,681B; 원장면 절단/가속/오버레이 없음. SHA256 `13f0626353adf629063a8897ac295c40b017b5c412b1afb496c4d7cc4e5aee0c`. GIF의 시간 양자화로 원39.369s 대비 +0.031s. |

## 추가 저장소 문서·차트·정적 도구

| File | Role |
|---|---|
| `.gitattributes` | 원 패키지 바이트 보존을 위한 줄바꿈 자동변환 비활성화 |
| `.gitignore` | 환경·인증·런타임·QA 산출물의 실수 커밋 방지 |
| `CHARTS.md` | 3언어 차트 읽기·데이터·선택적 재생성 안내 |
| `FILE-MANIFEST.json` | 제출299·원복사미디어9·파생GIF의 출처와 SHA |
| `FILES.en.md` | 해당 언어의 ZIP 전수 파일·프레임 원시간·저장소 보조파일 설명 |
| `FILES.ko.md` | 해당 언어의 ZIP 전수 파일·프레임 원시간·저장소 보조파일 설명 |
| `FILES.vi.md` | 해당 언어의 ZIP 전수 파일·프레임 원시간·저장소 보조파일 설명 |
| `README.en.md` | 영어 실행·구성·검증·성능 안내 |
| `README.ko.md` | 한국어 실행·구성·검증·성능 안내 |
| `README.md` | 3언어 진입·대표 GIF·그래프·다운로드 안내 |
| `README.vi.md` | 베트남어 실행·구성·검증·성능 안내 |
| `REPOSITORY-FILES.json` | 자기 자신을 제외한 저장소 파일별 크기·SHA 목록 |
| `SHA256SUMS.txt` | 고정 원본 ZIP 두 개의 SHA-256; 영어 자산명 대응 |
| `docs/METRICS.en.md` | 해당 언어의 실측 범위·조건부/종단·원판정/반올림·학습 노출 설명 |
| `docs/METRICS.ko.md` | 해당 언어의 실측 범위·조건부/종단·원판정/반올림·학습 노출 설명 |
| `docs/METRICS.vi.md` | 해당 언어의 실측 범위·조건부/종단·원판정/반올림·학습 노출 설명 |
| `docs/charts/performance.png` | 분모·평가 범위·목표선을 구분한 실측 성능 래스터 차트 |
| `docs/charts/performance.svg` | 동일 성능 차트의 확대 가능한 벡터 원본 |
| `docs/charts/training-progress.png` | 실제200단계 TRAIN 손실 2패널; 검증 성능곡선 아님 |
| `docs/charts/training-progress.svg` | 동일 학습 손실 차트의 벡터 원본 |
| `docs/data/actual-metrics.json` | 원 실측·분모·목표·미측정·출처 ID/SHA; 원시 사진별 예측 없음 |
| `docs/data/series.json` | 독립 TRAIN 두 실행의 각200단계 손실·노출·원장/체크포인트 SHA; 개인정보 없음 |
| `requirements-charts.txt` | 선택적 정적 차트 재생성의 도구 버전; 모델 실행환경 아님 |
| `tools/render_charts.py` | 보존 집계 JSON만 읽어 성능·TRAIN 손실 PNG/SVG 생성; 모델 호출 없음 |

[REPORTS.md](REPORTS.md) — 최종 시연 R1 원본 PDF 3언어의 직접 다운로드·차수·페이지·출처·무결성 안내
