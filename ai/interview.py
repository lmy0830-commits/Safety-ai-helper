"""근로자 청취(면담 기록) 정리 (#53, ② AI·배포)

1단계 화면에서 받은 청취 기록을 다듬고, 5단계 AI에게 보낼 글과 엑셀 '근로자 청취' 시트에 쓴다.
저장 형식 (보드 11/20 약속, 보고서 양식 v3 '근로자 청취' 시트 칸과 같음):
    st.session_state["청취"] = [
        {"기록번호": "청취-01", "직군": "하역 담당", "면담일": "2026-11-18",
         "경험담": "...", "근로자 의견": "...", "평가자 의견": "...", "아차사고": "예"},
    ]

지침(고용노동부고시 제2026-73호) 제10조③: 아차사고(다칠 뻔한 일)는 반드시 평가에 넣는다.
→ 5단계에서 AI가 빠뜨리면 프로그램이 한 줄을 넣고 '확인 필요'로 표시한다 (near_miss_rows).
이름·병명·치료 내용은 받지 않는다 (화면 안내). 서명은 종이 면담 기록지에서만 받는다.
"""

from datetime import date, datetime

FIELDS = ["기록번호", "직군", "면담일", "경험담", "근로자 의견", "평가자 의견", "아차사고"]
TEXT_FIELDS = ["직군", "경험담", "근로자 의견", "평가자 의견"]
YES, NO = "예", "아니오"
FOUND_BY = "청취·아차사고"


def _text(value) -> str:
    if value is None:
        return ""
    try:  # pandas 빈칸(NaN)
        if value != value:
            return ""
    except TypeError:
        pass
    return str(value).strip()


def _day(value) -> str:
    """면담일을 'YYYY-MM-DD' 글자로 (빈칸이면 '')"""
    if isinstance(value, (date, datetime)):
        try:
            return value.strftime("%Y-%m-%d")
        except ValueError:  # pandas 빈 날짜(NaT)
            return ""
    text = _text(value)
    return text[:10] if text and text.lower() not in ("nat", "none") else ""


def clean(rows) -> list[dict]:
    """빈 줄은 빼고, 기록번호가 없으면 '청취-01'처럼 붙이고, 아차사고는 예/아니오로 맞춘다."""
    out = []
    for row in rows or []:
        record = {
            "기록번호": _text(row.get("기록번호")),
            "직군": _text(row.get("직군")),
            "면담일": _day(row.get("면담일")),
            "경험담": _text(row.get("경험담")),
            "근로자 의견": _text(row.get("근로자 의견")),
            "평가자 의견": _text(row.get("평가자 의견")),
            "아차사고": YES if _text(row.get("아차사고")) == YES or row.get("아차사고") is True else NO,
        }
        if not any(record[f] for f in TEXT_FIELDS):
            continue  # 내용이 없는 줄
        out.append(record)
    used = {r["기록번호"] for r in out if r["기록번호"]}
    n = 1
    for record in out:
        if not record["기록번호"]:
            while f"청취-{n:02d}" in used:
                n += 1
            record["기록번호"] = f"청취-{n:02d}"
            used.add(record["기록번호"])
    return out


def for_ai(records: list[dict]) -> str:
    """5단계 AI에게 보낼 [근로자 청취] 글"""
    lines = []
    for r in records:
        mark = " [아차사고]" if r["아차사고"] == YES else ""
        parts = [f"경험담: {r['경험담']}"] if r["경험담"] else []
        if r["근로자 의견"]:
            parts.append(f"근로자 의견: {r['근로자 의견']}")
        if r["평가자 의견"]:
            parts.append(f"평가자 의견: {r['평가자 의견']}")
        job = f" ({r['직군']})" if r["직군"] else ""
        lines.append(f"{r['기록번호']}{job}{mark} " + " / ".join(parts))
    return "\n".join(lines)


def near_miss_rows(rows: list[dict], records: list[dict]) -> list[dict]:
    """아차사고 '예'인데 평가표에 연결된 줄이 없는 청취 기록 → 프로그램이 넣을 줄 (판정은 높음 + 확인 필요)."""
    linked = {r.get("청취 기록번호") for r in rows}
    added = []
    for record in records:
        if record["아차사고"] != YES or record["기록번호"] in linked:
            continue
        added.append({
            "작업": record["직군"] or "청취 내용",
            "찾은 경로": FOUND_BY,
            "재해유형": "기타",
            "내용": record["경험담"] or record["근로자 의견"],
            "근거": "",
            "현재 안전조치": "",
            "안전조치 상태": "없음",
            "다치면": "휴업",
            "판단 이유": "아차사고 청취 내용이라 반드시 평가해야 해요 (지침 제10조). AI가 평가표에 넣지 않아 프로그램이 넣었어요. 재해유형·판정을 확인해 고쳐 주세요.",
            "개선가이드": record["근로자 의견"] or record["평가자 의견"] or "현장 확인 후 대책을 정해 주세요.",
            "대책 유형": "관리적",
            "잠정 조치": "",
            "개선 후 안전조치 상태": "잘 되어 있음",
            "관련체크리스트_id": [],
            "확인 필요": True,
            "확인 질문": f"{record['기록번호']} 아차사고(\"{(record['경험담'] or '')[:30]}\")를 막는 안전조치가 지금 있나요?",
            "확인 위치": "",
            "현장 확인 답": "",
            "청취 기록번호": record["기록번호"],
        })
    return added


def linked_numbers(rows: list[dict], record_no: str) -> str:
    """엑셀 '평가표 반영 번호' 칸: 이 청취 기록과 연결된 평가표 번호들"""
    return ", ".join(str(r["번호"]) for r in rows if r.get("청취 기록번호") == record_no)
