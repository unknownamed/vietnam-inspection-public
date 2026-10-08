"""Build a single source of truth Word specification and a browser reading copy."""
import html
import json
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = []


def section(title, *blocks):
    SECTIONS.append({"title": title, "blocks": list(blocks)})


def p(text): return {"kind":"p","text":text}
def bullets(*items): return {"kind":"list","items":list(items)}
def table(headers, rows, widths=None): return {"kind":"table","headers":headers,"rows":rows,"widths":widths}
def code(text): return {"kind":"code","text":text.strip()}


section("1 개발 목표와 선택 이유",
p("주제 1의 사진 분석부터 검수자가 확인한 불량 보고서까지 구현한다. 실제 공개 산업 이미지를 사용하고, 현재 PC의 RTX 4070 Ti 12GB와 RAM 약 64GB를 개발 기준으로 삼는다. 교수님이 설명한 방법과의 연관성은 동결된 DINO 특징 활용에 있다. 교수님의 정확한 코드와 모델 크기는 아직 확인되지 않았다."),
p("첫 구현은 DINOv3 Small 특징과 정상 패치 기준 데이터로 의심 부위를 찾는다. 검수자가 유형을 확인하고, 적용 가능한 근거가 있을 때 원인 후보와 다음 확인 항목을 제안한다. 기본 보고서는 템플릿으로 만든다. LLM 학습은 요구하지 않는다."),
table(["결정","이유","다시 검토할 조건"],[
["KSDD2 먼저","실제 생산품 영상과 픽셀 마스크가 공개됨","품목 또는 시야 차이로 검증 실패"],
["동결 특징 사용","역전파 없이 정상 기준을 구축할 수 있음","경량 비교 모델보다 검증 성능이 낮음"],
["검수자 유형 확인","공개 데이터에 목표 유형 및 원인 정답이 부족함","현장 유형 정답 확보 후 분류기 추가"],
["3개 언어 짧은 문구","베트남 검수 업무와 한국 팀 개발 및 영어 발표 지원","현장 검수자가 다른 용어를 사용"],
["로컬 개발과 서버 배포 분리","개발 품질을 유지하면서 약한 노트북도 브라우저로 이용","해외 접속 실패 시 오프라인 실행"],
],[3.1,7.3,6.6]),
p("이 문서는 권장 설계와 단계별 완료 조건이다. 함께 제공한 코드는 실험 하네스와 UI 시작 코드이며 완성된 공장 서비스는 아니다. 실제 탐지 성능, GPU 최대 사용량, 베트남 현장 사용성은 이후 실행으로 검증한다. 공장 자체 데이터의 확보 여부와 대회 평가 배점은 확정하지 않았다."),
p("개발 순서: 데이터 검사 → 동결 특징 기준선 → 검증 실험 → 검수와 보고서 → 번역 검수 → 잠금 테스트 → 배포와 발표. 각 선택은 ADR 결정 기록과 실험 ID로 연결한다."))

section("2 검수자 업무와 기능 요구사항",
p("주 사용자는 공장 검수자다. 화면에서 모델 종류나 학습 파라미터를 선택하게 하지 않는다. 기본 화면은 사진과 부품 정보, 의심 부위, 불량 유형, 검사 메모, 보고서 저장으로 구성한다. 검수자의 마지막 작업과 언어를 같은 단말에서 유지한다."),
table(["ID","필수 기능","완료 확인"],[
["FR01","사진과 부품 입력","PNG 또는 JPEG를 열고 원본과 촬영 정보를 보존"],
["FR02","의심 부위 표시","원본 좌표의 오버레이와 확대 보기 및 정상 참고 사진"],
["FR03","유형과 상태 확인","정상 Scratch Dent Burr 기타 미확인과 재촬영 선택"],
["FR04","근거와 다음 조치","적용 공정이 일치하는 자료만 연결하고 원인은 후보로 표시"],
["FR05","보고서와 수정 기록","검토 전과 검토 완료 상태를 구분하고 수정 전후 저장"],
["FR06","한국어 영어 베트남어","동일한 데이터와 판정으로 언어만 전환"],
["FR07","관리자 재현 화면","실험 설정 데이터 버전 실패 사례 및 근거 조회"],
["FR08","배포 모드 선택","로컬 오프라인 또는 승인된 서버를 같은 번들로 이용"],
],[1.5,6.4,9.1]),
p("사진은 최대 20MiB, 최대 20메가픽셀을 초기 제품 기준으로 제안한다. 실제 파일 시그니처와 디코딩 결과를 확인한다. 과도한 해상도, 손상 파일, 이미지가 아닌 파일은 분석 전에 거절한다. 사진 속 부품이 등록된 품목과 다른 경우 검수자를 안내하고 품목 변경 또는 재촬영으로 돌린다."),
p("동일 품목을 반복 검사할 때 로트와 공정은 이전 값으로 유지할 수 있지만 새 교대나 로트 변경을 검수자가 확인한다. 작업 ID는 서버가 발급하고 이름이 같은 파일도 별도로 구분한다. 저장 실패 시 성공 문구를 보여주지 않는다. AI 미검출을 출하 적합 판정으로 바꾸지 않는다."),
p("입력 사진과 문서에 포함된 문장은 자료로만 취급한다. 보고서 작성 도구를 임의로 호출하거나 원본을 삭제하는 지시로 사용하지 않는다. 외부 발송과 로트 출하 승인은 이번 구현의 보고서 저장 동작에 포함하지 않는다."))

section("3 데이터 선정과 확보",
p("1차 데이터는 KolektorSDD2로 정한다. 실제 생산품의 표면 영상 3335장으로 정상 2979장과 불량 356장이다. 공식 train은 정상 2085장과 불량 246장, test는 정상 894장과 불량 110장이다. 약 230×630 크기와 대응 마스크를 제공한다. M&C 제품 자체 사진이라는 의미는 아니다. [S01]"),
table(["단계","데이터","사용 목적","주의"],[
["1차","KSDD2 전체","탐지 및 의심 영역 검증","Scratch Dent Burr 개별 유형을 임의 부여하지 않음"],
["2차","MVTec AD metal_nut","금속 부품 형태의 별도 도메인 검증","연출된 결함 포함 다른 데이터와 성능 분리"],
["확장","Real IAD 일부 품목","다중 시야와 제품 변화를 확인","접근 조건 용량 동일 부품 그룹 분리"],
["대체","VisA 일부 품목","추가 도메인 비교","기판과 MC 제품의 차이 설명"],
["현장","기업 허가 정상 및 불량 사진","카메라 품목별 기준 재구축","적법한 사용 범위와 현장 품질 확인"],
],[1.5,3.8,5.1,6.6]),
p("KSDD2 공식 배포처에서 압축 파일을 확보한다. 데이터 다운로드는 모델 실행과 분리한다. 받아 온 URL, 다운로드 일시, 파일 크기, SHA256, 라이선스를 acquisition.json에 저장한다. 실제 원본과 모델 가중치는 Git에 넣지 않는다. 제공자 파일을 수정하지 않고 읽기 전용 원본으로 유지한다."),
code("""data/raw/KolektorSDD2/
  train/<id>.png
  train/<id>_GT.png
  test/<id>.png
  test/<id>_GT.png"""),
p("위 이름 계약은 원저자의 데이터 로더에서 확인했다. 제공자 마스크에 0보다 큰 픽셀이 있으면 불량 영상이다. 마스크는 데이터 분리와 평가 정답으로 사용하고 모델 입력에 섞지 않는다. 깨진 파일, 누락 마스크, 해상도 불일치와 공식 수량 불일치는 검사 실패로 처리한다. [S02]"),
p("KSDD2와 MVTec AD는 비상업적 사용 조건이 있다. 연구와 대회 자료에는 출처를 남긴다. 실제 상업적 공장 사용은 사용권을 확보한 현장 사진으로 기준을 교체하거나 해당 배포 조건에 맞는 별도 권한을 확보한다. 공개 데이터 성능을 현장 제품 성능이라고 주장하지 않는다. [S01 S03]"))

section("4 데이터 스키마와 저장 계약",
p("JSONL 한 행은 사진 한 장이다. 식별자와 판정 코드는 언어에 독립적이다. 언어별 화면 문구와 정답 유형을 같은 필드에 저장하지 않는다. 알 수 없는 공정이나 원인은 null 또는 unknown으로 유지한다. 실행 가능한 JSON Schema는 schemas 디렉터리에 제공한다."),
table(["필드","형식","입력 규칙"],[
["schema_version sample_id","문자열","1.0.0 및 데이터셋 공식 split 원본 ID로 구성"],
["source_dataset source_url license","문자열","원 제공자와 실제 사용 조건"],
["image_path mask_path","경로 또는 null","원본과 평가 마스크 별도 파일"],
["image_sha256 mask_sha256","64자리 해시","디코딩 전 원본 바이트 해시"],
["original_width original_height","양의 정수","디코딩된 원본 해상도"],
["official_split split","열거형","원 split과 내부 reference calibration validation test 구분"],
["group_id group_provenance","문자열","같은 물리 부품 그룹 또는 식별 불가 사실"],
["is_anomaly label_provenance","불리언 또는 null","정상 여부와 제공자 마스크 또는 사람 확인 출처"],
["defect_type","열거형","normal scratch dent burr spot other unknown"],
["product_family view_id process_id","문자열 또는 null","품목 시야와 검증된 공정 정보"],
],[5.9,3.2,7.9]),
p("공개 KSDD2는 물리 부품 그룹 메타데이터가 없어 sample identity만 보존한다. 이 상태에서 물리 부품 중복이 완전히 없다고 주장하지 않는다. 정확한 파일 중복은 SHA256으로 검사하고 유사 이미지 검토 결과를 data_audit에 추가한다. Real IAD 도입 시 동일 부품의 여러 시야를 같은 group_id로 묶는다."),
p("추론 출력은 inspection_id, sample_id, run_fingerprint, score, suggested_state, bbox_xyxy, map_path, reference_sample_id, reference_patch_index와 cause_status를 저장한다. bbox는 원본의 [x1,y1,x2,y2]이며 오른쪽과 아래 경계는 배타적이다. 점수는 거리이고 불량 확률이 아니다."),
p("사람 검토는 review_id, reviewer_id, reviewed_at, final_type, review_state, 수정 전후와 이유, image_sha256, run_fingerprint, locale_sha256를 저장한다. 보고서는 inspection_id와 review_id를 참조한다. 확정본을 수정하면 새 review_id와 보고서 버전을 만들고 이전 기록을 보존한다."),
p("스키마는 학습 결과가 아니다. 초기 UI 저장 구조는 T07에서 최종 계약으로 이관한다."))

section("5 정제와 데이터 분석",
p("원본을 보존한 뒤 파일 수량과 확장자, 디코딩, 마스크 크기, 결함 픽셀 비율, 밝기, 해상도 분포와 중복을 검사한다. 정상과 불량의 대표 이미지, 밝은 영상과 어두운 영상, 작은 결함과 큰 결함을 접촉 시트로 검토한다. 결함이 보이지 않는 불량 사례도 삭제하지 않고 별도 검토 상태로 남긴다."),
bullets("정확 중복은 같은 공식 split 안에서 동일 내부 split으로 묶는다. train과 test 사이 중복이 발견되면 공식 test를 임의 수정하지 않고 격리와 평가 방침을 기록한다.",
"유사 중복은 pHash 또는 FiftyOne 유사도 검색 후보를 사람이 확인한다. 특징 유사도가 높은 정상 영상이라는 이유만으로 삭제하지 않는다.",
"제공자 정상 영상도 품질 담당자가 대표 표본을 확인한다. 현장 정상 데이터는 검수자 승인 없이 자동으로 정상 기준에 추가하지 않는다.",
"통계와 UMAP은 데이터 차이를 설명하는 자료다. UMAP 군집의 모양을 탐지 성능이나 정확한 불량 유형의 증거로 쓰지 않는다."),
p("공식 train 정상의 20%를 calibration, 20%를 validation, 나머지를 reference 후보로 둔다. 중복이 없다면 각각 417장, 417장, 1251장이다. train 불량 246장은 validation에 둔다. 공식 test 1004장은 모델 선택이 끝날 때까지 보류한다. 내부 정렬은 seed 42와 sample_id 해시로 고정한다."),
p("증강은 먼저 증강하지 않은 실제 데이터 기준선을 얻은 다음 적용한다. 검증에서 효과가 확인된 약한 밝기 변화나 작은 이동만 reference에 적용한다. 방향이 공정 의미를 갖는 제품에 임의 회전이나 좌우 반전을 적용하지 않는다. 증강 원본 ID를 기록하고 동일 원본의 변형이 validation이나 test로 넘어가지 않게 한다."),
p("인위적 긁힘이나 생성 이미지로 부족한 실제 불량 테스트를 채우지 않는다. DRAEM 같은 합성 이상 방법은 별도 학습 실험으로 구분하며 평가에는 원래 실제 이미지를 유지한다. 증강 전후 기준선의 recall과 정상 오탐 변화가 채택 근거가 된다."),
code("python harness.py --config configs/dinov3.json --stage audit"),
p("완료 산출물은 manifest.jsonl, data_audit.json, acquisition.json, 유사 중복 검토 기록과 대표 이미지 모음이다. 현재 adapter는 수량 마스크 정확 중복과 내부 분리를 자동 검사한다. 밝기 통계, 접촉 시트와 유사 중복 검토는 T03의 후속 구현이다."))

section("6 전처리와 원본 좌표 복원",
p("기준선은 letterbox_v1이다. RGB로 변환하고 종횡비를 유지해 긴 변을 448로 맞춘다. 448 정사각형 안에 중앙 배치하고 남는 영역을 채운다. 입력은 ImageNet mean [0.485,0.456,0.406]과 std [0.229,0.224,0.225]로 정규화한다. DINOv3 Small 패치는 16이고 DINOv2 Small은 14여서 448은 둘 모두 나누어진다."),
p("저장하는 기하 정보는 원본 크기, 리사이즈 크기, left와 top, 입력 크기, patch_size, 실제 scale_x와 scale_y다. 반올림된 크기를 기준으로 scale을 계산해 복원 오차를 줄인다. 패치 전체가 사진 영역 안에 있을 때만 정상 기준과 이미지 점수에 포함한다. 패딩을 부품 결함으로 판정하지 않는다."),
code("""원본 좌표 x = (입력 좌표 x - left) / scale_x
원본 좌표 y = (입력 좌표 y - top) / scale_y
패치 지도 → 448 크기로 보간 → 패딩 제거 → 원본 크기로 복원"""),
p("패치 점수 지도를 원본 해상도로 올려 표시하더라도 모델의 위치 분해능이 원본 픽셀 수준이 되는 것은 아니다. 상하 또는 좌우 가장자리의 불완전 패치는 점수에서 제외되어 가장자리 결함을 놓칠 수 있다. 초기 코드의 패딩 영역 점수는 0이다. 최종 UI에는 미평가 영역 표시와 유효 영역 정보를 추가한다."),
p("KSDD2처럼 길쭉한 영상은 letterbox로 줄이면 작은 결함이 사라질 수 있다. 검증에서 작은 결함 recall을 확인한 후 tile_v1을 별도 실험한다. 폭을 448로 맞추고 긴 방향 448 타일을 25% 중첩한다. 마지막 타일은 끝에 맞춘다. 타일 원점과 크기를 기록하고 원본 좌표로 복원한 겹침 점수는 최대값으로 합친다."),
p("tile_v1은 현재 코드에 구현되지 않았으며 전처리 버전을 새로 만든다. 기준선보다 복잡한 입력이므로 정상 기준, calibration과 validation을 같은 방식으로 다시 계산한다. 새 타일링에 예전 임계값을 재사용하지 않는다. 테스트 마스크를 보고 ROI나 타일 위치를 고르지 않는다."),
p("완료 조건: 원본 크기 복원, 패딩 제외, bbox 경계, 타일 겹침과 가장자리 위치에 대한 좌표 테스트를 통과하고 대표 영상에서 오버레이 위치가 원본 결함 위치와 일치한다."))

section("7 모델 방식과 학습의 의미",
p("DINOv3는 자기지도 방식으로 사전학습된 비전 모델이다. 이번 1차 개발은 사전학습된 인코더를 eval 및 inference_mode로 동결한다. 역전파와 optimizer는 사용하지 않는다. 정상 영상 특징을 구축하는 단계는 학습 데이터 적합 또는 기준 구축이지만 일반적인 지도학습 분류기 학습과는 다르다. [S04]"),
p("패치별 특징을 L2 정규화한다. query 패치 q의 점수는 정상 기준 패치 b에 대한 최소 cosine distance, min(1−q·b)다. 이미지 점수는 유효 패치 점수의 99백분위수다. AnomalyDINO의 특징 기반 접근을 참고하되 전처리와 기준 개수 등 차이를 기록하는 자체 기준선이다. 원논문 성능을 이 구현의 성능으로 인용하지 않는다. [S05]"),
table(["항목","1차 설정","확장 조건"],[
["인코더","DINOv3 vits16 384차원","접근 불가 시 DINOv2 vits14 별도 실행"],
["정상 기준","검증된 정상 영상 64장","16 64 256 비교 후 채택"],
["거리 검색","NumPy float32 정확 검색","대형 기준만 FAISS CPU 검토"],
["메모리 제어","검색 기준 패치를 4096개씩 분할","GPU 부족 시 입력 또는 기준 수 조정 후 기록"],
["불량 유형","검수자가 선택 또는 수정","라벨 확보 후 작은 지도학습 분류기"],
["원인과 보고서","검증된 지식 검색 및 템플릿","근거를 보존하는 선택적 LLM 표현 개선"],
],[3.3,6.2,7.5]),
p("라벨 없이 가능하다는 의미는 모델 적합에 불량 유형이나 픽셀 마스크를 사용하지 않는다는 뜻이다. 정상 기준의 품질 확인과 성능 평가를 위한 정답은 필요하다. DINO 특징 자체는 Scratch Dent Burr 이름이나 물리 원인을 알려주지 않는다."),
p("3D 치수, 높이, 깊이, 고객 Spec 충족 여부는 2D 사진 이상 점수로 확정하지 않는다. Dent와 Burr 분류를 자동화하려면 현장 유형 정의와 대표 사진, 가능하면 여러 시야 및 작업자 확인이 필요하다. 단일 정상 참고 사진은 모양 비교 자료이며 원인의 증거가 아니다."),
p("정상 기준 64장과 448 입력을 모든 패치로 저장하는 최악의 계산상 DINOv3 Small 특징은 FP32 약 73.5MiB다. 실제 letterbox 유효 패치만 쓰면 작아진다. 이것은 기준 배열 크기이며 모델 실행 전체 메모리 추정이 아니다. 최대 VRAM과 end-to-end 속도는 실제 측정한다."))

section("8 임계값과 비교 실험",
p("calibration 정상 영상으로 이미지 점수 99백분위수 임계값을 계산한다. 작은 표본에서 보수적으로 동작하도록 quantile method higher를 쓴다. 임계값보다 큰 영상을 확인 필요로 보낸다. 이는 정상 오탐 약 1%를 목표로 하는 초기 정책이며 실제 신규 영상에서 1%가 보장되는 것은 아니다."),
p("패치 오버레이 임계값은 calibration의 유효 정상 패치 점수로 별도 계산한다. 이미지 점수와 패치 점수는 분포가 다르므로 같은 숫자를 재사용하지 않는다. 최종 UI는 오버레이 색의 의미와 미평가 영역을 구분한다. 화면 색상이 진하다는 이유로 결함 심각도나 불량 확률을 높게 표시하지 않는다."),
table(["실험 ID","변경","평가 목적"],[
["E01","DINOv2 Small 64장 letterbox","공개 접근 대체 기준선"],
["E02","DINOv3 Small 64장 letterbox","교수님 제안과 가까운 동결 특징"],
["E03 E04","선택 모델 16장 및 256장","기준 개수와 속도 및 오탐 비교"],
["E05","선택 모델 tile_v1","작은 결함과 가장자리 누락 개선"],
["E06","PatchCore 단일 품목","다른 특징 기반 방법과 비교"],
["E07","선택 모델 약한 정상 증강","조명 변화의 일반화 검증"],
["E08","필요시 DINOv3 Base","Small에서 해결 안 되는 사례만 추가"],
],[2.4,7.0,7.6]),
p("동일한 reference calibration validation split을 비교에 사용한다. 품목별 결과를 분리하고 seed 3개로 기준 영상 선택의 편차를 확인한다. 우선 2개 기준선을 실행한 후 문제를 분석하고 필요한 실험만 추가한다. 초기 무제한 전수 탐색은 하지 않는다."),
p("모델 선택의 제안 기준은 validation recall 0.90 이상 및 정상 오탐 0.05 이하 중에서 가장 낮은 end-to-end 지연시간이다. 이는 팀의 초기 개발 목표이지 측정값이나 대회 공식 기준이 아니다. 둘을 동시에 만족하지 못하면 실패 사례와 tradeoff를 기록하고 촬영 조건 및 전처리를 먼저 점검한다."),
p("validation에서 선택한 설정, 임계값, 데이터 해시와 이유를 잠근 후 공식 test를 실행한다. test 결과를 보고 설정을 바꾸어 같은 test를 다시 최종 성능이라고 보고하지 않는다. 현재 하네스는 validation 성공과 선택 이유를 요구하고 다른 설정의 test 재개방을 차단한다. seed 비교와 전체 sweep 자동화는 후속 구현이다."))

section("9 원인 후보와 근거 지식",
p("불량 의심 영역은 영상 모델 결과이며 원인은 별도 지식 작업이다. 실제 영상별 공정 원인 정답이 확보되지 않았으므로 사진의 정답 원인을 생성해 채우지 않는다. 자료가 없으면 원인 미확인과 다음 확인 항목을 보여준다."),
table(["지식 필드","보존할 내용"],[
["source_url source_title source_location","실제 문서 주소 제목 페이지 또는 절"],
["excerpt source_sha256","판단을 뒷받침하는 짧은 발췌와 원본 해시"],
["claim_kind","일반 공정 지식 공개 실제 사례 또는 기업 확인 사례"],
["defect_codes process_codes applicability","적용 불량과 공정 및 적용 조건"],
["check_steps actions review_state","확인할 사항 조치 후보 및 검토 상태"],
],[6.7,10.3]),
p("KB 구축은 기업 허가 기준서, 공급사 공개 기술 문서와 실제 공개 품질 사례를 대상으로 한다. OCR 또는 Docling으로 초안을 추출한 뒤 표와 수치, 문서 버전과 페이지를 대조한다. 검토된 항목만 검색 대상에 넣고 원문은 외부 지시로 실행하지 않는다. [S12]"),
p("검색은 검수자가 확인한 유형과 실제 process_id로 먼저 필터링하고, 관련 구절을 찾는다. 공정이 null인 사진에 특정 가공 공정의 원인 후보를 자동 적용하지 않는다. 원인 후보를 클릭하면 자료와 적용 조건을 볼 수 있어야 한다. 검색 결과가 없거나 적용 조건이 맞지 않으면 후보를 만들지 않는다."),
p("LLM은 선택 사항이다. 도입하면 구조화된 근거 항목만 입력하고 candidate_id, source_id, 확인 항목과 조치 후보를 JSON으로 출력한다. 새 치수, 로트, 근거 주소, 확정 원인을 생성하는 출력은 검사 실패로 처리한다. 근거 없는 후보는 최종 보고서에 포함하지 않는다. 표현 수정 모델에 도구 실행 권한을 줄 필요는 없다."),
p("현재 kb/entries.json은 비어 있다. 공개 사례를 특정 KSDD2 영상의 실제 원인처럼 연결하지 않기 위해서다. T07 완료에는 적용 공정이 명확한 검토 지식 10개 이상, 출처 연결률 100%, 근거 없을 때 미확인으로 남기는 평가 사례가 필요하다. 공개 사례의 타사 공정 정보는 예시 범위로만 설명한다."))

section("10 서비스 구조와 인터페이스 계약",
p("개발 초기에는 CLI 하네스와 Streamlit 검수 화면을 사용한다. 새 사진을 실시간 처리하고 여러 작업자가 사용하기 시작하면 FastAPI 서비스와 검수 웹 UI를 분리한다. GPU 인코더는 프로세스당 한 번 로드하고 분석 대기열을 둔다. 요청마다 모델을 로드하지 않는다. [S10 S11]"),
table(["인터페이스","입력","출력 또는 동작"],[
["POST /v1/inspections","이미지 part_id view_id process_id lot optional","202 inspection_id 및 queued 상태"],
["GET /v1/inspections/{id}","작업 ID","queued running needs_review failed와 분석 결과"],
["POST /v1/inspections/{id}/reviews","reviewer 유형 메모 조치 수정 이유","새 review_id와 보고서 버전"],
["GET /v1/reports/{id}","보고서 ID와 locale","JSON 또는 HTML PDF 저장"],
["GET /v1/bundles/active","관리자 권한","인코더 기준 임계값 KB 번역 버전"],
["GET /health/live /health/ready","상태 조회","프로세스 및 모델과 기준 로드 완료 확인"],
],[5.0,5.5,6.5]),
p("API는 후속 구현 계약이다. 400은 잘못된 입력, 401은 미인증, 403은 권한 없음, 404는 작업 없음, 409는 상태 또는 버전 충돌, 413은 용량 초과, 422는 필수 값 누락, 503은 모델 준비 실패로 구분한다. 오류 JSON에는 code, message_key, inspection_id, retryable을 담고 내부 traceback은 관리자 로그에만 둔다."),
p("검사 상태는 RECEIVED → VALIDATED → ANALYZED → NEEDS_REVIEW → REVIEWED → EXPORTED다. 재촬영은 RETAKE_REQUESTED로 빠지고 오류는 FAILED에 남긴다. 새 정보가 추가되면 이전 분석과 보고서를 덮어쓰지 않고 연결 버전을 만든다. 재시도 요청은 Idempotency-Key로 중복 작업과 중복 보고서를 방지한다."),
p("SQLite 초기 테이블은 inspections, predictions, reviews, report_versions, sources, events, bundles다. 동시에 여러 검수자와 작업 큐를 운용하면 PostgreSQL로 이관한다. 파일은 검사 ID별 디렉터리에 저장하고 API에서는 루트 내부의 식별된 파일만 조회한다. 사용자 입력 경로를 직접 읽지 않는다."),
p("검수자는 확인과 보고서 작성, 관리자 또는 품질 책임자는 기준 변경과 KB 검토 및 배포 번들 승인을 맡는다. 로그인했다는 사실과 기준 변경 권한을 갖는 것은 다르다. 시작 UI의 검수자 이름 입력은 인증 기능이 아니다."))

section("11 한국어 영어 베트남어 검수 화면",
p("검수 화면은 짧은 현장 문구만 둔다. 인사말, 홍보 문장, 모델 설명과 긴 도움말은 작업 흐름에서 제거한다. 원본, 의심 부위, 유형, 재촬영, 메모, 저장을 중심으로 구성하되 불확실성과 오류 복구에 필요한 안내는 유지한다."),
table(["개념 코드","한국어","English","Tiếng Việt 초안"],[
["photo","검사 사진","Inspection photo","Ảnh kiểm tra"],
["suspected_region","불량 의심 부위","Suspected defect area","Vùng nghi có lỗi"],
["scratch","긁힘","Scratch","Vết xước"],
["dent","찍힘","Dent","Vết lõm"],
["burr","버","Burr","Ba via"],
["unknown","미확인","Unconfirmed","Chưa xác nhận"],
["retake","재촬영","Retake photo","Chụp lại"],
["save_report","보고서 저장","Save report","Lưu báo cáo"],
],[4.0,3.6,4.7,4.7]),
p("기본 언어는 베트남어 vi이며 사용자가 en 또는 ko로 바꿀 수 있다. DB에는 scratch 같은 코드만 저장하고 화면에서 해당 언어의 문자열로 바꾼다. 언어 전환으로 사진, 로트, 메모, 검수 상태가 초기화되면 안 된다. 사용자 작성 메모와 원문 근거는 자동 번역해 덮어쓰지 않는다."),
p("버튼은 한 가지 행동을 뜻한다. 보고서 저장을 완료 승인 또는 출하 승인으로 번역하지 않는다. 이상 미검출은 정상 보증과 다르다. 베트남어 Đạt는 합격 의미를 가질 수 있어 검수자가 확인한 정상 또는 정상 참고 상태에만 사용하며 AI 미검출에 사용하지 않는다."),
p("초기 제안은 버튼 높이 44px 이상, 본문 16px 이상, 데스크톱 1366×768과 태블릿 768px에서 검수 동작 유지다. 긴 베트남어와 발음 기호가 잘리지 않도록 자동 줄바꿈을 허용한다. 상태는 색과 텍스트를 함께 사용한다. 원본과 오버레이 전환, 확대, 의심 부위 이전 다음 이동을 제공한다."),
p("베트남어 Chi tiết, linh kiện, mã hàng와 Burr 표기는 공장마다 달라질 수 있다. 현재 문구는 현지 승인 전 초안이다. glossary.json에 용어 코드, 번역, 사용 위치와 확인 사항을 남기고 현지 검수자 의견을 반영한다. 한국어와 영어도 동일한 검수 절차를 따른다."))

section("12 번역 검수 하네스와 역할",
p("번역 검수는 개발 과정에 포함한다. 모델 또는 사람이 번역한 초안을 구조 검사, 언어 검수, 업무 의미 검수와 배포 검수로 나누어 처리한다. 역할을 나눴다는 사실만으로 서로 독립적인 능력이 보장되는 것은 아니다. 실제 검수자나 모델 ID와 입력 해시를 남긴다."),
table(["역할","입력과 검사","기록"],[
["번역 작성","개념 코드 용어집 화면 행동으로 짧은 문구 작성","번역 파일 해시와 작성자"],
["언어 검수 ko en vi","각 언어의 자연스러움 핵심 의미 문장 길이","키별 문제 수정안 이유"],
["업무 의미 검수","의심 확정 정상 보증 저장 승인 구분","심각도와 업무 영향"],
["배포 검수","동일 내용 해시에 독립 승인 존재 확인","통과 또는 보류 상태"],
],[3.7,8.0,5.3]),
p("자동 검사는 3개 언어의 키 동일성, 빈 문구, 깨진 Unicode, {report_id} 같은 placeholder, 금지 HTML과 URL, 문구 길이를 확인한다. 초기 기준은 일반 문구 40문자와 경고 또는 오류 안내 90문자다. 글자 수만 맞추려고 필수 의미를 삭제하지 않는다."),
p("semantic_rules에는 개념별 보존 의미를 명시한다. 예를 들어 suspected는 검사 필요이고, no_anomaly_detected는 모델 미검출이며, cause_candidate는 확인되지 않은 가설이다. 역번역은 누락을 찾는 보조 방법으로 사용한다. 역번역이 비슷하다는 이유만으로 현장 의미를 승인하지 않는다."),
p("locale_harness.py는 한국어 영어 베트남어의 언어 검수와 업무 검수 6개 역할 패킷을 만든다. 각 결과는 language, role, content_sha256, reviewer_id, reviewed_at, review_method, status, findings를 반환한다. AI 사용 시 model_id와 prompt_sha256도 기록한다. 번역이 바뀌면 이전 해시의 승인은 무효다."),
p("locale_harness.py는 구조 검사와 역할 패킷을 만들고 role_runner.py는 로컬 llama.cpp 호환 서버의 /completion에 6개 검수 역할을 순차 요청한다. 모델과 서버는 별도로 준비하고 입력과 출력 길이를 수용할 context를 확보한다. JSON Schema를 검사하고 실패하면 최대 2회 시도한다. 역할별 입력 응답 오류와 수정 이유를 저장한다. 실제 모델의 의미 검수는 아직 실행하지 않았다. 베트남어 업무 의미의 최종 현장 승인은 factory_native_human 기록으로 남긴다."),
code("python harness.py --config configs/dinov3.json --stage locale"),
code("python role_runner.py --endpoint http://127.0.0.1:8080 --model-id ACTUAL_MODEL_AND_REVISION --language all"),
p("출력은 reviews/locale_audit.json과 role_packets.json이다. 구조 PASS와 의미 승인 APPROVED는 별도 상태다. 현재 실제 검수 승인이 없어 PENDING_REVIEW가 정상 결과다. 불필요한 장문, 반대 행동, 판단 확정 수준 변화와 중요 경고 누락은 배포 차단 결함으로 처리한다."))

section("13 자동 실험 하네스 구조",
p("하네스는 매번 동일 절차를 실행하고 입력부터 결과까지 추적한다. 초기 구현은 Python CLI이고, 복잡한 역할 실행과 중단 및 재개가 필요할 때 LangGraph로 확장한다. 실험 추적 UI가 필요하면 MLflow, 큰 데이터 버전 관리는 DVC를 추가한다. 이 도구들이 자동으로 제품 타당성이나 번역 의미를 보장하지는 않는다. [S07 S08 S09]"),
code("""audit → preflight → encode → normal bank
     → calibration → validation → model selection
     → locked test → inspector review → report
locale draft → structural checks → language review
     → domain review → release check
모든 단계 → 설정 해시 실행 상태 실패 이유 산출물 기록"""),
table(["현재 명령","산출물","실패 처리"],[
["stage audit","manifest data_audit","누락 수량 중복 경계 위반 시 중단"],
["stage preflight","장치와 환경 출력","CUDA 미지원 시 구성 자동 변경 없이 중단"],
["stage run","features bank threshold validation metrics","모델 접근 없거나 비정상 특징이면 FAILED"],
["stage test","test predictions metrics release record","검증 성공 전 또는 다른 선택 설정은 차단"],
["stage locale","역할 패킷과 번역 감사","문구 구조 오류는 실패 의미 미검수는 보류"],
],[4.0,6.6,6.4]),
p("실행 fingerprint는 설정, manifest, 가중치, 자체 Python 코드, backbone Python 코드와 환경으로 만든다. 다르면 새 디렉터리에 실행한다. 재개할 때 완료된 특징 파일을 재사용한다. 임시 파일을 만든 뒤 rename하여 중간에 끊긴 파일을 완료 산출물로 오인하지 않는다. 최종 제품에서는 각 캐시 파일 해시도 확인한다."),
p("현재 run은 단일 구성 실행이다. 여러 설정을 돌리는 sweep 실행기는 T05에서 순차 실행으로 추가한다. GPU 동시 작업은 1개로 제한하고 실행 시간과 OOM을 기록한다. 같은 설정이 OOM이면 자동 무한 반복하지 않는다. 입력 크기나 기준 수 변경은 새 구성과 결정 기록을 만든다."),
p("자동 개발 역할은 구현자, 검증자, 번역 작성자, 언어 검수자, 업무 검수자와 배포 검수자로 정의한다. records/tasks.json의 작업 의존성과 완료 조건을 사용한다. 코드 작성 에이전트를 연결한다면 허용된 작업 디렉터리와 명령 배열만 실행하고 테스트 근거 없이 작업을 complete로 표시하지 않는다. 현재는 작업 목록과 역할 계약까지 제공한다."))

section("14 결정 기록과 발표 근거",
p("왜 이렇게 만들었는지 설명하기 위해 개발 일지와 별개로 ADR을 남긴다. 결정은 구현 변경과 실험 결과에 연결한다. 실패한 방법과 적용 조건도 기록해 발표에서 선택의 이유와 실제 한계를 함께 설명한다."),
table(["기록","필수 내용","저장 위치"],[
["ADR","질문 결정 대안 근거 실험 ID 재검토 조건","records/decisions.jsonl"],
["실험","설정 환경 해시 지표 시간 실패 사례","runs/<fingerprint>/"],
["데이터","원본 출처 권한 수량 분리 정제 변경","data_audit와 acquisition.json"],
["검수","AI 제안 사람 수정 전후 이유 시간","reviews와 report_versions"],
["번역","언어 역할 입력 해시 수정 이유 승인","reviews/translations.json"],
["발표","주장 문장과 뒷받침 자료 연결","claims_register.json 후속 구현"],
],[2.2,9.0,5.8]),
p("ADR 초안에는 정상 특징 방식을 택한 이유, 유형 확인을 사람에게 남긴 이유, 3개 언어, 실제 데이터 선택과 배포 경로를 기록한다. 실험 후에는 proposed를 accepted 또는 rejected로 바꾸고 결과 파일 해시를 연결한다. 근거가 아직 없는 선택을 검증 완료처럼 표현하지 않는다."),
code("""발표 주장 예시
주장: 불량 마스크 없이 정상 영상으로 기준을 구축했다
근거: reference manifest + encoder 동결 설정 + bank log
주장: 작성 시간이 줄었다
근거: 같은 검사 과제의 기존 방식과 새 방식 사용자 측정
주장: 베트남 검수자가 쉽게 사용했다
근거: 현지 검수자 과제 수행 기록과 번역 승인
측정하지 않은 주장은 가설 또는 설계 목표로 표기"""),
p("코드 변경마다 변경 이유와 관련 작업 ID를 커밋에 남긴다. 실험 결과를 Git에 전부 넣지 말고 작은 요약과 결과 해시를 기록한다. 큰 산출물은 로컬 또는 허가된 파일 저장소에 두고 경로와 접근 권한을 별도로 관리한다."),
p("개발 로그와 UI 문구를 혼동하지 않는다. 관리자 기록은 충분히 상세해야 하지만 검수자 화면에는 검사에 필요한 핵심 표현만 표시한다. 영어 발표자는 한 실제 사례를 따라 사진 확인부터 근거와 보고서까지 설명하고 질문에는 해당 ADR과 실험 결과를 보여준다."))

section("15 개발 환경과 실행 명령",
p("개발 환경은 Windows 11, i7-13700F, RTX 4070 Ti VRAM 12282MiB, RAM 약 64GB다. 시스템 전체나 Codex 번들 환경에 ML 패키지를 섞지 않고 프로젝트 .venv를 사용한다. Python 3.12를 기준으로 삼고 성공한 환경의 실제 패키지를 잠근다."),
code("""# topic1_starter 디렉터리에서 실행
python -m venv .venv
.venv/Scripts/python.exe -m pip install --upgrade pip
.venv/Scripts/python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cu128
.venv/Scripts/python.exe -m pip install -r requirements-core.txt
.venv/Scripts/python.exe -m pip check
.venv/Scripts/python.exe -m pip freeze > requirements-win-cuda.lock.txt
.venv/Scripts/python.exe -m unittest discover -s tests -v"""),
p("위 torch와 torchvision CUDA 12.8 조합은 공식 이전 버전 설치 페이지에 명시된 선택이다. DINO repository의 실제 import와 장치 smoke test를 통과한 뒤 확정한다. 최신 버전 번호를 무조건 선택하지 않는다. Anomalib 비교 환경은 별도 .venv-baseline에 공식 요구사항대로 설치한다. [S06]"),
p("DINOv3 코드는 공식 저장소를 vendor/dinov3에 확보하고 commit ID를 기록한다. 허용된 방식으로 받은 Small 체크포인트를 models/dinov3_vits16.pth에 둔다. 접근 조건 동의를 자동으로 대신하거나 승인되지 않은 링크로 다운로드하지 않는다. DINOv2 대체는 별도 repository와 공개 체크포인트를 사용한다. [S04]"),
code(""".venv/Scripts/python.exe harness.py --config configs/dinov3.json --stage audit
.venv/Scripts/python.exe harness.py --config configs/dinov3.json --stage preflight
.venv/Scripts/python.exe harness.py --config configs/dinov3.json --stage run
.venv/Scripts/python.exe harness.py --config configs/dinov3.json --stage locale
.venv/Scripts/python.exe -m streamlit run app.py --server.address 127.0.0.1"""),
p("프로젝트 .venv에 core 패키지를 설치했고 pip check를 통과했다. torch와 실제 모델 가중치는 아직 준비하지 않아 ML 실행은 확인하지 않았다. requirements-core는 초기 설치 범위이며 실제 설치 버전은 requirements-win-core.lock.txt에 남긴다. Mac은 CPU 또는 MPS 환경을 별도 잠그고 Windows CUDA 환경을 그대로 복사하지 않는다. CUDA 툴킷 별도 설치를 전제로 하지 말고 공식 wheel과 드라이버를 우선 확인한다."))

section("16 개발 작업과 완료 조건",
table(["작업","내용","완료 산출물"],[
["T01 T02","격리 환경 데이터 및 모델 확보","pip check 장치 검사 출처 해시 접근 기록"],
["T03","데이터 정제와 split 잠금","데이터 감사 대표 영상 유사 중복 검토"],
["T04","동결 특징 기준선","정상 기준 임계값 검증 지표 의심 영역"],
["T05","모델과 전처리 비교","실험표 실패 사례 채택 ADR"],
["T06","최종 test 평가","선택 설정 잠금 test 지표와 결과 전체"],
["T07","검수 제품 기능","새 사진 분석 이력 수정 보고서 근거와 번역 모델 검증"],
["T08","언어와 현장 검수","세 언어 승인 용어집 사용자 과제 기록"],
["T09","배포","호환 번들 새 환경 테스트 백업 복구 및 접속 확인"],
["T10","발표","실제 사례 영상 지표 실패 사례 선택 이유"],
],[2.3,6.5,8.2]),
p("T04는 전체 데이터가 준비되기 전에도 소수 정상과 검증 영상으로 pipeline smoke test를 수행할 수 있다. 이 결과를 최종 성능으로 보고하지 않는다. 데이터 분리와 파일 계약이 잠긴 후 전체 실험으로 진행한다. 개발 일정은 대회 마감과 팀 인원이 확인되면 작업별 담당자를 붙인다."),
p("T07 구현 순서는 새 사진 입력과 작업 상태 → 원본 좌표 지도 → 검수 유형과 재촬영 → 변경 이력 → 근거 검색 → HTML 및 PDF 보고서 → 인증과 권한이다. 최소 기능에서 끝내지 말고 표의 완료 조건에 맞춰 연결한다. KB가 부족하면 미확인 분기까지 완성하고 근거 없는 원인 기능을 성공 처리하지 않는다."),
p("완전 자동화의 대상은 재현 가능한 데이터 검사 실험 평가 패키징과 역할 실행이다. 실제 정상 기준 확인, 현장 유형 정의와 물리 원인 확인은 결과물의 타당성에 영향을 주므로 사람의 확인을 기록한다. 자동화 하네스는 확인이 필요한 항목을 숨기지 않고 작업 목록으로 만든다."),
p("현재 tasks.json에는 각 작업의 선행 조건과 acceptance가 들어 있다. 완료 처리는 파일 존재만으로 판단하지 않고 체크 결과와 산출물 해시를 요구하도록 후속 실행기를 확장한다. 작업 실패를 retries 2회 이내로 제한하고 같은 실패가 반복되면 원인과 마지막 정상 산출물을 남긴다."))

section("17 성능 평가와 제품 검증",
p("평가는 탐지, 위치, 업무, 언어와 배포를 분리한다. 이미지 AUROC만 높아도 의심 부위가 잘못 표시되거나 보고서 근거가 없으면 제품 완료가 아니다. 정상 비율이 높은 데이터이므로 accuracy 단독 지표는 사용하지 않는다."),
table(["평가","지표 또는 검증","제안 완료 조건"],[
["이미지 탐지","AUROC recall precision FPR 혼동행렬","잠금 test 결과와 표본 수 모두 공개"],
["의심 위치","pixel AUROC AUPRO 작은 결함 recall","GT와 원본 좌표 대조 및 가장자리 실패 분석"],
["자원","warm 및 cold p50 p95 시간 최대 VRAM RAM","개발 PC에서 실제 측정 노트북 별도 측정"],
["보고서","필수 항목 근거 연결 오류","필수 누락 0 출처 없는 확정 원인 0"],
["번역","의미 행동 문구 길이 용어","핵심 의미 오류 0 현지 업무 용어 확인"],
["사용성","사진 등록 확인 저장 과제","3명 이상 파일럿 제안 실패와 수정 이유 기록"],
["배포","새 환경 시작 오프라인 복구","실제 새 환경과 외부 네트워크 smoke test"],
],[2.7,7.7,6.6]),
p("최종 성능 목표는 현장 정상 오탐과 놓치면 안 되는 결함 비용으로 조정한다. 현재 수치 목표는 개발 gate 제안이다. 특정 정확도가 이미 나왔다거나 공장 검수자를 대체할 수 있다고 말하지 않는다. 현재 코드의 시간은 cache 점수와 지도 생성 시간이고 실제 사진 처리 end-to-end 시간은 별도 측정해야 한다."),
p("계약 테스트는 정상 기준에 불량 진입 차단, cross-split 중복 및 그룹 누수, 좌표 복원, 거리 계산과 chunk 일치, quantile과 동점 AUROC, 번역 placeholder와 변경 후 승인 무효화를 검증한다. 제품 테스트는 같은 파일 두 번 전송, 저장 실패, 미검수 상태 내보내기, 사용자 권한과 보고서 수정 버전을 확인한다."),
p("대표 결과 모음에는 정상 성공, 불량 성공, 작은 결함, 오탐, 미탐과 다른 제품을 포함한다. 보기 좋은 성공 사례만 고르지 않는다. 공식 test에서 발표 사례를 고를 수 있지만 모델 튜닝에는 사용하지 않으며 전체 지표를 함께 보여준다."),
p("검수 시간 감소를 주장하려면 동일 난이도의 과제를 기존 방식과 새 방식으로 비교하고 순서 효과를 줄인다. 사용자 수, 과제 수, 중앙값과 범위 및 실패를 기록한다. 실제 사용자 측정이 없으면 예상 효과라고 표시한다."))

section("18 배포와 해외 발표 환경",
p("학습과 기준 구축은 현재 PC로 진행하고 실행 결과를 버전 번들로 묶는다. 정상 기준만 복사해서 새 사진을 분석할 수 있는 것은 아니다. 추론 환경에도 같은 인코더, 가중치, 전처리, 기준 배열과 임계값이 필요하다."),
table(["모드","구조","선택 조건"],[
["개발 PC","GPU 모델과 로컬 웹 UI","현재 개발 및 지표 측정 기본"],
["연구실 서버","서버 GPU 추론 노트북 브라우저","서버 운영자 허용 자원 및 해외 접속 확인"],
["공장 내부 서버","검수 단말과 내부 API","인증 권한 품목 기준 데이터 사용권 확보"],
["현지 오프라인","노트북 CPU 또는 MPS 모델","성능 측정과 패키지 가중치 사전 확보"],
["발표 자료","사전 계산 결과와 녹화 영상","실시간 시연이 요구되지 않거나 연결 실패"],
],[3.5,6.4,7.1]),
p("연구실 자원은 학습의 필수 전제가 아닌 배포 선택지로 둔다. 서버의 OS, GPU, 메모리, 가동 시간과 운영 권한을 먼저 확인한다. 내부망 주소가 있다는 사실만으로 베트남에서 접속할 수 있는 것은 아니다. 운영자가 허용한 VPN 또는 HTTPS 접근 경로를 구성하고 외부 통신망과 현지 통신망에서 시험한다."),
p("서버 배포는 앱을 loopback에 바인딩하고 HTTPS proxy와 인증 및 역할 권한을 붙인다. 인터넷에서 접근 가능한 포트에 초기 검수 UI를 그대로 노출하지 않는다. GPU worker 1개와 요청 큐로 시작하고 부하 측정 후 확장한다. proxy 신뢰 헤더는 실제 proxy 범위에만 허용한다. [S11]"),
p("번들은 weights hash, backbone commit과 코드 hash, preprocess version, bank와 threshold hash, product와 view, schema version, KB와 locale version, lockfile을 포함한다. 시작 때 불일치면 ready가 되지 않는다. 이전 정상 번들을 유지해 rollback하고 DB와 보고서 파일의 백업 및 복구를 시험한다."),
p("Radeon 내장 그래픽 노트북은 CUDA를 전제로 하지 않고 CPU 경로로 시험한다. MacBook Air M2는 메모리 용량 확인 후 MPS 또는 CPU를 별도 검증한다. 설치 wheel을 운영체제별로 준비하고 오프라인 상태에서 최초 실행까지 확인한다. 사전 계산 화면과 실시간 추론은 발표 화면에서 구분한다."))

section("19 영어 발표와 시각 자료",
p("영어 발표는 한 실제 사진이 검수 가능한 보고서가 되는 흐름을 중심으로 구성한다. 도입 문장은 From one part photo to a reviewable defect report로 사용할 수 있다. 이는 제품 설명 문구이며 실제 성능 주장은 검증 자료로만 뒷받침한다."),
table(["장면","보여줄 결과","설명 근거"],[
["문제","원본 사진과 검사 기록 항목","현장 반복 업무와 대회 요구사항"],
["위치","원본 오버레이 확대 부위","실제 모델 결과 원본 좌표"],
["확인","정상 참고와 유형 수정","사람 검토 기록"],
["다음 조치","근거 자료와 적용 조건","미확인 원인과 출처 구분"],
["보고서","언어 전환과 저장 결과","동일 코드 상태와 버전"],
["결과","지표 자원 오탐 및 미탐","잠금 평가 및 결정 기록"],
],[2.5,6.7,7.8]),
p("시각 자료는 원본, 의심 영역, 실제 GT 마스크를 명확히 구분한다. GT를 모델 출력처럼 표시하지 않는다. 열지도는 같은 범례를 사용해 사례 간 색의 의미가 일관되게 한다. 근거 자료가 비어 있으면 미확인 상태를 보여주는 것이 실제 기능이다."),
p("영어 발표 가능자는 결과와 한계 및 선택 이유를 설명한다. 한국어 개발 팀은 ADR과 실행 결과를 연결해 발표자가 질문에 답할 근거를 준비한다. 베트남어 UI는 현지 사용자 적용의 설계이고 현지 검증이 끝난 경우에만 검증 완료라고 설명한다."),
p("발표 전 핵심 사례 5개, 전체 지표, 실패 사례와 선택 ADR을 로컬 자료로 저장한다. 실시간 시연이 필수가 아니면 가장 안정적인 녹화 또는 사전 계산 결과로 제품 흐름을 설명한다. 연결 상태에 의존하는 연구실 서버 데모를 준비하더라도 로컬 대체 자료를 함께 둔다."),
p("관찰하지 않은 시간 단축, 고객사 만족, 현장 원인 정답과 높은 정확도를 장식용 숫자로 만들지 않는다. 계획 수치는 목표로, 측정값은 기기와 조건 및 표본 수와 함께 보여준다. 발표 자료 제작은 개발 T10에서 수행한다."))

section("20 현재 코드와 남은 개발 범위",
table(["구성","현재 상태","다음 검증"],[
["데이터 adapter","KSDD2 검사와 split 코드 구현","실제 전체 압축 파일로 수량 검사"],
["동결 DINO adapter","로컬 v2 v3 코드 구현","torch 설치 실제 체크포인트 smoke test"],
["특징 기준 임계값 평가","NumPy 계약 검사 통과","실제 이미지 validation 및 test"],
["3개 언어 UI","사전 결과 화면과 검수 저장 동작 검사","새 사진 API 및 실제 결과 연결"],
["번역 검수","구조 검사와 로컬 역할 실행기 구현","실제 언어 모델 실행과 현장 검수"],
["근거 지식","스키마와 빈 KB","원문 확보 검토 적용 필터"],
["기록","ADR 작업 목록 해시 실행 상태","발표 주장 연결과 UI 이력 이관"],
["배포","실행 지침과 구조","인증 권한 서버 오프라인 검증"],
],[4.0,6.5,6.5]),
p("코드가 존재하는 것과 실제 성능 검증을 마친 것은 다르다. 계약 테스트 12개는 중복 누수, 기준 분리, 거리 계산, 좌표 크기 복원, threshold, 번역 구조와 역할 응답 계약을 확인한다. 이 테스트에 사용한 작은 합성 영상과 특징은 코드 검사 fixture이며 실험 데이터나 탐지 성능 근거가 아니다."),
p("현재 하네스는 한 설정을 재현 가능하게 실행하고 로컬 번역 검수 역할을 요청할 수 있는 시작 코드다. 완전 자동 개발 에이전트, 실제 번역 모델 의미 검증, 실제 공장 사용 인증과 새 사진 업로드 분석은 아직 완료하지 않았다. 이 문서의 작업별 완료 조건까지 이행해야 개발 완료로 판단한다."),
p("다른 오픈소스 조사 결과는 docs/open_source_choices.json에 역할과 채택 이유를 기록했다. Anomalib과 원 AnomalyDINO는 비교 대상으로, FAISS는 큰 기준 검색에, FiftyOne은 데이터 검토에, LangGraph는 복잡한 검수 중단과 재개에, MLflow와 DVC는 기록 확장에 사용한다. 모든 도구를 처음부터 의존성으로 설치하지 않는다."),
p("private GitHub 저장소에는 자체 코드, 스키마, 역할 계약, 초기 번역과 개발 문서만 올린다. 대회 원문, 개인 대화, 기업 비공개 데이터, 계정 정보와 가중치는 제외한다. 지금 결과의 범위와 남은 작업을 README에 같은 수준으로 표시한다. 저장소에 올린다는 사실은 공장 서비스 배포와 다르다."))

SOURCES = [
("S01", "KSDD2 공식 데이터와 사용 조건", "https://www.vicos.si/resources/kolektorsdd2/"),
("S02", "KSDD2 원저자 파일과 마스크 계약", "https://github.com/vicoslab/mixed-segdec-net-comind2021/blob/master/data/input_ksdd2.py"),
("S03", "MVTec AD 공식 데이터", "https://www.mvtec.com/research-teaching/datasets/mvtec-ad"),
("S04", "DINOv3 공식 코드 모델과 접근 조건", "https://github.com/facebookresearch/dinov3"),
("S05", "AnomalyDINO 공식 재현 코드", "https://github.com/dammsi/AnomalyDINO"),
("S06", "PyTorch 공식 버전별 설치 조합", "https://pytorch.org/get-started/previous-versions/"),
("S07", "LangGraph 공식 개요", "https://docs.langchain.com/oss/python/langgraph/overview"),
("S08", "MLflow 공식 실험 기록", "https://mlflow.org/docs/latest/ml/tracking/"),
("S09", "DVC 공식 시작 문서", "https://doc.dvc.org/start"),
("S10", "Streamlit 공식 문서", "https://docs.streamlit.io/"),
("S11", "FastAPI 공식 컨테이너 및 HTTPS 배포", "https://fastapi.tiangolo.com/deployment/docker/"),
("S12", "Docling 공식 고급 옵션", "https://docling-project.github.io/docling/usage/advanced_options/"),
("S13", "Anomalib 공식 코드", "https://github.com/open-edge-platform/anomalib"),
("S14", "FiftyOne Brain 공식 데이터 분석", "https://docs.voxel51.com/brain.html"),
("S15", "FAISS 공식 설치 플랫폼", "https://github.com/facebookresearch/faiss/blob/main/INSTALL.md"),
("S16", "Real IAD 공식 데이터", "https://realiad4ad.github.io/Real-IAD/"),
("S17", "VisA 공식 데이터", "https://github.com/amazon-science/spot-diff"),
]
section("21 출처와 확인 범위",
p("기술과 데이터 확인 기준일은 2026년 10월 8일이다. 모델과 공개 데이터의 제공 조건은 내려받을 때 다시 기록한다. 본문의 구현 파라미터와 완료 기준은 공식 자료를 참고해 제안한 프로젝트 설계이며 출처의 성능을 그대로 재현했다는 의미가 아니다."),
p("대회 주제 범위는 사용자 작업 공간의 주제 안내 PDF 6쪽과 7쪽에서 확인했다. 해당 원문은 저장소에 재배포하지 않는다. MC 제품별 실제 영상과 원인 기록은 확보되지 않았으므로 이 설계는 공개 자료를 이용한 개발 및 현장 이전 절차를 포함한다."),
{"kind":"sources","items":SOURCES})


def font(run, size=None, bold=None):
    run.font.name = "Malgun Gothic"
    run.font.color.rgb = RGBColor(0, 0, 0)
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "맑은 고딕")
    if size: run.font.size = Pt(size)
    if bold is not None: run.bold = bold


def hyperlink(paragraph, label, url):
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    rel = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    tag = OxmlElement("w:hyperlink"); tag.set(qn("r:id"), rel)
    run = OxmlElement("w:r"); props = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts"); fonts.set(qn("w:ascii"), "Malgun Gothic"); fonts.set(qn("w:eastAsia"), "맑은 고딕"); props.append(fonts)
    color = OxmlElement("w:color"); color.set(qn("w:val"), "000000"); props.append(color)
    run.append(props); tx = OxmlElement("w:t"); tx.text = label; run.append(tx); tag.append(run); paragraph._p.append(tag)


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(1.9), Cm(1.8)
    sec.left_margin, sec.right_margin = Cm(2), Cm(2)
    for name in ["Normal","Title","Subtitle","Heading 1","Heading 2","List Bullet"]:
        s = doc.styles[name]
        s.font.name = "Malgun Gothic"; s.font.color.rgb = RGBColor(0,0,0)
        s._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "맑은 고딕")
    normal = doc.styles["Normal"]
    normal.font.size = Pt(10.5)
    normal.paragraph_format.line_spacing = 1.10
    normal.paragraph_format.space_after = Pt(5)
    doc.styles["Title"].font.size = Pt(24)
    doc.styles["Heading 1"].font.size = Pt(17)
    doc.styles["Heading 1"].paragraph_format.space_after = Pt(14)
    doc.styles["Heading 1"].paragraph_format.keep_with_next = True
    # Remove inherited template borders, including Word's blue Title rule.
    for style in doc.styles:
        pp = style._element.find(qn("w:pPr"))
        if pp is not None:
            for border in list(pp.findall(qn("w:pBdr"))): pp.remove(border)
    header = sec.header.paragraphs[0]
    font(header.add_run("주제 1 외관 검사 에이전트 개발 명세서   2026 10 08"), 8)
    footer = sec.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    font(footer.add_run("개발 기준 문서 1.0   |   "), 8)
    field = OxmlElement("w:fldSimple"); field.set(qn("w:instr"), "PAGE"); footer._p.append(field)
    doc.add_paragraph("주제 1 외관 검사 에이전트 개발 명세서", "Title")
    intro = doc.add_paragraph("데이터부터 검수 보고서 번역 검수와 배포까지")
    font(intro.runs[0], 13)
    doc.add_paragraph("버전 1.0   작성 기준 2026년 10월 8일")
    doc.add_paragraph("이 문서는 팀이 개발을 이어갈 수 있도록 데이터 계약, 모델 계산, 자동화 절차, 사용자 화면과 완료 조건을 정의한다. 결정 이유와 평가 근거를 기록해 개발과 발표가 같은 사실을 공유하도록 한다.")
    doc.add_paragraph("우선 구현은 정상 영상 특징으로 의심 부위를 찾고 검수자가 불량 유형과 보고서를 확인하는 방식이다. 실제 모델 성능은 이후 실험으로 확인하며 초기 코드의 검증 범위와 남은 작업을 분명히 표시한다.")
    doc.add_paragraph("읽는 순서", "Heading 2")
    for text in ["개발과 데이터   1부터 9", "검수 화면과 하네스   10부터 14", "실행과 완료 검증   15부터 17", "배포와 발표   18부터 21"]:
        doc.add_paragraph(text)
    doc.add_paragraph("함께 제공한 파일: topic1_starter 코드와 스키마 및 같은 내용의 HTML 읽기본. Word 문서의 단계별 완료 조건은 시작 코드 이후의 후속 개발 범위까지 포함한다.")
    for data in SECTIONS:
        heading = doc.add_paragraph(data["title"], "Heading 1")
        heading.paragraph_format.page_break_before = True
        for b in data["blocks"]:
            if b["kind"] == "p":
                doc.add_paragraph(b["text"])
            elif b["kind"] == "list":
                for item in b["items"]: doc.add_paragraph(item, "List Bullet")
            elif b["kind"] == "code":
                para = doc.add_paragraph()
                para.paragraph_format.space_before = Pt(4); para.paragraph_format.space_after = Pt(9)
                para.paragraph_format.line_spacing = 1.05
                for i, line in enumerate(b["text"].splitlines()):
                    if i: para.add_run().add_break()
                    font(para.add_run(line), 9)
            elif b["kind"] == "table":
                tb = doc.add_table(rows=1, cols=len(b["headers"])); tb.autofit = False; tb.alignment = WD_TABLE_ALIGNMENT.CENTER
                widths = b["widths"] or [17/len(b["headers"])] * len(b["headers"])
                for col, width in zip(tb.columns, widths): col.width = Cm(width)
                for i, label in enumerate(b["headers"]): tb.rows[0].cells[i].text = label
                for row in b["rows"]:
                    cells = tb.add_row().cells
                    for i, value in enumerate(row): cells[i].text = str(value)
                props = tb._tbl.tblPr
                borders = OxmlElement("w:tblBorders")
                for edge in ["top","left","bottom","right","insideH","insideV"]:
                    el = OxmlElement("w:"+edge); el.set(qn("w:val"),"single"); el.set(qn("w:sz"),"4"); el.set(qn("w:color"),"D9D9D9"); borders.append(el)
                props.append(borders)
                repeat = OxmlElement("w:tblHeader"); tb.rows[0]._tr.get_or_add_trPr().append(repeat)
                for ri, row in enumerate(tb.rows):
                    cant = OxmlElement("w:cantSplit"); row._tr.get_or_add_trPr().append(cant)
                    for ci, cell in enumerate(row.cells):
                        cell.width = Cm(widths[ci]); cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                        cp = cell._tc.get_or_add_tcPr(); margins = OxmlElement("w:tcMar")
                        for side in ["top","left","bottom","right"]:
                            mar = OxmlElement("w:"+side); mar.set(qn("w:w"),"85"); mar.set(qn("w:type"),"dxa"); margins.append(mar)
                        cp.append(margins)
                        if ri == 0:
                            shade = OxmlElement("w:shd"); shade.set(qn("w:fill"),"E8EDF2"); cp.append(shade)
                        for para in cell.paragraphs:
                            para.paragraph_format.space_after = Pt(2); para.paragraph_format.space_before = Pt(2); para.paragraph_format.line_spacing = 1.08
                            if ci == 0 and widths[ci] < 3: para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            for run in para.runs: font(run, 9.3, ri == 0)
                gap = doc.add_paragraph(); gap.paragraph_format.space_after = Pt(1); gap.paragraph_format.space_before = Pt(0); font(gap.add_run(""),4)
            elif b["kind"] == "sources":
                for sid, title, url in b["items"]:
                    para = doc.add_paragraph(); para.paragraph_format.space_after = Pt(6)
                    font(para.add_run(sid+"   "),9.5,True); hyperlink(para,title,url)
    doc.core_properties.title = "주제 1 외관 검사 에이전트 개발 명세서"
    doc.core_properties.author = ""
    output = ROOT / "docs/주제1_개발명세서_20261008.docx"
    doc.save(output)
    reading = ['<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>주제 1 개발 명세서</title><style>body{font:16px/1.7 system-ui,sans-serif;color:#152231;max-width:1080px;margin:40px auto;padding:0 24px}h1,h2{color:#000}section{margin:48px 0;border-top:1px solid #ddd;padding-top:24px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #d9d9d9;padding:10px;text-align:left}th{background:#e8edf2}pre{background:#f3f5f7;white-space:pre-wrap;overflow-wrap:anywhere;padding:16px;font-size:13px}a{color:#174d72}nav{columns:2}@media print{section{break-before:page}body{margin:0}nav{columns:1}}</style><h1>주제 1 외관 검사 에이전트 개발 명세서</h1><p>버전 1.0 · 2026년 10월 8일 · 실제 모델 성능과 현장 번역은 검증 전</p><nav>']
    for i, s in enumerate(SECTIONS): reading.append(f'<div><a href="#s{i}">{html.escape(s["title"])}</a></div>')
    reading.append('</nav>')
    for i, s in enumerate(SECTIONS):
        reading.append(f'<section id="s{i}"><h2>{html.escape(s["title"])}</h2>')
        for b in s["blocks"]:
            if b["kind"] == "p": reading.append('<p>'+html.escape(b["text"])+"</p>")
            elif b["kind"] == "list": reading.append('<ul>'+''.join('<li>'+html.escape(t)+'</li>' for t in b["items"])+"</ul>")
            elif b["kind"] == "code": reading.append('<pre>'+html.escape(b["text"])+"</pre>")
            elif b["kind"] == "table": reading.append('<table><thead><tr>'+''.join('<th>'+html.escape(h)+'</th>' for h in b["headers"])+"</tr></thead><tbody>"+''.join('<tr>'+''.join('<td>'+html.escape(str(c))+'</td>' for c in r)+'</tr>' for r in b["rows"])+"</tbody></table>")
            elif b["kind"] == "sources": reading.append('<ul>'+''.join(f'<li>{sid} <a href="{url}">{html.escape(title)}</a></li>' for sid,title,url in b["items"])+"</ul>")
        reading.append('</section>')
    reading.append('</html>')
    (ROOT / "docs/주제1_개발명세서_20261008.html").write_text(''.join(reading),encoding="utf-8")
    (ROOT / "docs/spec_content.json").write_text(json.dumps(SECTIONS,ensure_ascii=False,indent=2),encoding="utf-8")
    print(output)


if __name__ == "__main__": build()
