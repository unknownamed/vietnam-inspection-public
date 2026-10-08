"""Build a separate reader-first proposal without editing existing specifications."""
from pathlib import Path
import base64
import html
import json
import math
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
TITLE = "주제 1 공장 외관 검사 서비스 기획서"
STEM = "주제1_서비스구조_기획서_20261008"
FONT = r"C:\Windows\Fonts\malgun.ttf"
BOLD_FONT = r"C:\Windows\Fonts\malgunbd.ttf"
INK, MUTED = "#15232f", "#4c5966"
BLUE, PALE, GREEN, AMBER = "#225c84", "#edf4f9", "#eaf3ee", "#fff4df"


def p(text): return {"kind": "p", "text": text}
def h(text): return {"kind": "h", "text": text}
def items(*values): return {"kind": "list", "items": list(values)}
def fig(name, caption): return {"kind": "figure", "name": name, "caption": caption}
def table(headers, rows, widths): return {"kind": "table", "headers": headers, "rows": rows, "widths": widths}
def source(label, url): return {"kind": "source", "label": label, "url": url}


SECTIONS = [
    {"title": "1 서비스의 전체 흐름", "lead": "공장 검수자가 사진으로 의심 부위를 확인하고 검사 보고서를 남기는 서비스다.", "blocks": [
        p("검수자는 제품 사진과 부품 정보를 등록한다. AI가 정상 제품과 다른 부분을 표시하면 검수자가 원본과 정상 참고 사진을 비교해 확인한다. 확인한 유형과 메모를 바탕으로 보고서를 저장하고, 근거가 있는 경우에는 원인 후보와 다음 확인 항목도 함께 남긴다."),
        fig("service_flow", "목표 서비스 흐름  AI의 제안 뒤에 검수자의 확인이 이어진다"),
        h("이 서비스를 사용하는 사람"),
        p("주 사용자는 공장 검수자다. 품질 담당자는 저장된 검사 결과와 수정 이력을 검토한다. 개발팀은 검사 화면 밖에서 데이터와 정상 기준을 관리하고, 발표자는 실제 결과와 근거를 이용해 서비스 효과를 설명한다."),
        h("최종 결과물"),
        items("검수 화면  원본 사진, 의심 부위, 정상 참고 사진과 검수자의 판단을 한 작업 공간에서 확인한다.", "검사 보고서  사진과 표시 영역, 확인된 유형, 메모, 근거, 확인자와 확인 시점을 묶어 저장한다.", "발표 자료  실제 결과와 실패 사례를 함께 제시하고, 선택 이유와 성능 수치를 연결한다."),
        p("기획의 중심은 사진에서 보고서까지의 업무 흐름이다. 사진만으로 원인을 확정할 수 없는 경우에는 원인 미확정을 유지하며, 저장한 보고서는 후속 품질 검토에 사용한다."),
    ]},
    {"title": "2 검수자와 AI가 함께 검사하는 과정", "lead": "한 건의 검사는 사진 등록에서 시작해 사람이 확인한 기록으로 끝난다.", "blocks": [
        fig("roles_flow", "검수자의 작업과 시스템의 작업  같은 검사 건을 순서대로 넘긴다"),
        table(["단계", "검수자의 작업", "시스템이 돌려주는 결과"], [
            ["1 등록", "사진과 부품 또는 LOT 정보 입력", "검사 건 생성과 원본 보존"],
            ["2 분석", "분석 요청 후 결과 대기", "의심 부위와 정상 참고 사진"],
            ["3 확인", "표시 영역 확인과 유형 선택", "사람의 판단을 AI 제안과 함께 기록"],
            ["4 근거", "공정 정보와 메모 확인", "적용 가능한 자료와 원인 후보 또는 미확정"],
            ["5 저장", "보고서 내용을 확인하고 저장", "검사 기록과 조회 가능한 보고서"],
        ], [2.1, 7.2, 7.7]),
        h("중간에 다시 확인해야 하는 경우"),
        items("흐리거나 반사가 심한 사진  재촬영으로 돌아간다. 촬영 실패를 정상 판정으로 저장하지 않는다.", "AI가 의심 부위를 찾지 못한 사진  미탐지 상태를 보여주고 검수자가 직접 확인한다.", "검수자가 유형을 판단하기 어려운 사진  추가 확인 필요로 보류하고 보고서는 초안으로 남긴다.", "분석에 실패한 사진  원본을 보존하고 재시도할 수 있게 한다. 오류를 검사 완료로 처리하지 않는다."),
        p("검수자가 AI 제안을 수정하면 수정 전후와 이유를 남긴다. 수정 기록은 이후 개선 자료가 되며, 정상 기준 반영은 품질 검토를 거쳐 별도로 진행한다."),
    ]},
    {"title": "3 검사 화면의 구성", "lead": "사진을 비교하고 판단한 뒤 저장하는 순서가 화면 배치와 일치하도록 만든다.", "blocks": [
        fig("screen_layout", "검수 화면 구성안  사진 비교와 확인 행동이 화면의 중심이다"),
        h("등록부터 확인까지"),
        p("상단에서 사진과 부품 정보를 등록한다. 중앙에는 원본, 의심 부위 표시, 정상 참고 사진을 나란히 배치한다. 검수자는 표시를 끄거나 원본을 확대해 확인하고, 아래에서 유형과 짧은 메모를 입력한다. 부위 표시의 조정 기능은 후속 구현에 포함한다."),
        h("검수자가 판단하는 항목"),
        p("유형은 정상, 스크래치, 찍힘, 버, 기타와 미확인으로 시작한다. 공개 데이터만으로 이 유형을 자동 분류할 정답이 충분하지 않으므로 첫 버전에서는 검수자가 확인한다. 미확인 상태는 추가 검토로 넘긴다."),
        h("보고서와 검사 이력"),
        p("확인한 내용을 보고서 미리보기에서 검토한 뒤 저장한다. 검사 이력에서는 사진, 판정, 부품 또는 LOT, 확인 시점으로 찾는다. 저장한 내용을 수정하면 새 버전과 수정 이유를 남기고 이전 기록을 유지한다."),
        h("화면 문구"),
        p("사용자는 한국어, 영어, 베트남어 중 하나를 선택한다. 문구는 사진, 분석, 의심 부위, 유형, 재촬영, 확인, 보고서 저장처럼 검사 행동을 안내하는 말로 제한한다. 모델 설정과 실험 정보는 관리 화면과 개발 기록에 둔다."),
    ]},
    {"title": "4 서비스가 연결되는 구조", "lead": "사용자 화면은 검사 처리와 연결되고, 처리 결과는 기록 저장소와 보고서로 이어진다.", "blocks": [
        fig("architecture", "서비스 구조  정상 기준은 AI 분석에 쓰이고 업무 자료는 근거 검토에 쓰인다"),
        table(["구성 요소", "담당하는 일", "주고받는 정보"], [
            ["검수 화면", "등록과 사진 비교 및 사람의 확인", "사진과 부품 정보 → 확인된 유형과 메모"],
            ["검사 처리", "한 건의 진행 상태 관리", "등록 → 분석 → 검토 → 저장 또는 보류"],
            ["AI 분석", "정상 기준과 비교해 의심 영역 계산", "사진과 정상 기준 → 의심 부위와 참고 사진"],
            ["근거 검토", "제품과 공정에 적용 가능한 자료 연결", "확인 유형과 공정 정보 → 후보와 확인 항목"],
            ["기록과 보고서", "판단 근거와 수정 이력 보존", "원본과 결과 및 확인 정보 → 조회와 보고서"],
        ], [3.0, 6.6, 7.4]),
        p("DINOv3는 AI 분석에서 이미지 특징을 추출한다. 보고서는 확인된 기록을 정해진 형식에 넣어 만든다. 기본 검사 흐름에 LLM 학습은 필요하지 않으며, 번역 검수에 사용할 언어 모델은 별도의 도구로 운영할 수 있다."),
        p("정상 기준과 근거 자료는 서로 다른 역할을 한다. 정상 기준은 사진에서 다른 부분을 찾는 데 쓰이고, 근거 자료는 확인된 불량에 대해 어떤 조사를 이어갈지 안내하는 데 쓰인다."),
    ]},
    {"title": "5 서비스를 사용하기 전에 준비하는 데이터", "lead": "실제 사진을 정리하고 정상 기준을 만든 다음, 따로 보관한 사진으로 성능을 확인한다.", "blocks": [
        fig("data_flow", "개발용 데이터 준비  정상 기준과 성능 평가용 사진을 분리한다"),
        h("첫 데이터는 공개 산업 사진"),
        p("KSDD2를 첫 실험 데이터로 사용한다. 실제 생산품 표면 영상 3,335장과 불량 위치 정답이 공개돼 있어 의심 부위 탐지가 가능한지 확인할 수 있다. 이 사진은 M&C 자체 제품 사진과 구분해 설명한다. [자료 1]"),
        table(["데이터", "사용하는 곳", "왜 나누는가"], [
            ["정상 기준 사진", "정상 특징을 저장하는 데 사용", "AI가 비교할 정상 상태를 만든다"],
            ["조정용 정상 사진", "의심으로 볼 기준을 정함", "기준 구축에 쓰지 않은 정상으로 조정한다"],
            ["검증 사진", "정상과 불량에서 여러 방법 비교", "좋은 방법을 선택할 근거를 얻는다"],
            ["최종 평가 사진", "선택을 마친 뒤 마지막 성능 평가", "방법을 고르는 데 미리 사용하지 않는다"],
        ], [3.4, 6.7, 6.9]),
        h("사진이 실제로 지나가는 준비 단계"),
        p("원본을 보존하고 깨진 파일, 누락된 정답, 해상도 불일치와 중복을 확인한다. 각 사진에는 출처, 정상 여부, 원본 위치와 용도를 연결한다. 같은 사진이 기준 구축과 평가에 동시에 들어가지 않게 관리한다."),
        p("처음에는 증강하지 않은 실제 사진으로 결과를 얻는다. 촬영 차이에 대한 보강은 이후 검증에서 효과를 확인한 경우에 추가한다. 현장 사진을 확보하면 허용된 사용 범위에서 품목과 촬영 조건별 정상 기준을 다시 만든다."),
    ]},
    {"title": "6 DINOv3가 의심 부위를 찾는 방식", "lead": "이미 학습된 DINOv3로 사진 특징을 읽고, 정상 제품의 특징과 비교한다.", "blocks": [
        fig("dino_flow", "정상 기준 준비와 검사  두 흐름이 특징 비교 단계에서 만난다"),
        h("준비할 때 하는 일"),
        p("정상 사진을 작은 영역으로 나누어 DINOv3가 특징을 읽게 한다. 특징은 사람이 읽는 설명문 대신 컴퓨터가 비교할 수 있는 숫자 묶음이다. 여러 정상 사진의 특징을 모아 정상 기준으로 저장한다."),
        h("검사할 때 하는 일"),
        p("검사 사진에서도 같은 방식으로 특징을 읽는다. 각 영역이 정상 기준과 얼마나 다른지 계산해 원본 사진 위에 의심 부위를 표시한다. 검수자가 비교할 정상 참고 사진도 함께 제공한다."),
        h("현재 PC에서 시작하는 방법"),
        p("작은 DINOv3 ViT-S/16 모델을 고정해 사용하고 모델 전체를 다시 학습시키지 않는다. 현재 PC의 RTX 4070 Ti 12GB와 RAM 64GB를 개발 기준으로 삼는다. 사진을 한 장씩 처리하는 구성으로 시작하고 실제 처리 시간과 메모리는 실험에서 측정한다. [자료 2]"),
        h("사진 분석 결과를 해석하는 방법"),
        p("색이 표시된 곳은 정상 기준과 다른 영역이다. 표시 강도를 곧바로 불량 확률로 해석하지 않는다. AI가 찾은 위치는 검수의 출발점이며, 불량 유형과 정상 여부는 검수자가 확인해 기록한다."),
        p("라벨 없이 시작한다는 말은 불량 위치를 직접 표시해 모델을 학습시키는 작업을 줄인다는 뜻이다. 정상 사진의 선별과 성능 평가용 정답은 계속 필요하다. 준비된 모델의 접근 조건을 충족한 뒤 실제 데이터로 검증한다."),
    ]},
    {"title": "7 근거를 확인하고 보고서를 남기는 과정", "lead": "관찰한 사실과 원인 후보를 구분하고, 판단에 사용한 자료를 검사 기록에 연결한다.", "blocks": [
        fig("evidence_flow", "근거 검토 흐름  적용 자료가 없으면 원인 미확정을 유지한다"),
        h("원인 후보를 제시할 수 있는 조건"),
        p("검수자가 불량 유형을 확인하고 제품과 공정 정보를 입력하면, 시스템은 적용 가능한 작업 기준이나 검증된 사례를 찾는다. 일치하는 근거가 있으면 원인 후보와 다음 확인 항목을 보여준다. 자료가 없거나 공정이 맞지 않으면 원인은 미확정으로 남긴다."),
        h("보고서에 들어가는 내용"),
        table(["구분", "저장 내용"], [
            ["제품과 사진", "검사 번호, 부품, LOT, 원본과 표시 영역"],
            ["사람의 판단", "확인한 유형과 상태, 메모, 확인자와 시점"],
            ["근거와 후속 조치", "적용 자료, 원인 후보 또는 미확정, 다음 확인 항목"],
            ["추적 정보", "사용한 정상 기준과 모델 버전, 수정 이유와 보고서 버전"],
        ], [3.7, 13.3]),
        h("개발과 발표에 남기는 기록"),
        p("개발팀은 어떤 선택을 했는지, 왜 선택했는지, 어떤 실험으로 확인했는지 남긴다. 발표에서 제시하는 성능 수치와 사진은 해당 실험 기록에 연결한다. 검수자가 바꾼 판단과 실제 실패 사례도 보존해 결과의 한계를 설명할 수 있게 한다."),
        p("첫 보고서는 정해진 형식에 확인된 기록을 넣어 생성한다. 저장 뒤에는 담당자가 내용을 다시 검토할 수 있으며, 품질 책임자의 출하 판단은 공장의 업무 절차에 따른다."),
    ]},
    {"title": "8 세 언어를 검수하는 운영 구조", "lead": "같은 검사 행동이 한국어 영어 베트남어에서 같은 의미로 전달돼야 한다.", "blocks": [
        fig("translation_flow", "번역 검수 하네스  검사 실행과는 별도로 문구를 점검하고 승인한다"),
        p("번역 하네스는 여러 검수 역할을 정해진 순서로 실행하고, 지적 사항과 수정 이유를 남기는 작업 틀이다. 같은 행동의 이름과 의미를 먼저 정한 뒤 세 언어 문구를 만들고, 언어별로 언어 검수와 업무 검수를 수행한다."),
        table(["역할", "확인하는 내용", "통과 기준"], [
            ["구조 검사", "문구 누락과 길이 및 표시 형식", "세 언어에 같은 행동과 상태가 존재"],
            ["언어 검수 3개", "자연스럽고 짧은 표현", "문법과 의미가 맞고 불필요한 말이 없음"],
            ["업무 검수 3개", "판정 상태와 검사 행동의 의미", "의심과 정상 및 원인 후보를 혼동하지 않음"],
            ["현지 검수자", "베트남 공장에서 쓰는 실제 용어", "현장에서 이해되는지 확인 기록을 남김"],
        ], [3.2, 7.0, 6.8]),
        h("수정이 생기면 다시 검사"),
        p("언어 검수나 업무 검수에서 문제를 찾으면 문구를 수정하고 영향을 받는 언어를 다시 확인한다. 승인된 문구가 바뀌면 재검수가 필요하다. 결과에는 검수자 또는 사용 모델, 문구 버전, 수정안과 이유를 남긴다."),
        h("짧게 쓰되 필요한 의미는 유지"),
        p("사진, 분석, 유형, 재촬영, 확인, 보고서 저장처럼 행동을 분명히 하는 말을 사용한다. 의심 상태와 추가 확인 필요는 짧더라도 남긴다. 현재 문구는 초안이며, 구조 검사 통과와 현지 의미 검수 완료는 각각 기록한다."),
        p("한 모델에 역할을 나누어 요청하는 방식은 초안 점검에 활용한다. 실제 언어 능력과 공장 용어가 검증된 사람의 확인을 통해 최종 문구를 확정한다."),
    ]},
    {"title": "9 개발을 진행하는 순서", "lead": "사진 분석 가능성을 먼저 확인하고, 검수 업무와 언어 및 배포를 차례로 완성한다.", "blocks": [
        fig("development_flow", "개발 순서  화면과 번역 초안은 준비하되 실제 분석 결과로 업무를 완성한다"),
        table(["단계", "완료하면 남는 결과물", "다음으로 넘어가는 조건"], [
            ["1 업무 정리", "검사 시나리오와 화면 구성", "등록부터 저장까지 사람의 행동이 정해짐"],
            ["2 자료 준비", "정제된 사진과 사용 조건 기록", "정상 기준과 평가 사진 분리 및 오류 확인"],
            ["3 AI 검증", "실제 의심 부위와 측정 결과", "성공과 실패 사례 및 성능과 자원 사용 기록"],
            ["4 업무 완성", "새 사진 검사와 확인 및 보고서", "일반 흐름과 보류 및 수정 흐름 동작"],
            ["5 언어 확정", "세 언어 문구와 검수 기록", "언어와 업무 의미 및 현지 용어 확인"],
            ["6 배포 점검", "실행 패키지와 복구 방법", "사용할 기기에서 시작과 저장 및 복구 확인"],
            ["7 발표 준비", "실제 결과 갤러리와 발표 자료", "시연 환경 확인 또는 실제 결과 영상 준비"],
        ], [2.5, 6.5, 8.0]),
        h("자동화가 맡는 일"),
        p("하네스가 데이터 오류 검사, 특징 추출, 비교 실험, 평가와 번역 구조 검사를 반복 실행하고 결과를 모은다. 실패하면 실패한 단계와 이유를 남긴다. 정상 자료의 확인, 원인 근거 판단과 현지 용어 확정은 담당자의 검토를 거친다."),
        h("결과를 보고 선택하는 지점"),
        p("DINOv3 결과가 검증 목표에 못 미치면 더 큰 모델을 바로 도입하기 전에 입력 크기와 정상 기준 및 대체 방법을 비교한다. 선택한 설정은 검증 자료로 결정하고, 따로 보관한 최종 평가 사진으로 마지막 결과를 확인한다."),
    ]},
    {"title": "10 배포와 발표 및 완료 기준", "lead": "개발은 현재 PC에서 진행하고, 발표 방식은 실제 실행 환경을 확인해 결정한다.", "blocks": [
        table(["사용 상황", "실행 구조", "준비해야 할 것"], [
            ["개발과 결과 생성", "현재 PC에서 사진 분석과 UI 실행", "실제 데이터 및 모델 연결과 자원 측정"],
            ["서버로 현지 시연", "서버에서 분석하고 노트북으로 접속", "베트남에서 접근 확인과 인증 및 연결 점검"],
            ["현지 오프라인 시연", "노트북 안에서 분석과 UI 실행", "Radeon 또는 M2 기기에서 호환성과 속도 측정"],
            ["발표 중심 진행", "실제 결과 사진과 저장 보고서 및 영상", "원본부터 확인과 저장까지 실제 수행한 자료"],
        ], [3.7, 6.3, 7.0]),
        h("발표에서 보여줄 장면"),
        p("원본 사진을 먼저 보여주고 의심 영역 표시를 겹쳐 설명한다. 이어서 정상 참고 사진과 검수자의 수정, 최종 보고서를 제시한다. 영어 발표자는 각 화면에서 사람이 무엇을 판단하는지 설명하고, 실제 성능과 실패 사례를 근거로 결과를 소개한다."),
        h("현재 준비된 것과 완성에 필요한 것"),
        p("현재는 데이터 검사와 실험 하네스, 계산된 결과를 확인하는 UI 시작 코드, 세 언어 초안과 번역 검수 구조가 준비돼 있다. 계약 테스트 12개와 세 언어 UI 및 검사 기록 저장 검증을 통과했다. 실제 데이터와 모델의 탐지 평가, 새 사진 분석 연결, 현지 번역 검수와 배포는 다음 구현 단계다."),
        h("완료를 판단하는 기준"),
        items("처음 넣는 실제 사진으로 분석과 검수 및 보고서 저장까지 이어지고, 실패나 보류도 기록된다.", "최종 평가 결과와 처리 시간 및 자원 사용량을 제시한다. 탐지 목표치는 첫 실제 검증 후 팀이 정한다.", "세 언어에서 검사 행동과 상태 의미가 같고 현지 용어 검수 기록이 있다.", "발표 장소에서 선택한 실행 방식이 동작하고, 실제 결과를 보여줄 대체 자료가 준비돼 있다."),
        h("참고 자료"),
        source("자료 1 KSDD2 공식 공개 데이터", "https://www.vicos.si/resources/kolektorsdd2/"),
        source("자료 2 DINOv3 공식 모델과 사용 안내", "https://github.com/facebookresearch/dinov3"),
    ]},
]


class Canvas:
    def __init__(self, width=1500, height=450):
        self.image = Image.new("RGB", (width, height), "white")
        self.draw = ImageDraw.Draw(self.image)
        self.width, self.height = width, height

    def text(self, xy, value, size=30, fill=INK, bold=False, anchor=None, font_path=None):
        font = ImageFont.truetype(font_path or (BOLD_FONT if bold else FONT), size)
        self.draw.text(xy, value, font=font, fill=fill, anchor=anchor, spacing=13)

    def box(self, x, y, width, height, title, body="", fill=PALE, title_size=34, body_size=27):
        self.draw.rounded_rectangle((x, y, x+width, y+height), radius=13, fill=fill, outline="#b8c8d3", width=2)
        self.text((x+width/2, y+34), title, title_size, bold=True, anchor="mm")
        if body:
            for i, line in enumerate(body.split("\n")):
                self.text((x+width/2, y+82+i*39), line, body_size, fill=MUTED, anchor="mm")

    def arrow(self, points, fill=BLUE, width=4):
        self.draw.line(points, fill=fill, width=width, joint="curve")
        a, b = points[-2], points[-1]
        theta = math.atan2(b[1]-a[1], b[0]-a[0])
        size = 13
        self.draw.polygon([b, (b[0]-size*math.cos(theta-.48), b[1]-size*math.sin(theta-.48)), (b[0]-size*math.cos(theta+.48), b[1]-size*math.sin(theta+.48))], fill=fill)

    def save(self, name):
        self.image.save(FIGURES / (name+".png"))


def chain(name, nodes, note, colors=None):
    c = Canvas(height=295)
    count = len(nodes)
    gap, margin = 36, 20
    w = (1500-2*margin-gap*(count-1))/count
    for i, (title, body) in enumerate(nodes):
        x = margin+i*(w+gap)
        c.box(x, 28, w, 162, title, body, fill=(colors or [PALE]*count)[i], title_size=31, body_size=27)
        if i < count-1: c.arrow([(x+w+6, 109), (x+w+gap-6, 109)])
    c.text((750, 247), note, size=28, anchor="mm")
    c.save(name)


def make_figures():
    FIGURES.mkdir(exist_ok=True)
    chain("service_flow", [("사진 등록", "사진과\n부품 정보"), ("AI 분석", "의심 부위와\n정상 참고"), ("검수자 확인", "유형과 상태\n메모 확인"), ("근거 검토", "원인 후보와\n확인 항목"), ("보고서 저장", "확인 내용과\n근거 보존")], "재촬영이나 추가 확인이 필요하면 해당 단계로 돌아간다", [GREEN,PALE,GREEN,PALE,GREEN])
    c=Canvas(height=420)
    c.text((26, 43), "검수자", 31, bold=True)
    c.text((26, 238), "시스템", 31, bold=True)
    xs=[190,455,720,985,1250]
    titles=["사진 등록","결과 확인","유형 확인","근거 검토","내용 확인"]
    bodies=["부품 정보 입력","원본과 비교","메모 작성","추가 확인","저장 선택"]
    systems=["검사 건 생성","AI 분석","판단 기록","자료 연결","보고서 저장"]
    system_outputs=["원본 보존","의심 부위","수정 이력","적용 근거","검사 이력"]
    for i,x in enumerate(xs):
        c.box(x,22,225,137,titles[i],bodies[i],fill=GREEN,title_size=28,body_size=25)
        c.box(x,217,225,137,systems[i],system_outputs[i],title_size=28,body_size=25)
        if i in [1,3]: c.arrow([(x+231,90),(xs[i+1]-7,90)])
        if i in [0,2]: c.arrow([(x+231,286),(xs[i+1]-7,286)])
        if i in [0,2,4]: c.arrow([(x+112,166),(x+112,207)],fill="#6b8394")
        else: c.arrow([(x+112,207),(x+112,166)],fill="#6b8394")
    c.text((750,392),"추가 확인이 필요한 검사 건은 보류하고 기록을 유지한다",27,anchor="mm")
    c.save("roles_flow")
    c=Canvas(height=695)
    c.draw.rounded_rectangle((20,15,1480,675),radius=12,outline="#aebcc8",width=3,fill="#fafbfd")
    c.text((48,43),"검사",36,bold=True)
    c.text((1070,43),"한국어",25)
    c.text((1180,43),"English",25,font_path=r"C:\Windows\Fonts\segoeui.ttf")
    c.text((1300,43),"Tiếng Việt",25,font_path=r"C:\Windows\Fonts\segoeui.ttf")
    c.draw.rectangle((42,98,1457,173),fill="#edf1f5")
    c.text((62,120),"사진 등록     부품     LOT     분석",30)
    for x,title,body in [(42,"원본","사진 확대와 비교"),(520,"의심 부위","표시 켜기와 끄기"),(998,"정상 참고","같은 품목의 참고 사진")]:
        c.box(x,202,458,183,title,body,title_size=33,body_size=29)
    c.box(42,412,900,93,"유형     정상  스크래치  찍힘  버  기타  미확인",fill=GREEN,title_size=28)
    c.box(973,412,483,93,"재촬영 또는 추가 확인",fill=AMBER,title_size=28)
    c.text((62,530),"메모     적용 근거     원인 후보 또는 미확정",28)
    c.draw.rounded_rectangle((1080,595,1435,652),radius=8,fill=BLUE)
    c.text((1258,624),"보고서 확인 후 저장",27,fill="white",bold=True,anchor="mm")
    c.text((62,618),"미확인은 추가 검토로 넘긴다",27)
    c.save("screen_layout")
    c=Canvas(height=545)
    positions=[(20,"검수 화면","사진과 부품 입력"),(400,"검사 처리","한 건의 상태 관리"),(780,"AI 분석","의심 부위 계산"),(1160,"기록과 보고서","확인 내용 보존")]
    for i,(x,t,b) in enumerate(positions):
        c.box(x,25,320,153,t,b,title_size=30,body_size=27)
        if i<3:
            c.arrow([(x+327,103),(x+373,103)])
            if i<2:c.arrow([(x+373,103),(x+327,103)])
    c.box(20,278,320,153,"업무 자료","검증된 사례와 기준",fill=GREEN,title_size=30)
    c.box(400,278,320,153,"근거 검토","공정에 맞는 자료 연결",fill=GREEN,title_size=30)
    c.box(780,278,320,153,"정상 기준","승인된 정상 사진 특징",fill=GREEN,title_size=30)
    c.arrow([(347,350),(393,350)])
    c.arrow([(560,271),(560,185)])
    c.arrow([(940,271),(940,185)])
    c.arrow([(560,438),(560,460),(1320,460),(1320,185)])
    c.text((750,491),"사용자는 검수 화면에서 작업하고 다른 구성 요소는 뒤에서 연결된다",27,anchor="mm")
    c.save("architecture")
    chain("data_flow", [("실제 사진 확보","출처와\n사용 조건"),("원본 검사","오류와 중복\n정상 여부"),("용도별 분리","정상 기준\n조정과 평가"),("정상 기준 준비","정상 사진의\n특징 저장"),("성능 확인","정상과 불량\n실패 사례")],"평가 정답은 결과를 확인하는 데 사용하고 검사 사진의 입력에 넣지 않는다")
    c=Canvas(height=460)
    c.text((24,45),"준비",30,bold=True)
    c.text((24,239),"검사",30,bold=True)
    c.box(155,20,320,145,"정상 사진","품목과 시야 확인",fill=GREEN,title_size=31)
    c.box(548,20,320,145,"DINOv3","이미지 특징 읽기",title_size=31)
    c.box(940,20,490,145,"정상 기준 저장","여러 정상 영역의 특징",fill=GREEN,title_size=31)
    c.box(155,216,320,145,"검사 사진","동일한 방식으로 처리",title_size=31)
    c.box(548,216,320,145,"DINOv3","이미지 특징 읽기",title_size=31)
    c.box(940,216,490,145,"정상 기준과 비교","원본 위에 의심 부위 표시",title_size=31)
    c.arrow([(482,92),(541,92)])
    c.arrow([(875,92),(933,92)])
    c.arrow([(482,289),(541,289)])
    c.arrow([(875,289),(933,289)])
    c.arrow([(1185,172),(1185,209)])
    c.text((750,417),"두 흐름에서 같은 고정 모델을 사용한다",28,anchor="mm")
    c.save("dino_flow")
    c=Canvas(height=350)
    c.box(20,20,280,153,"사람의 확인","유형과 공정 정보",fill=GREEN,title_size=31)
    c.box(350,20,310,153,"적용 자료 검색","작업 기준과 실제 사례",title_size=30,body_size=25)
    c.box(725,20,740,125,"근거가 적용됨","원인 후보와 다음 확인 항목",title_size=31)
    c.box(725,194,740,125,"자료 없음 또는 불일치","원인 미확정 유지",fill=AMBER,title_size=31)
    c.arrow([(307,97),(343,97)])
    c.arrow([(667,97),(718,83)])
    c.arrow([(667,127),(690,127),(690,255),(718,255)])
    c.text((337,264),"관찰 결과는 계속 보고서에 저장",26,anchor="mm")
    c.save("evidence_flow")
    chain("translation_flow", [("의미와 용어 정리","행동과 상태\n짧은 표현"),("세 언어 초안","한국어 영어\n베트남어"),("역할별 검수","언어 검수\n업무 검수"),("현지 확인","공장 용어와\n이해 여부"),("승인 문구 적용","문구 버전과\n검수 기록")],"문구를 수정하면 해당 검수로 돌아가 다시 확인한다")
    c=Canvas(height=405)
    nodes=[("업무 정리","검사 시나리오"),("자료 준비","실제 사진과 모델"),("AI 검증","결과와 성능 측정"),("업무 완성","새 사진과 보고서"),("언어 확정","검수 기록"),("배포 점검","실제 기기 실행"),("발표 준비","결과와 근거")]
    coords=[(20,20),(405,20),(790,20),(1175,20),(20,232),(535,232),(1050,232)]
    widths=[300]*4+[430]*3
    for i,((t,b),(x,y),w) in enumerate(zip(nodes,coords,widths)):
        c.box(x,y,w,132,t,b,title_size=30,body_size=26)
        if i in [0,1,2]:c.arrow([(x+w+7,y+68),(coords[i+1][0]-7,y+68)])
        if i in [4,5]:c.arrow([(x+w+7,y+68),(coords[i+1][0]-7,y+68)])
    c.arrow([(1325,160),(1325,191),(235,191),(235,224)])
    c.save("development_flow")


def word_font(run, size=None, bold=None):
    run.font.name="Malgun Gothic"
    run.font.color.rgb=RGBColor(0,0,0)
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"),"맑은 고딕")
    if size:run.font.size=Pt(size)
    if bold is not None:run.bold=bold


def hyperlink(paragraph, label, url):
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    relation=paragraph.part.relate_to(url,RT.HYPERLINK,is_external=True)
    tag=OxmlElement("w:hyperlink");tag.set(qn("r:id"),relation)
    run=OxmlElement("w:r");props=OxmlElement("w:rPr")
    fonts=OxmlElement("w:rFonts");fonts.set(qn("w:ascii"),"Malgun Gothic");fonts.set(qn("w:eastAsia"),"맑은 고딕");props.append(fonts)
    run.append(props);value=OxmlElement("w:t");value.text=label;run.append(value);tag.append(run);paragraph._p.append(tag)


def add_table(doc, block):
    tb=doc.add_table(rows=1,cols=len(block["headers"]))
    tb.autofit=False;tb.alignment=WD_TABLE_ALIGNMENT.CENTER
    for col,w in zip(tb.columns,block["widths"]):col.width=Cm(w)
    for i,value in enumerate(block["headers"]):tb.rows[0].cells[i].text=value
    for row in block["rows"]:
        cells=tb.add_row().cells
        for i,value in enumerate(row):cells[i].text=value
    borders=OxmlElement("w:tblBorders")
    for edge in ["top","left","bottom","right","insideH","insideV"]:
        el=OxmlElement("w:"+edge);el.set(qn("w:val"),"single");el.set(qn("w:sz"),"4");el.set(qn("w:color"),"D9D9D9");borders.append(el)
    tb._tbl.tblPr.append(borders)
    repeat=OxmlElement("w:tblHeader");tb.rows[0]._tr.get_or_add_trPr().append(repeat)
    for ri,row in enumerate(tb.rows):
        cant=OxmlElement("w:cantSplit");row._tr.get_or_add_trPr().append(cant)
        for ci,cell in enumerate(row.cells):
            cell.width=Cm(block["widths"][ci]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            props=cell._tc.get_or_add_tcPr();margins=OxmlElement("w:tcMar")
            for side in ["top","left","bottom","right"]:
                mar=OxmlElement("w:"+side);mar.set(qn("w:w"),"95");mar.set(qn("w:type"),"dxa");margins.append(mar)
            props.append(margins)
            if ri==0:
                shade=OxmlElement("w:shd");shade.set(qn("w:fill"),"E8EDF2");props.append(shade)
            for para in cell.paragraphs:
                para.paragraph_format.line_spacing=1.1;para.paragraph_format.space_after=Pt(2);para.paragraph_format.space_before=Pt(2)
                if ci==0:para.alignment=WD_ALIGN_PARAGRAPH.CENTER
                for run in para.runs:word_font(run,9.6,ri==0)
    gap=doc.add_paragraph();gap.paragraph_format.space_after=Pt(3);gap.paragraph_format.space_before=Pt(0);word_font(gap.add_run(""),2)


def build_docx():
    doc=Document()
    doc.core_properties.title=TITLE
    doc.core_properties.subject="검수자의 업무와 서비스 구조"
    doc.core_properties.author="Project team"
    doc.core_properties.keywords="inspection, planning, workflow"
    sec=doc.sections[0]
    sec.page_width,sec.page_height=Cm(21),Cm(29.7)
    sec.top_margin,sec.bottom_margin=Cm(1.65),Cm(1.6)
    sec.left_margin,sec.right_margin=Cm(2),Cm(2)
    for name in ["Normal","Title","Heading 1","Heading 2","Subtitle","Caption","List Bullet"]:
        style=doc.styles[name];style.font.name="Malgun Gothic";style.font.color.rgb=RGBColor(0,0,0)
        style._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"),"맑은 고딕")
    for style in doc.styles:
        pp=style._element.find(qn("w:pPr"))
        if pp is not None:
            for border in list(pp.findall(qn("w:pBdr"))):pp.remove(border)
    normal=doc.styles["Normal"]
    normal.font.size=Pt(10.6)
    normal.paragraph_format.line_spacing=1.18
    normal.paragraph_format.space_after=Pt(7)
    doc.styles["Title"].font.size=Pt(22)
    doc.styles["Title"].paragraph_format.space_after=Pt(10)
    doc.styles["Heading 1"].font.size=Pt(18)
    doc.styles["Heading 1"].paragraph_format.space_after=Pt(10)
    doc.styles["Heading 1"].paragraph_format.space_before=Pt(0)
    doc.styles["Heading 1"].paragraph_format.keep_with_next=True
    doc.styles["Heading 2"].font.size=Pt(12)
    doc.styles["Heading 2"].paragraph_format.space_before=Pt(11)
    doc.styles["Heading 2"].paragraph_format.space_after=Pt(5)
    doc.styles["Caption"].font.size=Pt(8.8)
    doc.styles["Caption"].paragraph_format.space_before=Pt(0)
    doc.styles["Caption"].paragraph_format.space_after=Pt(9)
    doc.styles["List Bullet"].paragraph_format.space_after=Pt(5)
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    word_font(footer.add_run("서비스 기획   2026 10 08   "),8)
    field=OxmlElement("w:fldSimple");field.set(qn("w:instr"),"PAGE");footer._p.append(field)
    for i,section in enumerate(SECTIONS):
        if i==0:
            doc.add_paragraph(TITLE,"Title")
            intro=doc.add_paragraph("검수자의 업무와 서비스 구조")
            word_font(intro.runs[0],12)
            date=doc.add_paragraph("2026년 10월 8일")
            word_font(date.runs[0],9)
        heading=doc.add_paragraph(section["title"],"Heading 1")
        if i:heading.paragraph_format.page_break_before=True
        lead=doc.add_paragraph(section["lead"])
        for run in lead.runs:word_font(run,bold=True)
        for block in section["blocks"]:
            kind=block["kind"]
            if kind=="p":doc.add_paragraph(block["text"])
            elif kind=="h":doc.add_paragraph(block["text"],"Heading 2")
            elif kind=="list":
                for value in block["items"]:doc.add_paragraph(value,"List Bullet")
            elif kind=="table":add_table(doc,block)
            elif kind=="figure":
                para=doc.add_paragraph();para.paragraph_format.space_before=Pt(3);para.paragraph_format.space_after=Pt(3)
                para.paragraph_format.keep_with_next=True
                run=para.add_run();run.add_picture(str(FIGURES/(block["name"]+".png")),width=Cm(17))
                # Description travels with the diagram for screen readers.
                for pr in run._element.xpath('.//wp:docPr'):pr.set("descr",block["caption"])
                doc.add_paragraph(block["caption"],"Caption")
            elif kind=="source":
                para=doc.add_paragraph();para.paragraph_format.space_after=Pt(3);hyperlink(para,block["label"],block["url"])
    output=ROOT/(STEM+".docx")
    doc.save(output)
    return output


HTML_STYLE = """
:root{color-scheme:light;--ink:#15232f;--muted:#526171;--accent:#225c84;--line:#d9e2e9}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:35px}
body{margin:0;color:var(--ink);background:#f5f7fa;font:17px/1.8 'Malgun Gothic',system-ui,sans-serif}
.wrap{display:grid;grid-template-columns:255px minmax(0,1000px);max-width:1360px;margin:auto;gap:36px;padding:36px 24px}
nav{position:sticky;top:30px;align-self:start}nav .label{font-size:13px;color:var(--muted);margin-bottom:12px}
nav a{display:block;padding:8px 12px;text-decoration:none;color:var(--ink);font-size:14px;border-radius:5px;line-height:1.6}
nav a:hover,nav a.active{background:#e2ecf3;color:#164d72}main{min-width:0}
header,section{background:#fff;padding:36px 44px;margin-bottom:24px;border:1px solid var(--line);border-radius:8px}
header{padding-bottom:30px}h1,h2,h3{color:#000;line-height:1.4;word-break:keep-all}h1{font-size:31px;margin:0 0 16px}
h2{font-size:27px;margin:0 0 13px}h3{font-size:20px;margin:25px 0 10px}p{margin:13px 0}
.lead{font-weight:700;font-size:18px;line-height:1.7}.date,.caption{font-size:13px;color:var(--muted)}
img{display:block;width:100%;height:auto}figure{margin:24px 0 19px}figcaption{margin-top:8px}
li{margin:9px 0}ul{padding-left:24px}.table-scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.65;margin:20px 0;table-layout:fixed}
th,td{border:1px solid #d9d9d9;padding:12px 13px;text-align:left;vertical-align:middle;overflow-wrap:anywhere}th{background:#e8edf2;color:#000}
td:first-child{font-weight:600}a{color:#205c83}.actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:20px}
.actions a,.actions button{font:inherit;font-size:14px;background:#edf3f8;border:1px solid #cad9e5;padding:9px 14px;border-radius:5px;color:#174d72;text-decoration:none;cursor:pointer}
.overview{font-size:19px;font-weight:600;color:#174d72}.footer{padding:8px 2px 35px;font-size:13px;color:var(--muted)}
@media(max-width:1050px){.wrap{display:block;max-width:900px}nav{position:static;display:flex;gap:4px;flex-wrap:wrap;margin-bottom:20px}nav .label{width:100%}nav a{font-size:13px}header,section{padding:25px}h1{font-size:27px}h2{font-size:24px}}
@media(max-width:650px){body{font-size:16px}.wrap{padding:18px 10px}header,section{padding:22px 17px}.table-scroll table{min-width:650px}.actions{gap:7px}h1{font-size:25px}}
@media print{body{background:white;font-size:11pt}.wrap{display:block;padding:0;max-width:none}nav,.actions{display:none}header,section{border:0;border-radius:0;margin:0;padding:0}section{break-before:page}section:first-of-type{break-before:auto}header{margin-bottom:24px}h1{font-size:20pt}h2{font-size:17pt}h3{font-size:12pt}figure,table{break-inside:avoid}table{font-size:9pt}.footer{display:none}}
"""


def build_html():
    e=html.escape
    parts=['<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',f'<title>{e(TITLE)}</title><style>{HTML_STYLE}</style></head><body><div class="wrap"><nav aria-label="기획서 목차"><div class="label">서비스 기획</div>']
    for i,section in enumerate(SECTIONS):parts.append(f'<a href="#s{i+1}">{e(section["title"])}</a>')
    parts.append(f'</nav><main><header><h1>{e(TITLE)}</h1><p>검수자의 업무와 서비스 구조</p><p class="date">2026년 10월 8일</p><p class="overview">사진 등록 → AI 분석 → 검수자 확인 → 근거 검토 → 보고서 저장</p><div class="actions"><a href="{STEM}.docx">Word 기획서</a><a href="../docs/주제1_개발명세서_20261008.html">개발 세부 문서</a><button onclick="window.print()">인쇄</button></div></header>')
    for i,section in enumerate(SECTIONS):
        parts.append(f'<section id="s{i+1}"><h2>{e(section["title"])}</h2><p class="lead">{e(section["lead"])}</p>')
        for block in section["blocks"]:
            kind=block["kind"]
            if kind=="p":parts.append('<p>'+e(block["text"])+"</p>")
            elif kind=="h":parts.append('<h3>'+e(block["text"])+"</h3>")
            elif kind=="list":parts.append('<ul>'+''.join('<li>'+e(t)+'</li>' for t in block["items"])+"</ul>")
            elif kind=="figure":
                data=base64.b64encode((FIGURES/(block["name"]+".png")).read_bytes()).decode()
                parts.append(f'<figure><img src="data:image/png;base64,{data}" alt="{e(block["caption"],quote=True)}"><figcaption class="caption">{e(block["caption"])}</figcaption></figure>')
            elif kind=="table":
                cols=''.join(f'<col style="width:{w/17*100:.2f}%">' for w in block["widths"])
                parts.append('<div class="table-scroll"><table><colgroup>'+cols+'</colgroup><thead><tr>'+''.join('<th scope="col">'+e(t)+'</th>' for t in block["headers"])+"</tr></thead><tbody>"+''.join('<tr>'+''.join('<td>'+e(t)+'</td>' for t in row)+'</tr>' for row in block["rows"])+"</tbody></table></div>")
            elif kind=="source":parts.append(f'<p class="caption"><a href="{e(block["url"],quote=True)}">{e(block["label"])}</a></p>')
        parts.append('</section>')
    parts.append('<div class="footer">서비스 구조와 화면은 목표 흐름을 설명하는 구성안입니다.</div></main></div>')
    # No network resources or analytics are required to read this artifact offline.
    parts.append("<script>const links=[...document.querySelectorAll('nav a')];const io=new IntersectionObserver(es=>{for(const e of es){if(e.isIntersecting){for(const a of links)a.classList.toggle('active',a.hash==='#'+e.target.id)}}},{rootMargin:'-10% 0px -70% 0px'});document.querySelectorAll('section').forEach(s=>io.observe(s));</script></body></html>")
    out=ROOT/(STEM+".html")
    out.write_text(''.join(parts),encoding="utf-8")
    return out


if __name__=="__main__":
    make_figures()
    outputs=[build_docx(),build_html()]
    (ROOT/"plan_content.json").write_text(json.dumps(SECTIONS,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"outputs":[str(v) for v in outputs],"sections":len(SECTIONS),"figures":len(list(FIGURES.glob('*.png')))},ensure_ascii=False))
