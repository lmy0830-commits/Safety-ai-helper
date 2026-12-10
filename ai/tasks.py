"""1단계 '작업 고르기 + 자세히 적기' (12/1 결정, ② AI·배포)

업종별 자주 하는 작업 버튼 목록을 읽고, 작업마다 적은 내용(하는 일·설비·장비·물질)을 정리한다.
사업장 정보에는 두 가지로 담는다:
    "주요작업": ["지게차 운반·하역", ...]            작업 이름만 (2단계 법령 찾기, 화면 표시용. 예전과 같은 모양)
    "작업상세": [{"작업", "하는 일", "설비·장비", "물질", "직접"}]   자세히 적은 내용 (3·5단계 AI에 보냄)
"""

import json
from pathlib import Path

OPTIONS_PATH = Path(__file__).resolve().parent.parent / "설정" / "업종별작업.json"

NAME = "작업"
DETAIL_FIELDS = ["하는 일", "설비·장비", "물질"]
LABELS = {"하는 일": "무슨 일을 하나요?", "설비·장비": "쓰는 설비·장비", "물질": "쓰는 물질"}
DEFAULT_HINTS = {
    "하는 일": "예: 언제, 어디서, 무엇을 하는지 한 줄로",
    "설비·장비": "예: 지게차, 사다리, 절단기",
    "물질": "예: 페인트, 세척제, 가스, 기름",
}
MAX_TASKS = 15


def load_options(path: Path = OPTIONS_PATH) -> dict:
    """{업종: [{"작업", "하는 일"(예시), "설비·장비"(예시)}]}. 파일이 없거나 깨져 있으면 빈 목록(직접 적기만)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        by_industry = data["업종별"]
        return {
            industry: [o for o in options if isinstance(o, dict) and str(o.get(NAME, "")).strip()]
            for industry, options in by_industry.items()
            if isinstance(options, list)
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def option_names(options: dict, industry: str) -> list[str]:
    return [str(o[NAME]).strip() for o in options.get(industry, [])]


def hints_for(options: dict, industry: str, name: str) -> dict:
    """칸이 비었을 때 흐리게 보여줄 예시. 목록에 있는 작업이면 그 작업 예시, 아니면 기본 예시."""
    for o in options.get(industry, []):
        if str(o.get(NAME, "")).strip() == name:
            return {f: str(o.get(f) or DEFAULT_HINTS[f]) for f in DETAIL_FIELDS}
    return dict(DEFAULT_HINTS)


def new_row(name: str, custom: bool = False) -> dict:
    return {NAME: name.strip(), **{f: "" for f in DETAIL_FIELDS}, "직접": custom}


def clean_rows(rows) -> list[dict]:
    """이름 없는 줄과 같은 이름 줄을 빼고, 칸을 글자로 정리한다."""
    seen, result = set(), []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        name = str(r.get(NAME) or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        row = {NAME: name, **{f: str(r.get(f) or "").strip() for f in DETAIL_FIELDS}, "직접": bool(r.get("직접"))}
        result.append(row)
    return result[:MAX_TASKS]


def rows_from_site(site: dict | None) -> list[dict]:
    """저장된 사업장 정보에서 작업 줄을 꺼낸다. 예전 모양(주요작업만)이면 '직접 적은 작업'으로 바꾼다."""
    site = site or {}
    if site.get("작업상세"):
        return clean_rows(site["작업상세"])
    return clean_rows([new_row(t, custom=True) for t in site.get("주요작업", [])])


def merge_selection(rows: list[dict], selected: list[str], preset: list[str]) -> list[dict]:
    """버튼에서 고른 작업으로 줄을 맞춘다. 이미 적은 내용은 남기고, 직접 적은 작업은 그대로 둔다."""
    by_name = {r[NAME]: r for r in rows}
    picked = [by_name.get(n) or new_row(n) for n in selected if n in preset]
    custom = [r for r in rows if r.get("직접") and r[NAME] not in selected]
    return clean_rows(picked + custom)


def describe(row: dict) -> str:
    """AI에게 보낼 한 줄: 작업 이름 (하는 일: …; 설비·장비: …; 물질: …)"""
    extra = [f"{f}: {row[f]}" for f in DETAIL_FIELDS if row.get(f)]
    return f"{row[NAME]} ({'; '.join(extra)})" if extra else row[NAME]


def task_lines(site: dict | None) -> list[str]:
    """3·5단계 AI에 보낼 주요 작업 목록 (자세히 적은 내용 포함)"""
    rows = rows_from_site(site)
    return [describe(r) for r in rows]


def missing_detail(rows: list[dict]) -> list[str]:
    """'무슨 일을 하나요?'를 비워 둔 작업 이름"""
    return [r[NAME] for r in rows if not r.get("하는 일")]


def industry_label(site: dict | None) -> str:
    """화면·엑셀에 보여 줄 업종: '제조업 (식품 제조)'. 세부 업종이 비어 있으면 업종만 (12/10, 실무자 의견 #118·#119)"""
    if not site:
        return ""
    detail = str(site.get("세부업종", "")).strip()
    return f"{site.get('업종', '')} ({detail})" if detail else str(site.get("업종", ""))
