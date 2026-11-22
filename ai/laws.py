"""업종별 관련 법령을 설정 파일에서 읽는다. (② AI·배포)

설정/법령.json은 ① PM의 법령 표를 옮긴 파일이라 여기서는 읽기만 한다.
2단계 법령 안내 화면이 쓰고, 나중에 체크리스트·위험 평가의 "근거" 칸도 여기서 고른다.
"""

import json
import re
from pathlib import Path

from ai.common import PROJECT_ROOT

LAWS_PATH = PROJECT_ROOT / "설정" / "법령.json"


def load_laws(path: Path = LAWS_PATH) -> dict:
    """법령 설정 파일 전체를 읽는다."""
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data.get("공통"), list) or not isinstance(data.get("업종별"), dict):
        raise ValueError("법령.json에 '공통' 목록이나 '업종별' 묶음이 없어요.")
    return data


def article_label(row: dict) -> str:
    """'산업안전보건기준에 관한 규칙 제42조(추락의 방지)' 모양의 한 줄 이름"""
    title = f"({row['조항제목']})" if row.get("조항제목") else ""
    return f"{row['법령']} {row['조항']}{title}"


def _keywords(main_tasks: list[str]) -> set[str]:
    """주요 작업에서 두 글자 이상 낱말만 뽑는다 (예: '지게차 하역' → 지게차, 하역)"""
    words = set()
    for task in main_tasks:
        for w in re.split(r"[\s,·/()]+", str(task)):
            if len(w) >= 2:
                words.add(w)
    return words


def laws_for(industry: str, main_tasks: list[str], data: dict | None = None) -> list[dict]:
    """업종의 법령 목록. 입력한 주요 작업과 낱말이 겹치는 줄을 앞으로 보내고 '관련'을 표시한다."""
    data = data or load_laws()
    rows = data["업종별"].get(industry, [])
    words = _keywords(main_tasks)
    result = []
    for row in rows:
        text = f"{row.get('주요작업', '')} {row.get('사진판단포인트', '')}"
        related = any(w in text for w in words)
        result.append({**row, "관련": related})
    result.sort(key=lambda r: not r["관련"])  # 관련 있는 줄을 위로 (나머지 순서는 그대로)
    return result


def basis_candidates(industry: str | None, laws: dict | None = None) -> list[dict]:
    """근거 후보 = 그 업종의 조항 + 모든 업종 공통 조항. 목록 순서(1부터)가 AI가 고를 번호다.
    업종을 모르면(None) 모든 업종의 조항을 겹치지 않게 넣는다."""
    laws = laws or load_laws()
    if industry:
        rows = laws["업종별"].get(industry, [])
    else:
        rows = [row for group in laws["업종별"].values() for row in group]
    candidates, seen = [], set()
    for row in rows:
        label = article_label(row)
        if label in seen:
            continue
        seen.add(label)
        candidates.append({"조항": label, "확인할것": f"{row.get('주요작업', '')}: {row.get('사진판단포인트', '')}", "구분": "업종"})
    for row in laws["공통"]:
        label = article_label(row)
        if label not in seen:
            seen.add(label)
            candidates.append({"조항": label, "확인할것": row.get("내용", ""), "구분": "공통"})
    return candidates


def candidates_text(candidates: list[dict]) -> str:
    """AI에게 보여줄 근거 후보 목록 글"""
    return "\n".join(
        f"{no}. [{c['구분']}] {c['조항']} - {c['확인할것']}" for no, c in enumerate(candidates, start=1)
    )


def pick_basis(candidates: list[dict], number) -> str:
    """AI가 고른 번호의 조항 이름. 0·없는 번호·숫자가 아닌 값이면 빈칸."""
    try:
        number = int(number)
    except (TypeError, ValueError):
        return ""
    return candidates[number - 1]["조항"] if 1 <= number <= len(candidates) else ""


# ---------------- 근로자 수별 의무·과태료 안내 (이슈 #52, 문구는 ① PM 확인, 근거 #7) ----------------

DUTY_ALL = "위험성평가는 근로자 수와 관계없이 모든 사업주가 해야 하는 의무예요. (산업안전보건법 제36조)"
DUTY_CONSTRUCTION = "건설업은 공사금액 50억 원 이상이면 2027년 1월 1일부터 과태료가 부과돼요."


def duty_notice(worker_count, industry: str | None) -> list[str]:
    """근로자 수·업종에 맞는 위험성평가 의무 안내 문구 (과태료 금액은 쓰지 않음, 시행령 확정 전)."""
    lines = [DUTY_ALL]
    try:
        n = int(worker_count)
    except (TypeError, ValueError):
        n = 0
    if n >= 50:
        lines.append("2027년 1월 1일부터 위험성평가를 하지 않으면 과태료가 부과돼요.")
    elif n >= 5:
        lines.append("2028년 1월 1일부터 과태료가 부과돼요. 중대재해처벌법도 적용되는 규모예요.")
    elif n >= 1:
        lines.append("작은 사업장도 위험성평가는 의무예요. 과태료는 2028년 1월 1일부터 적용돼요.")
    if industry == "건설업":
        lines.append(DUTY_CONSTRUCTION)
    return lines
