"""2단계 '이런 법령도 있어요' (12/1, ② AI·배포)

위험성평가는 산업안전보건법 제36조에 따른 의무라서, 앱의 체크리스트·판정 근거는 산업안전보건 법령에서만 고른다.
그런데 작업에 따라 다른 법도 같이 지켜야 한다 (예: 위험물을 다루면 위험물안전관리법).
1단계에서 고른 작업과 자세히 적은 내용(하는 일·설비·물질)에 아래 낱말이 있으면 그 법을 알려 준다.
법 이름은 법제처 Open API로 확인하고(시행일·소관부처), 연결이 안 되면 이름과 원문 주소만 보여준다.
"""

from ai.tasks import DETAIL_FIELDS, NAME, rows_from_site

# (찾을 낱말들, 법 이름, 법제처 검색어, 왜 알려 주는지)
RULES = [
    (("위험물", "인화성", "시너", "휘발유", "경유", "등유", "유류", "기름", "알코올"),
     "위험물안전관리법", "위험물안전관리법", "기름·시너 같은 위험물을 정해진 양 이상 저장하거나 취급하면 이 법의 기준을 따라야 해요"),
    (("화학", "약품", "세척제", "용제", "황산", "염산", "가성소다", "유해물질"),
     "화학물질관리법", "화학물질관리법", "유해화학물질을 취급하면 취급 기준과 사고 대비 의무가 있어요"),
    (("가스", "LPG", "산소", "아세틸렌", "질소", "용접", "용단"),
     "고압가스 안전관리법", "고압가스 안전관리법", "산소·아세틸렌·질소 같은 고압가스 용기를 쓰거나 보관하면 이 법의 기준을 따라야 해요"),
    (("LPG", "프로판", "액화석유가스"),
     "액화석유가스의 안전관리 및 사업법", "액화석유가스", "LPG를 연료로 쓰면 이 법의 안전 기준을 따라야 해요"),
    (("화약", "폭약", "발파", "폭죽"),
     "총포ㆍ도검ㆍ화약류 등의 안전관리에 관한 법률", "총포", "화약류를 다루거나 발파 작업을 하면 이 법의 기준을 따라야 해요"),
    (("전기", "분전반", "배선", "차단기", "변압기"),
     "전기안전관리법", "전기안전관리법", "전기설비를 점검·수리하거나 전기 작업을 하면 이 법의 안전관리 기준을 따라야 해요"),
    (("연구실", "실험"),
     "연구실 안전환경 조성에 관한 법률", "연구실 안전", "대학·연구기관·기업부설연구소의 연구실이면 이 법의 안전관리 의무가 있어요"),
    (("승강기", "리프트", "엘리베이터"),
     "승강기 안전관리법", "승강기 안전관리법", "승강기·화물용 리프트를 쓰거나 점검하면 이 법의 안전관리 기준을 따라야 해요"),
    (("지게차", "굴착기", "굴삭기", "타워크레인", "펌프카", "로더", "불도저"),
     "건설기계관리법", "건설기계관리법", "지게차·굴착기 같은 건설기계는 등록·검사·조종사 면허가 필요해요"),
    (("맨홀", "정화조", "하수", "오폐수"),
     "하수도법", "하수도법", "하수·정화조 시설을 관리하거나 청소하면 이 법의 기준을 따라야 해요"),
    (("폐기물", "쓰레기", "폐유"),
     "폐기물관리법", "폐기물관리법", "폐기물을 모으거나 처리하면 이 법의 기준을 따라야 해요"),
    (("농약", "방제"),
     "농약관리법", "농약관리법", "농약을 보관하거나 뿌리면 이 법의 안전사용 기준을 따라야 해요"),
    (("용접", "용단", "불꽃", "화기", "그라인더"),
     "화재의 예방 및 안전관리에 관한 법률", "화재의 예방", "불꽃이 튀는 작업(화기 작업)은 화재 예방 기준을 따라야 해요"),
    (("벌목", "체인톱", "산림"),
     "산림자원의 조성 및 관리에 관한 법률", "산림자원", "나무를 베거나 숲 가꾸기 작업을 하면 이 법의 기준을 따라야 해요"),
    (("건물", "시설물", "외벽", "옥상"),
     "시설물의 안전 및 유지관리에 관한 특별법", "시설물의 안전", "일정 규모 이상 건물·시설물을 관리하면 정기 안전점검 의무가 있어요"),
]
INDUSTRY_RULES = {
    "건설업": ("건설기술 진흥법", "건설기술 진흥법", "건설공사는 안전관리계획 수립 등 건설공사 안전관리 의무가 있어요"),
}
ALWAYS = ("중대재해 처벌 등에 관한 법률", "중대재해", "근로자 5명 이상 사업장에서 사망 등 중대재해가 나면 경영책임자도 처벌받을 수 있어요")


def site_text(site: dict | None) -> str:
    """1단계에서 고르고 적은 것 전부 (작업 이름 + 하는 일·설비·물질)"""
    parts = []
    for row in rows_from_site(site):
        parts.append(row[NAME])
        parts += [row.get(f, "") for f in DETAIL_FIELDS]
    return " ".join(p for p in parts if p)


def _hit(text: str, words: tuple) -> str:
    """text에 들어 있는 첫 낱말. 한 글자 낱말(산)은 '산 ' '산을' 같은 오해를 막으려고 '황산·염산'처럼 다른 낱말로만 잡는다."""
    for w in words:
        if len(w) >= 2 and w in text:
            return w
    return ""


def suggest(site: dict | None) -> list[dict]:
    """[{"이름", "검색어", "이유", "낱말"}] 겹치는 법은 한 번만. 중대재해처벌법은 근로자 5명 이상이면 맨 뒤에."""
    site = site or {}
    text = site_text(site)
    found, seen = [], set()
    industry_rule = INDUSTRY_RULES.get(site.get("업종"))
    if industry_rule:
        name, query, why = industry_rule
        found.append({"이름": name, "검색어": query, "이유": why, "낱말": site.get("업종")})
        seen.add(name)
    for words, name, query, why in RULES:
        word = _hit(text, words)
        if word and name not in seen:
            seen.add(name)
            found.append({"이름": name, "검색어": query, "이유": why, "낱말": word})
    try:
        workers = int(site.get("근로자수") or 0)
    except (TypeError, ValueError):
        workers = 0
    if workers >= 5:
        name, query, why = ALWAYS
        found.append({"이름": name, "검색어": query, "이유": why, "낱말": f"근로자 {workers}명"})
    return found


def resolve(items: list[dict], search) -> list[dict]:
    """법제처 검색으로 법 이름·시행일·소관부처를 확인한다. search(검색어) → law_api.search_laws 결과.
    찾지 못하거나 연결이 안 되면 이름과 공개 원문 주소만 둔다."""
    from ai.law_api import public_link

    result = []
    for item in items:
        law = None
        if search is not None:
            try:
                laws = search(item["검색어"])["법령"]
                acts = [x for x in laws if x["종류"] == "법률"]
                law = next((x for x in acts if x["이름"].replace(" ", "") == item["이름"].replace(" ", "")), None) \
                    or (acts[0] if acts else None)
            except Exception:  # 연결 실패 등: 이름만 보여준다
                law = None
        if law:
            depts = [x.strip() for x in law["소관부처"].split(",") if x.strip()]
            dept = depts[0] + (" 등" if len(depts) > 1 else "") if depts else ""  # 부처가 여럿이면 첫 부처만 (화면이 길어지지 않게)
            result.append({**item, "이름": law["이름"], "링크": law["링크"], "소관부처": dept,
                           "시행일자": law["시행일자"], "확인": True})
        else:
            result.append({**item, "링크": public_link(item["이름"]), "소관부처": "", "시행일자": "", "확인": False})
    return result
