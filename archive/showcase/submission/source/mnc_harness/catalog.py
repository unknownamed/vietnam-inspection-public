"""Operator terminology; these choices do not certify product coverage."""

DEFECT_TYPES = [
    {"id": "scratch", "labels": {"ko": "스크래치", "vi": "Vết xước"}},
    {"id": "dent", "labels": {"ko": "찍힘", "vi": "Vết lõm"}},
    {"id": "burr", "labels": {"ko": "버", "vi": "Ba via"}},
    {"id": "contamination", "labels": {"ko": "이물·오염", "vi": "Dị vật · Bẩn bề mặt"}},
    {"id": "crack", "labels": {"ko": "균열", "vi": "Vết nứt"}},
    {"id": "missing", "labels": {"ko": "누락", "vi": "Thiếu chi tiết"}},
    {"id": "deformation", "labels": {"ko": "변형", "vi": "Biến dạng"}},
    {"id": "other", "labels": {"ko": "기타", "vi": "Khác"}},
]

PRODUCT_FAMILIES = [
    {"id": "unspecified", "labels": {"ko": "미지정", "vi": "Chưa xác định"}},
    {"id": "bracket", "labels": {"ko": "브래킷", "vi": "Giá đỡ"}},
    {"id": "housing", "labels": {"ko": "하우징", "vi": "Vỏ chi tiết"}},
    {"id": "cover", "labels": {"ko": "커버", "vi": "Nắp"}},
    {"id": "frame", "labels": {"ko": "프레임", "vi": "Khung"}},
    {"id": "other", "labels": {"ko": "기타", "vi": "Khác"}},
]


MATERIALS = [
    {"id": "unspecified", "labels": {"ko": "미지정", "vi": "Chưa xác định"}},
    {"id": "mild_steel_sheet", "labels": {"ko": "연강 판재", "vi": "Tấm thép cacbon thấp"}},
    {"id": "ahss_sheet", "labels": {"ko": "고장력 강판 (AHSS)", "vi": "Tấm thép cường độ cao (AHSS)"}},
    {"id": "metal_weldment", "labels": {"ko": "금속 용접 구조물", "vi": "Kết cấu kim loại hàn"}},
]

PROCESSES = [
    {"id": "unspecified", "labels": {"ko": "미지정", "vi": "Chưa xác định"}},
    {"id": "cold_stamping", "labels": {"ko": "냉간 프레스 성형", "vi": "Dập nguội"}},
    {"id": "mechanical_shearing", "labels": {"ko": "기계 전단", "vi": "Cắt bằng máy"}},
    {"id": "blanking", "labels": {"ko": "블랭킹", "vi": "Dập cắt phôi"}},
    {"id": "punching", "labels": {"ko": "펀칭", "vi": "Đột lỗ"}},
    {"id": "weld_preparation", "labels": {"ko": "용접 전처리", "vi": "Chuẩn bị trước hàn"}},
    {"id": "machining", "labels": {"ko": "절삭 가공", "vi": "Gia công cắt gọt"}},
    {"id": "die_casting", "labels": {"ko": "다이캐스팅", "vi": "Đúc áp lực"}},
    {"id": "other", "labels": {"ko": "기타", "vi": "Khác"}},
]


def terminology_label(items: list[dict], key: str, language: str) -> str:
    return next((item["labels"][language] for item in items if item["id"] == key), key)


def defect_label(key: str, language: str) -> str:
    return next((item["labels"][language] for item in DEFECT_TYPES if item["id"] == key), key)


def family_label(key: str, language: str) -> str:
    return next((item["labels"][language] for item in PRODUCT_FAMILIES if item["id"] == key), key)
