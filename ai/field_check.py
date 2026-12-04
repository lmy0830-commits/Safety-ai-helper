"""4단계 점검 결과 → 5단계 연결, "현장에서 확인해 주세요" 목록 (#58, ② AI·배포)

#58 결정 (① PM, 11/22, B안): 안전조치가 있는지는 아래 순서로 확인한다.
  ① 4단계 체크리스트 점검 결과 (사람이 현장에서 표시): 적합 → "잘 되어 있음", 부적합 → "불충분"
  ② 사진이나 글에서 보이는 안전조치: 지금처럼 AI가 판단
  ③ ①②로 확인이 안 되는 사망·중상 위험: 상을 유지하고 "확인 필요" → "현장에서 확인해 주세요" 목록
     답: 있음 → "잘 되어 있음"으로 다시 판정 / 없음 → 상 유지 / 모름·답 안 함 → 상 + 확인 필요 유지
  가벼운 부상 위험은 목록에 넣지 않는다.

체크리스트 항목 연결 (11/25 결정):
  번호는 3단계에서 항목을 지우면 바뀌고, 항목 글은 고치면 바뀐다.
  그래서 항목마다 화면에 안 보이는 고유번호("id")를 한 번 붙이고 바꾸지 않는다.
  5단계 위험요인은 이 고유번호로 체크리스트 항목을 가리키고("관련체크리스트_id"),
  화면·엑셀에 보여줄 때는 지금 번호로 다시 맞춘다("관련체크리스트").

5단계 화면을 열 때마다 AI 결과(원본)에 지금의 4단계 결과와 현장 확인 답을 다시 적용한다.
그래서 5단계를 한 뒤 4단계 점검을 바꾸고 돌아와도, AI를 다시 부르지 않고 판정이 바뀐다.
"""

import copy
import uuid

from ai import judgment as J

PASS, FAIL = "적합", "부적합"
ANSWERS = ["있음", "없음", "모름"]  # 현장 확인 답
CHECK_SEVERITIES = ["사망·장애", "휴업"]  # 현장 확인 목록에 넣는 다치면 (가벼운 부상은 안 넣음)


def ensure_ids(checklist: list | None) -> None:
    """고유번호가 없는 항목에만 붙인다 (이미 있으면 그대로). 체크리스트를 그 자리에서 고친다.
    3단계에서 새로 만들 때, 그리고 5단계에서 읽을 때 부른다 (3단계 편집에서 더한 항목도 받게)."""
    for item in checklist or []:
        if not item.get("id"):
            item["id"] = uuid.uuid4().hex[:8]


def checklist_for_ai(checklist: list | None) -> str:
    """AI에게 보낼 4단계 점검 결과. 번호는 지금 번호, 결과가 없으면 "점검 안 함"."""
    lines = []
    for item in checklist or []:
        result = item.get("결과") or "점검 안 함"
        memo = str(item.get("메모") or "").strip()
        line = f"{item['번호']}. [{result}] {item['항목']}"
        if memo:
            line += f" (메모: {memo})"
        lines.append(line)
    return "\n".join(lines)


def ids_for_numbers(checklist: list | None, numbers) -> list[str]:
    """AI가 고른 체크리스트 번호를 고유번호로 바꾼다. 없는 번호는 버린다."""
    by_number = {int(item["번호"]): item.get("id") for item in checklist or []}
    ids = []
    for n in numbers or []:
        try:
            item_id = by_number.get(int(n))
        except (TypeError, ValueError):
            continue
        if item_id and item_id not in ids:
            ids.append(item_id)
    return ids


def needs_check(state: str, severity: str, flagged: bool) -> bool:
    """현장 확인 목록에 넣을 위험인지: AI가 '확인할 수 없음'이라고 했고, 안전조치 없음, 사망·중상."""
    return bool(flagged) and state == "없음" and severity in CHECK_SEVERITIES


def resolve(rows: list[dict], checklist: list | None, answers: dict | None, strict: bool = False) -> list[dict]:
    """AI 결과(원본)에 4단계 결과와 현장 확인 답을 적용한 새 목록을 돌려준다. 원본은 그대로 둔다.
    answers: {위험요인 번호: "있음"/"없음"/"모름"}
    strict: 1단계에서 엄격 기준을 켰으면 True (ai/judgment.py의 STRICT_MATRIX)
    판단 이유 뒤에 무엇으로 정했는지 붙인다 (엑셀 양식은 그대로, #59와 같은 방식)."""
    by_id = {item.get("id"): item for item in checklist or [] if item.get("id")}
    answers = answers or {}
    out = []
    for original in rows:
        row = copy.deepcopy(original)
        linked = [by_id[i] for i in row.get("관련체크리스트_id", []) if i in by_id]
        row["관련체크리스트"] = [int(item["번호"]) for item in linked]
        checked = [item for item in linked if item.get("결과") in (PASS, FAIL)]
        notes = []
        row["현장 확인 답"] = ""
        row["현장 확인 대상"] = False  # 화면 목록용 (보고서에는 안 넘김)

        if checked:
            # ① 4단계 점검 결과가 가장 먼저 (하나라도 부적합이면 불충분)
            failed = [item for item in checked if item["결과"] == FAIL]
            row["안전조치 상태"] = "불충분" if failed else "잘 되어 있음"
            row["확인 필요"] = False
            summary = ", ".join(f"{item['번호']}번 {item['결과']}" for item in checked)
            notes.append(f"4단계 점검: {summary}")
        elif row.get("확인 필요"):
            # ③ 확인이 안 된 사망·중상 위험: 현장 확인 답으로 다시 판정
            row["현장 확인 대상"] = True
            answer = answers.get(row["번호"]) or answers.get(str(row["번호"])) or ""
            row["현장 확인 답"] = answer
            if answer == "있음":
                row["안전조치 상태"] = "잘 되어 있음"
                row["확인 필요"] = False
                notes.append("현장 확인: 안전조치 있음")
            elif answer == "없음":
                row["안전조치 상태"] = "없음"
                row["확인 필요"] = False
                notes.append("현장 확인: 안전조치 없음")
            else:
                notes.append("확인 필요: 사진·글로 안전조치를 확인하지 못했어요")
        if notes:
            row["판단 이유"] = f"{row['판단 이유']} ({'; '.join(notes)})"

        level = J.judge(row["안전조치 상태"], row["다치면"], strict)
        row["판정"] = level
        row["허용 여부"] = J.allowance_for(level)
        row["개선 후 위험성"] = J.judge(row["개선 후 안전조치 상태"], row["다치면"], strict)
        # 4단계 결과·현장 확인 답은 사람이 확인한 것이라, '판정 고치기' 전 기준값으로 삼는다
        row["AI 원안 위험성"] = level
        out.append(row)
    return out

