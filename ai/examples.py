"""예시로 체험하기 (② AI·배포)

AI를 부르지 않고 미리 만든 예시 결과(ai/예시/체험예시.json)를 보여준다.
AI 한도를 아끼고, 한도에 걸렸을 때도 결과 화면을 볼 수 있게 한다.
가상의 제조업 사업장 예시이고 실제 회사 자료가 아니다.
판정·허용 여부·개선 후 위험성은 불러올 때 판정표(ai/judgment.py)로 다시 계산한다 (표가 바뀌어도 맞게).
"""

import copy
import json

from ai import judgment as J
from ai.common import PROJECT_ROOT

EXAMPLE_PATH = PROJECT_ROOT / "ai" / "예시" / "체험예시.json"


def load_example() -> dict:
    """{"사업장", "작업상황", "체크리스트", "위험평가"} 를 돌려준다. 매번 새 복사본."""
    data = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
    rows = data["위험평가"]["위험요인"]
    for row in rows:
        # #58 칸이 없는 예전 예시 파일도 쓸 수 있게 빈 값을 채운다
        row.setdefault("관련체크리스트_id", [])
        row.setdefault("확인 필요", False)
        for field in ("확인 질문", "확인 위치", "현장 확인 답", "청취 기록번호"):
            row.setdefault(field, "")
        level = J.judge(row["안전조치 상태"], row["다치면"])
        row["판정"] = level
        row["AI 원안 위험성"] = level
        row["허용 여부"] = J.allowance_for(level)
        row["개선 후 위험성"] = J.judge(row["개선 후 안전조치 상태"], row["다치면"])
    rows.sort(key=lambda r: J.LEVELS.index(r["판정"]))
    for number, row in enumerate(rows, start=1):
        row["번호"] = number
    return copy.deepcopy(data)
