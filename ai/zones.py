"""5단계 '구역별로 이어서 평가하기' (12/1 결정 C안 + 사진 여러 장 나눠 보내기 B안, ② AI·배포)

사진은 AI 한 번에 4장까지만 보낸다. 더 많으면 4장씩 나눠 여러 번 부르고, 결과를 한 표로 모은다.
'이어서 평가하기'는 지금 표를 지우지 않고 새 위험요인을 뒤에 붙인다.
이미 있는 줄의 번호는 바꾸지 않는다 (현장 확인 답·판정 고친 값이 번호로 저장돼 있어서).
"""

import re

PER_CALL = 4     # AI 한 번에 보내는 사진 수
MAX_UPLOAD = 20  # 한 번에 올릴 수 있는 사진 수 (PM 요청: 최소 20장)


def batches(items: list, size: int = PER_CALL) -> list[list]:
    """4장씩 나눈다. 사진이 없으면 빈 묶음 하나 (글만으로 한 번 부름)."""
    if not items:
        return [[]]
    return [items[i:i + size] for i in range(0, len(items), size)]


def calls_needed(photo_count: int) -> int:
    return len(batches([None] * photo_count))


def tag_zone(task: str, zone: str) -> str:
    """작업 이름 앞에 [구역]을 붙인다 (보고서에서도 어느 구역인지 보이게). 이미 붙어 있으면 그대로."""
    zone = (zone or "").strip()
    task = (task or "").strip()
    if not zone or task.startswith(f"[{zone}]"):
        return task
    return f"[{zone}] {task}" if task else f"[{zone}]"


def _norm(text) -> str:
    return re.sub(r"[\s.,·()~\-]+", "", str(text or ""))


def risk_key(row: dict) -> tuple:
    """같은 위험인지 볼 때 쓰는 값: 구역 + 재해유형 + 내용(띄어쓰기·문장부호 빼고)"""
    return (str(row.get("구역") or ""), str(row.get("재해유형") or ""), _norm(row.get("내용")))


def merge(existing: list[dict], new: list[dict]) -> tuple[list[dict], int, int]:
    """이미 있는 줄 뒤에 새 줄을 붙인다. 같은 위험은 한 번만. 새 줄 번호는 이어서 매긴다.
    돌려주는 값: (합친 줄, 더한 개수, 같아서 뺀 개수)"""
    seen = {risk_key(r) for r in existing}
    next_no = max((int(r.get("번호") or 0) for r in existing), default=0) + 1
    combined = [dict(r) for r in existing]
    added = skipped = 0
    for row in new:
        key = risk_key(row)
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        row = dict(row)
        row["번호"] = next_no
        next_no += 1
        combined.append(row)
        added += 1
    return combined, added, skipped


def photo_number(value, offset: int, count: int) -> int:
    """AI가 준 사진 번호(이번 묶음 안에서 1부터)를 전체 사진 번호로. 맞지 않으면 0(사진 없음)."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return 0
    return offset + n if 1 <= n <= count else 0
