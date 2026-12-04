"""법제처 국가법령정보 Open API로 법령 검색 (② AI·배포, 12/1)

2단계 "다른 법령 찾아보기": 검색어가 법령 이름(또는 본문)에 들어간 현행 법령 목록을 보여준다.
예: "연구실" → 연구실 안전환경 조성에 관한 법률, 그 시행령·시행규칙

- 요청: http://www.law.go.kr/DRF/lawSearch.do?OC=…&target=law&type=JSON&query=…&search=1(이름)|2(본문)
- 키(OC, 법제처 공동활용 아이디)는 GitHub에 올리지 않는다. 내 컴퓨터는 .env, 배포 앱은 Streamlit Secrets에
  LAW_API_OC = "..." 로 넣는다 (CLAUDE.md 규칙 2).
- 법제처가 주는 상세 링크에는 OC가 들어 있어서 쓰지 않고, 국가법령정보센터 공개 주소(law.go.kr/법령/이름)로 만든다.
- 응답 모양이 조금 달라도 '법령명한글'이 든 항목을 찾아 읽는다.
"""

import json
import os
import urllib.parse
import urllib.request

SEARCH_URL = "http://www.law.go.kr/DRF/lawSearch.do"
TIMEOUT = 8  # 초. 법제처가 느리면 기다리지 않고 안내로 넘어간다
SEARCH_BY_NAME, SEARCH_BY_TEXT = 1, 2


class LawApiError(Exception):
    """키가 없거나 법제처가 응답하지 않을 때. message는 화면에 그대로 보여줄 쉬운 말."""


def api_key() -> str:
    key = os.getenv("LAW_API_OC", "").strip()
    if key:
        return key
    try:
        import streamlit as st
        return str(st.secrets.get("LAW_API_OC", "")).strip()
    except Exception:
        return ""


def has_key() -> bool:
    return bool(api_key())


def _fetch(params: dict) -> dict:
    url = f"{SEARCH_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": "safety-ai-helper"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        body = response.read().decode("utf-8", errors="replace")
    try:
        return json.loads(body)
    except json.JSONDecodeError as e:
        # 키가 틀리거나 권한이 없으면 JSON 대신 안내 글(HTML)이 온다
        raise LawApiError("법제처가 검색 결과 대신 안내 글을 보냈어요. API 아이디(OC)나 사용 승인을 확인해 주세요.") from e


def _find_items(data) -> list[dict]:
    """응답 어디에 있든 '법령명한글'이 든 항목들을 모은다"""
    found = []
    if isinstance(data, dict):
        if "법령명한글" in data:
            return [data]
        for value in data.values():
            found.extend(_find_items(value))
    elif isinstance(data, list):
        for value in data:
            found.extend(_find_items(value))
    return found


def _total(data) -> int | None:
    if isinstance(data, dict):
        for key in ("totalCnt", "총건수"):
            if key in data:
                try:
                    return int(data[key])
                except (TypeError, ValueError):
                    return None
        for value in data.values():
            n = _total(value)
            if n is not None:
                return n
    return None


def public_link(name: str) -> str:
    """국가법령정보센터 공개 주소 (OC 없이 누구나 열림)"""
    return "https://www.law.go.kr/법령/" + urllib.parse.quote(name.replace(" ", ""))


def search_laws(query: str, by_text: bool = False, display: int = 100) -> dict:  # 12/4: 30 → 100 (법제처 한 번 최대)
    """{"전체": 전체 건수, "법령": [{"이름", "종류", "소관부처", "시행일자", "링크"}]}"""
    key = api_key()
    if not key:
        raise LawApiError("법령 검색 기능이 아직 연결되지 않았어요.")
    query = (query or "").strip()
    if not query:
        return {"전체": 0, "법령": []}
    params = {
        "OC": key, "target": "law", "type": "JSON", "query": query,
        "search": SEARCH_BY_TEXT if by_text else SEARCH_BY_NAME, "display": display,
    }
    try:
        data = _fetch(params)
    except LawApiError:
        raise
    except Exception as e:  # 시간 초과, 연결 실패 등
        raise LawApiError("법제처 서버에 연결하지 못했어요. 잠시 뒤 다시 해 주세요.") from e
    laws, seen = [], set()
    for item in _find_items(data):
        name = str(item.get("법령명한글") or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        laws.append({
            "이름": name,
            "종류": str(item.get("법령구분명") or "").strip(),
            "소관부처": str(item.get("소관부처명") or "").strip(),
            "시행일자": _day(item.get("시행일자")),
            "링크": public_link(name),
        })
    total = _total(data)
    return {"전체": total if total is not None else len(laws), "법령": laws}


def _day(value) -> str:
    text = str(value or "").strip()
    return f"{text[:4]}-{text[4:6]}-{text[6:8]}" if len(text) == 8 and text.isdigit() else text


# ---------------- 법령 개정 자동 확인 (12/4) ----------------
# 앱의 법령 목록(설정/법령.json)은 ① PM이 확인한 날짜(법령확인일) 기준이다.
# 하루 한 번 법제처에 "이 법들이 그 날짜 뒤에 개정(공포·시행)됐는지"만 물어본다.
# 조항 내용을 자동으로 바꾸지는 않는다 (사람이 쓴 요약이 틀어질 수 있어서). 바뀌었으면 화면에 알린다.

def law_dates(name: str) -> dict | None:
    """법령 이름과 똑같은 현행 법령의 {"공포일자", "시행일자"} (YYYY-MM-DD). 못 찾으면 None.
    고시(행정규칙)는 법령 검색에 나오지 않아서 None."""
    params = {"OC": api_key(), "target": "law", "type": "JSON", "query": name, "search": SEARCH_BY_NAME, "display": 20}
    for item in _find_items(_fetch(params)):
        if str(item.get("법령명한글") or "").strip() == name:
            return {"공포일자": _day(item.get("공포일자")), "시행일자": _day(item.get("시행일자"))}
    return None


def check_updates(names: list[str], since: str) -> dict:
    """{"확인": [이름…], "바뀜": [{"이름", "공포일자", "시행일자"}…], "못함": [이름…]}
    since(법령확인일, YYYY-MM-DD) 뒤에 공포되거나 시행된 법을 '바뀜'에 넣는다."""
    if not has_key():
        raise LawApiError("법령 검색 기능이 아직 연결되지 않았어요.")
    out = {"확인": [], "바뀜": [], "못함": []}
    for name in names:
        try:
            dates = law_dates(name)
        except Exception:  # 법제처가 느리거나 응답이 이상하면 그 법만 건너뛴다
            dates = None
        if not dates:
            out["못함"].append(name)
            continue
        out["확인"].append(name)
        if any(d and d > since for d in (dates["공포일자"], dates["시행일자"])):
            out["바뀜"].append({"이름": name, **dates})
    return out
